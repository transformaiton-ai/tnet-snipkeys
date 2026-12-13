/*
 * TNet SnipKeys — page filler, injected on demand by background.js
 * (matcher.js is injected first and provides window.SnipKeysMatcher).
 *
 * Defines window.__snipKeysFill(profile, overwrite) -> report:
 *   { filled:  [{label, key}],
 *     skipped: [{label, key, reason: "already-filled"|"no-matching-option"}],
 *     noValue: [{label, key}],
 *     url, title }
 * On a non-http(s) page the report also carries an `error` string.
 *
 * Safe to inject twice: it simply redefines the same function and reuses
 * the same toast element id.
 */
(function () {
  "use strict";

  var TOAST_ID = "__snipkeys-toast";

  // US state name <-> abbreviation, for <select> matching either way.
  var US_STATES = {
    alabama: "al", alaska: "ak", arizona: "az", arkansas: "ar",
    california: "ca", colorado: "co", connecticut: "ct", delaware: "de",
    "district of columbia": "dc", florida: "fl", georgia: "ga",
    hawaii: "hi", idaho: "id", illinois: "il", indiana: "in", iowa: "ia",
    kansas: "ks", kentucky: "ky", louisiana: "la", maine: "me",
    maryland: "md", massachusetts: "ma", michigan: "mi", minnesota: "mn",
    mississippi: "ms", missouri: "mo", montana: "mt", nebraska: "ne",
    nevada: "nv", "new hampshire": "nh", "new jersey": "nj",
    "new mexico": "nm", "new york": "ny", "north carolina": "nc",
    "north dakota": "nd", ohio: "oh", oklahoma: "ok", oregon: "or",
    pennsylvania: "pa", "rhode island": "ri", "south carolina": "sc",
    "south dakota": "sd", tennessee: "tn", texas: "tx", utah: "ut",
    vermont: "vt", virginia: "va", washington: "wa",
    "west virginia": "wv", wisconsin: "wi", wyoming: "wy"
  };

  var COUNTRY_ALIASES = {
    us: ["united states", "united states of america", "usa", "u s a", "u s"],
    usa: ["united states", "united states of america", "us", "u s a", "u s"],
    "united states": ["us", "usa", "united states of america", "u s a"],
    "united states of america": ["us", "usa", "united states", "u s a"],
    uk: ["united kingdom", "great britain", "gb"],
    "united kingdom": ["uk", "great britain", "gb"],
    il: ["israel"],
    israel: ["il"],
    ca: ["canada"],
    canada: ["ca"]
  };

  function cleanText(s) {
    return String(s || "").replace(/\s+/g, " ").trim();
  }

  function normalizeForMatch(s) {
    return cleanText(s)
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ")
      .trim();
  }

  function isVisible(el) {
    if (!el || el.type === "hidden") return false;
    var style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden") {
      return false;
    }
    var rects = el.getClientRects();
    return rects.length > 0 && rects[0].width > 0 && rects[0].height > 0;
  }

  function labelElementText(labelEl) {
    // Clone so nested control contents (select options, textarea text)
    // do not pollute the label text.
    var clone = labelEl.cloneNode(true);
    var controls = clone.querySelectorAll("input, select, textarea, button");
    for (var i = 0; i < controls.length; i++) controls[i].remove();
    return cleanText(clone.textContent);
  }

  function resolveLabel(el) {
    var ariaLabel = cleanText(el.getAttribute("aria-label"));
    if (ariaLabel) return ariaLabel;

    var labelledBy = el.getAttribute("aria-labelledby");
    if (labelledBy) {
      var parts = labelledBy
        .split(/\s+/)
        .map(function (id) {
          var node = document.getElementById(id);
          return node ? cleanText(node.textContent) : "";
        })
        .filter(Boolean);
      if (parts.length) return parts.join(" ");
    }

    if (el.id) {
      var labels = document.querySelectorAll("label[for]");
      for (var i = 0; i < labels.length; i++) {
        if (labels[i].htmlFor === el.id) {
          var text = labelElementText(labels[i]);
          if (text) return text;
        }
      }
    }

    var wrapping = el.closest ? el.closest("label") : null;
    if (wrapping) {
      var wrapText = labelElementText(wrapping);
      if (wrapText) return wrapText;
    }

    return "";
  }

  function displayLabel(el, resolvedLabel, key) {
    var label =
      resolvedLabel ||
      cleanText(el.getAttribute("placeholder")) ||
      cleanText(el.getAttribute("name")) ||
      cleanText(el.id) ||
      key;
    return label.replace(/[\s*:]+$/, "") || key;
  }

  function setNativeValue(el, value) {
    var proto =
      el.tagName === "TEXTAREA"
        ? window.HTMLTextAreaElement.prototype
        : el.tagName === "SELECT"
          ? window.HTMLSelectElement.prototype
          : window.HTMLInputElement.prototype;
    var descriptor = Object.getOwnPropertyDescriptor(proto, "value");
    if (descriptor && descriptor.set) {
      descriptor.set.call(el, value);
    } else {
      el.value = value;
    }
  }

  function fireEvents(el) {
    var InputEventCtor = window.InputEvent || window.Event;
    try {
      el.dispatchEvent(
        new InputEventCtor("input", { bubbles: true, cancelable: true })
      );
    } catch (e) {
      el.dispatchEvent(new window.Event("input", { bubbles: true }));
    }
    el.dispatchEvent(new window.Event("change", { bubbles: true }));
    el.dispatchEvent(new window.Event("blur", { bubbles: true }));
  }

  function highlight(el) {
    var prevOutline = el.style.outline;
    var prevOffset = el.style.outlineOffset;
    el.style.outline = "2px solid #2e9e5b";
    el.style.outlineOffset = "1px";
    window.setTimeout(function () {
      el.style.outline = prevOutline;
      el.style.outlineOffset = prevOffset;
    }, 2500);
  }

  function showToast(count) {
    var old = document.getElementById(TOAST_ID);
    if (old) old.remove();
    var toast = document.createElement("div");
    toast.id = TOAST_ID;
    toast.textContent =
      count === 1
        ? "SnipKeys filled 1 field"
        : "SnipKeys filled " + count + " fields";
    toast.setAttribute(
      "style",
      [
        "position:fixed",
        "right:16px",
        "bottom:16px",
        "z-index:2147483647",
        "background:#1E1B3A",
        "color:#FFF6EA",
        "font:14px/1.4 system-ui,-apple-system,'Segoe UI',sans-serif",
        "padding:10px 14px",
        "border-radius:10px",
        "box-shadow:0 6px 24px rgba(0,0,0,.25)",
        "pointer-events:none"
      ].join(";")
    );
    document.documentElement.appendChild(toast);
    window.setTimeout(function () {
      if (toast.parentNode) toast.remove();
    }, 3500);
  }

  function isPlaceholderOption(option) {
    if (!option) return true;
    var value = cleanText(option.value);
    var text = normalizeForMatch(option.textContent);
    if (!value) return true;
    return /^(select|choose|please select|please choose|none|--|—)/.test(
      text
    );
  }

  function selectHasValue(el) {
    var option = el.options[el.selectedIndex];
    return !!option && !isPlaceholderOption(option);
  }

  function aliasSetFor(key, value) {
    var norm = normalizeForMatch(value);
    var set = {};
    set[norm] = true;
    if (key === "state") {
      if (US_STATES[norm]) set[US_STATES[norm]] = true;
      Object.keys(US_STATES).forEach(function (name) {
        if (US_STATES[name] === norm) set[name] = true;
      });
    }
    if (key === "country" && COUNTRY_ALIASES[norm]) {
      COUNTRY_ALIASES[norm].forEach(function (alias) {
        set[alias] = true;
      });
    }
    return set;
  }

  function findOption(el, key, value) {
    var wanted = aliasSetFor(key, value);
    var options = Array.prototype.slice.call(el.options);
    var i, opt, optValue, optText;

    // Exact match on option value or visible text (case-insensitive).
    for (i = 0; i < options.length; i++) {
      opt = options[i];
      if (isPlaceholderOption(opt)) continue;
      optValue = normalizeForMatch(opt.value);
      optText = normalizeForMatch(opt.textContent);
      if (wanted[optValue] || wanted[optText]) return opt;
    }
    // Looser: option text contains the value as a whole phrase,
    // e.g. value "California" vs option "California (CA)".
    var norm = normalizeForMatch(value);
    if (norm.length >= 3) {
      for (i = 0; i < options.length; i++) {
        opt = options[i];
        if (isPlaceholderOption(opt)) continue;
        optText = " " + normalizeForMatch(opt.textContent) + " ";
        if (optText.indexOf(" " + norm + " ") !== -1) return opt;
      }
    }
    return null;
  }

  window.__snipKeysFill = function (profile, overwrite) {
    var report = {
      filled: [],
      skipped: [],
      noValue: [],
      url: window.location.href,
      title: document.title || ""
    };

    if (!/^https?:$/.test(window.location.protocol)) {
      report.error =
        "SnipKeys can only fill http/https pages (this is " +
        window.location.protocol +
        "//).";
      return report;
    }

    var matcher = window.SnipKeysMatcher;
    if (!matcher || typeof matcher.classifyField !== "function") {
      report.error = "SnipKeys matcher was not loaded on this page.";
      return report;
    }

    profile = profile || {};
    var fields = document.querySelectorAll("input, textarea, select");

    Array.prototype.forEach.call(fields, function (el) {
      var tag = el.tagName.toLowerCase();
      var type = (el.getAttribute("type") || "").toLowerCase();
      if (tag === "input" && !type) type = "text";

      // Hard safety rails, independent of the matcher.
      if (
        el.disabled ||
        el.readOnly ||
        !matcher.isFillableType(type, tag) ||
        !isVisible(el)
      ) {
        return;
      }

      var resolvedLabel = resolveLabel(el);
      var key = matcher.classifyField({
        autocomplete: el.getAttribute("autocomplete") || "",
        type: type,
        tagName: tag,
        name: el.getAttribute("name") || "",
        id: el.id || "",
        label: resolvedLabel,
        ariaLabel: el.getAttribute("aria-label") || "",
        placeholder: el.getAttribute("placeholder") || ""
      });
      if (!key) return;

      var label = displayLabel(el, resolvedLabel, key);
      var rawValue = profile[key];
      var value =
        rawValue === null || rawValue === undefined
          ? ""
          : String(rawValue).trim();
      if (!value) {
        report.noValue.push({ label: label, key: key });
        return;
      }

      var alreadyFilled =
        tag === "select"
          ? selectHasValue(el)
          : cleanText(el.value) !== "";
      if (alreadyFilled && !overwrite) {
        report.skipped.push({
          label: label,
          key: key,
          reason: "already-filled"
        });
        return;
      }

      if (tag === "select") {
        var option = findOption(el, key, value);
        if (!option) {
          report.skipped.push({
            label: label,
            key: key,
            reason: "no-matching-option"
          });
          return;
        }
        try {
          el.focus({ preventScroll: true });
        } catch (e) {
          /* focus is best-effort */
        }
        setNativeValue(el, option.value);
        fireEvents(el);
      } else {
        try {
          el.focus({ preventScroll: true });
        } catch (e) {
          /* focus is best-effort */
        }
        setNativeValue(el, value);
        fireEvents(el);
      }

      highlight(el);
      report.filled.push({ label: label, key: key });
    });

    showToast(report.filled.length);
    return report;
  };
})();
