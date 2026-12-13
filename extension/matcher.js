/*
 * TNet SnipKeys — pure field-matching logic.
 *
 * Loadable two ways:
 *   - Browser / extension content script: exposes global `SnipKeysMatcher`.
 *   - Node (tests): `module.exports`.
 *
 * No DOM, no chrome.* APIs, no network. Given a field descriptor it decides
 * which profile key (if any) the field wants.
 *
 * Descriptor: { autocomplete, type, name, id, label, ariaLabel, placeholder }
 * (`tagName` is also honoured when present, e.g. "select" / "textarea".)
 *
 * Matching order:
 *   1. Non-fillable types (password, hidden, file, checkbox, ...) -> null.
 *   2. The HTML `autocomplete` attribute — the page author telling us
 *      exactly what the field is. One deliberate exception: a *generic*
 *      autocomplete="url" does not override a label that clearly names a
 *      specific social profile (LinkedIn, GitHub, ...), because sites
 *      routinely put autocomplete="url" on social fields and filling the
 *      personal website into a LinkedIn box is wrong.
 *   3. Text heuristics over label / aria-label / placeholder / name / id,
 *      with specific socials checked before generic website/url, and
 *      email/phone checked before company ("company email" is an email).
 *
 * Decisions worth knowing:
 *   - Bare "Title" -> null. It is as often Mr/Ms/Dr (or a book/post title)
 *     as it is a job title. Only qualified forms ("Job title", "Current
 *     title", "Professional title", "Role", "Position", "Occupation")
 *     map to job_title.
 *   - Username fields -> null. A username is a site-specific handle, not
 *     the user's name or email, and guessing wrong is worse than skipping.
 *     ("Instagram username" still maps to instagram, via the social rule.)
 *   - Bare "X" -> null; X/Twitter needs context ("X profile", "x.com",
 *     "Twitter handle", ...).
 *   - Bare "Address" -> street_address (the usual address line 1), except
 *     in a <textarea>, where it means the whole thing -> full_address.
 *   - profile_name is never returned: it names the profile itself, it is
 *     not a value to type into a web form.
 */
(function (global) {
  "use strict";

  var NEVER_FILL_TYPES = {
    password: true,
    hidden: true,
    file: true,
    checkbox: true,
    radio: true,
    submit: true,
    button: true,
    reset: true,
    image: true,
    date: true,
    "datetime-local": true,
    month: true,
    week: true,
    time: true,
    color: true,
    range: true
  };

  var FILLABLE_INPUT_TYPES = {
    "": true,
    text: true,
    email: true,
    tel: true,
    url: true,
    search: true,
    number: true
  };

  /**
   * Can this kind of control be filled with a text profile value at all?
   * @param {string} type    input type (or "select-one" etc.), may be empty
   * @param {string} tagName element tag name, e.g. "input" / "select"
   */
  function isFillableType(type, tagName) {
    var tag = String(tagName || "").toLowerCase();
    var t = String(type || "").toLowerCase().trim();
    if (tag === "textarea") return true;
    if (tag === "select") return true;
    if (t === "select-one" || t === "select-multiple" || t === "textarea") {
      return true;
    }
    if (NEVER_FILL_TYPES[t]) return false;
    if (tag && tag !== "input") return false;
    return !!FILLABLE_INPUT_TYPES[t];
  }

  var AUTOCOMPLETE_MAP = {
    "given-name": "first_name",
    "family-name": "last_name",
    name: "full_name",
    email: "email",
    tel: "phone",
    "tel-national": "phone",
    "tel-local": "phone",
    url: "website",
    "street-address": "street_address",
    "address-line1": "street_address",
    "address-line2": "address_line2",
    "address-level2": "city",
    "address-level1": "state",
    "postal-code": "zip",
    "country-name": "country",
    country: "country",
    organization: "company",
    "organization-title": "job_title"
  };

  // Tokens that may appear in an autocomplete value but carry no field
  // meaning of their own ("shipping email", "section-blue tel", ...).
  var AUTOCOMPLETE_IGNORED = {
    shipping: true,
    billing: true,
    home: true,
    work: true,
    mobile: true,
    fax: true,
    pager: true,
    on: true,
    off: true
  };

  function autocompleteKey(autocomplete) {
    if (!autocomplete) return null;
    var tokens = String(autocomplete).toLowerCase().split(/\s+/);
    for (var i = 0; i < tokens.length; i++) {
      var tok = tokens[i];
      if (!tok || AUTOCOMPLETE_IGNORED[tok]) continue;
      if (tok.indexOf("section-") === 0) continue;
      if (Object.prototype.hasOwnProperty.call(AUTOCOMPLETE_MAP, tok)) {
        return AUTOCOMPLETE_MAP[tok];
      }
      // A recognised-but-unmapped token (cc-number, bday, new-password,
      // username, one-time-code, ...) means "not a profile field". Stop
      // here rather than falling through to fuzzy label matching.
      return null;
    }
    return null;
  }

  /**
   * Normalise free text / identifiers into space-separated lowercase words:
   * "firstName" -> "first name", "linkedInUrl" -> "linked in url",
   * "postal_code" -> "postal code", "E-mail" -> "e mail",
   * "x.com" -> "x com", "URLValue" -> "url value".
   */
  function normalize(value) {
    if (!value) return "";
    return String(value)
      .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
      .replace(/([A-Z]+)([A-Z][a-z])/g, "$1 $2")
      .replace(/([a-zA-Z])([0-9])/g, "$1 $2")
      .replace(/([0-9])([a-zA-Z])/g, "$1 $2")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function has(haystack, pattern) {
    return pattern.test(" " + haystack + " ");
  }

  // Specific socials. Checked before generic website/url, always.
  var SOCIAL_RULES = [
    ["linkedin", /\b(linkedin|linked in)\b/],
    ["instagram", /\b(instagram|ig (handle|profile|url|username|account))\b/],
    ["facebook", /\b(facebook|fb (profile|url|page|handle|account))\b/],
    ["youtube", /\b(youtube|you tube|yt (channel|profile|url))\b/],
    ["github", /\b(github|git hub)\b/],
    [
      "twitter",
      /\b(twitter|x (profile|handle|url|account|username)|x com)\b/
    ]
  ];

  function socialKey(text) {
    for (var i = 0; i < SOCIAL_RULES.length; i++) {
      if (has(text, SOCIAL_RULES[i][1])) return SOCIAL_RULES[i][0];
    }
    return null;
  }

  /**
   * Classify one field descriptor to a profile key, or null to skip it.
   */
  function classifyField(descriptor) {
    var d = descriptor || {};
    var type = String(d.type || "").toLowerCase().trim();
    var tag = String(d.tagName || "").toLowerCase();

    if (!isFillableType(type, tag)) return null;

    var text = normalize(
      [d.label, d.ariaLabel, d.placeholder, d.name, d.id]
        .filter(Boolean)
        .join(" ")
    );

    // 1) autocomplete attribute (with the generic-url/social exception).
    if (d.autocomplete) {
      var acKey = autocompleteKey(d.autocomplete);
      if (acKey === "website") {
        return socialKey(text) || "website";
      }
      // autocomplete present but unmapped (cc-number, username, ...):
      // trust the page author and skip. Only fall through when the
      // attribute was empty / on / off style noise.
      var raw = String(d.autocomplete).toLowerCase().trim();
      if (acKey) return acKey;
      if (raw && raw !== "on" && raw !== "off") return null;
    }

    // 2) Specific socials before anything generic.
    var social = socialKey(text);
    if (social) return social;

    // 3) Email / phone before company & co.: "company email" is an email,
    //    "work phone" is a phone.
    if (has(text, /\b(e mail|email)\b/) || type === "email") return "email";
    if (
      has(
        text,
        /\b(phone|mobile|telephone|cell|tel|whatsapp|contact number|phone number|mobile number)\b/
      ) ||
      type === "tel"
    ) {
      return "phone";
    }

    // 4) Usernames are site-specific handles — never guess. (Social
    //    handles were already caught above.)
    if (has(text, /\b(username|user name|login id|screen name)\b/)) {
      return null;
    }

    // 5) Address line 2 before line 1 / street ("address line 2" contains
    //    neither "street" nor "line 1", but "apt" fields often also say
    //    "street address" in their placeholder).
    if (
      has(
        text,
        /\b(address line 2|address 2|line 2|apt|apartment|suite|unit|floor|building|room number)\b/
      )
    ) {
      return "address_line2";
    }

    // 6) Whole-address fields.
    if (has(text, /\b(full address|complete address|full mailing address)\b/)) {
      return "full_address";
    }

    // 7) Website before company ("company website" is a website) and
    //    before street ("web address" is not a street).
    if (
      has(
        text,
        /\b(website|web site|portfolio|personal site|personal website|blog|homepage|home page|web address|site url|website url|url)\b/
      ) ||
      type === "url"
    ) {
      return "website";
    }

    // 8) Street address. Guard the non-postal "addresses".
    if (has(text, /\b(ip address|mac address)\b/)) return null;
    if (
      has(
        text,
        /\b(street address|street|address line 1|address 1|line 1|mailing address|home address|residential address|billing address|shipping address|address)\b/
      )
    ) {
      // A bare "Address" textarea wants the whole address block.
      if (tag === "textarea" && !has(text, /\b(street|line 1|address 1)\b/)) {
        return "full_address";
      }
      return "street_address";
    }

    // 9) City / state / zip / country.
    if (has(text, /\b(city|town|city or town|locality)\b/)) return "city";
    if (has(text, /\b(state|province|state or province|region)\b/)) {
      return "state";
    }
    if (has(text, /\b(zip|zip code|postal code|postcode|postal|pin code)\b/)) {
      return "zip";
    }
    if (has(text, /\b(country|nationality)\b/)) return "country";

    // 10) Job title (qualified forms only — bare "title" is ambiguous)
    //     before company, so "title at company" lands here.
    if (
      has(
        text,
        /\b(job title|current title|professional title|title at|job role|current role|role|job position|position|occupation|headline)\b/
      )
    ) {
      return "job_title";
    }

    // 11) Company / employer / organization — before the name rules so
    //     "company name" / "organization name" are not a person's name.
    if (
      has(
        text,
        /\b(company|employer|organization|organisation|business name|workplace|org name|current company)\b/
      )
    ) {
      return "company";
    }

    // 12) Person names: first / last before full ("first name" contains
    //     "name" but is not the full name).
    if (
      has(text, /\b(first name|given name|forename|fname|first)\b/) &&
      has(text, /\b(name|fname|forename)\b/)
    ) {
      return "first_name";
    }
    if (
      has(text, /\b(last name|family name|surname|lname|last)\b/) &&
      has(text, /\b(name|lname|surname)\b/)
    ) {
      return "last_name";
    }
    if (
      has(
        text,
        /\b(full name|your name|legal name|display name|contact name|applicant name|candidate name|name)\b/
      )
    ) {
      return "full_name";
    }

    return null;
  }

  var api = {
    classifyField: classifyField,
    isFillableType: isFillableType
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  global.SnipKeysMatcher = api;
})(typeof window !== "undefined" ? window : globalThis);
