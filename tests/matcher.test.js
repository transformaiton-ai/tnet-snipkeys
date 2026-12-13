"use strict";

/*
 * Tests for extension/matcher.js — run from the repo root:
 *   node --test tests/matcher.test.js
 */

const test = require("node:test");
const assert = require("node:assert/strict");

const { classifyField, isFillableType } = require("../extension/matcher.js");

// Convenience: classify by visible label on a plain text input.
const byLabel = (label, extra) =>
  classifyField(Object.assign({ type: "text", label }, extra));

test("autocomplete attribute mapping", () => {
  const cases = {
    "given-name": "first_name",
    "family-name": "last_name",
    name: "full_name",
    email: "email",
    tel: "phone",
    "tel-national": "phone",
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
    "organization-title": "job_title",
  };
  for (const [autocomplete, key] of Object.entries(cases)) {
    assert.equal(
      classifyField({ type: "text", autocomplete, label: "Whatever" }),
      key,
      `autocomplete="${autocomplete}"`
    );
  }
});

test("autocomplete with section/shipping prefixes still maps", () => {
  assert.equal(
    classifyField({ type: "text", autocomplete: "shipping given-name" }),
    "first_name"
  );
  assert.equal(
    classifyField({ type: "text", autocomplete: "section-blue billing email" }),
    "email"
  );
  assert.equal(
    classifyField({ type: "text", autocomplete: "work tel" }),
    "phone"
  );
});

test("autocomplete beats a misleading label", () => {
  assert.equal(
    classifyField({ type: "text", autocomplete: "email", label: "Company" }),
    "email"
  );
  assert.equal(
    classifyField({
      type: "text",
      autocomplete: "organization",
      label: "Your name",
    }),
    "company"
  );
});

test("unmapped autocomplete tokens are skipped, not guessed", () => {
  for (const autocomplete of [
    "cc-number",
    "cc-exp",
    "bday",
    "new-password",
    "current-password",
    "one-time-code",
    "username",
    "additional-name",
    "honorific-prefix",
    "tel-country-code",
  ]) {
    assert.equal(
      classifyField({ type: "text", autocomplete, label: "Email" }),
      null,
      `autocomplete="${autocomplete}"`
    );
  }
});

test("autocomplete on/off falls through to label heuristics", () => {
  assert.equal(byLabel("Email", { autocomplete: "off" }), "email");
  assert.equal(byLabel("First name", { autocomplete: "on" }), "first_name");
});

test("generic autocomplete=url does not override a specific social label", () => {
  assert.equal(
    classifyField({
      type: "url",
      autocomplete: "url",
      label: "LinkedIn profile",
    }),
    "linkedin"
  );
  assert.equal(
    classifyField({ type: "url", autocomplete: "url", label: "Website" }),
    "website"
  );
});

test("name heuristics", () => {
  assert.equal(byLabel("First name"), "first_name");
  assert.equal(byLabel("Given name"), "first_name");
  assert.equal(byLabel("Last name"), "last_name");
  assert.equal(byLabel("Surname"), "last_name");
  assert.equal(byLabel("Family name"), "last_name");
  assert.equal(byLabel("Full name"), "full_name");
  assert.equal(byLabel("Your name"), "full_name");
  assert.equal(byLabel("Name"), "full_name");
  assert.equal(byLabel("Legal name *"), "full_name");
});

test("email and phone heuristics", () => {
  assert.equal(byLabel("Email"), "email");
  assert.equal(byLabel("E-mail address"), "email");
  assert.equal(byLabel("Email address"), "email");
  assert.equal(byLabel("Phone"), "phone");
  assert.equal(byLabel("Phone number"), "phone");
  assert.equal(byLabel("Mobile"), "phone");
  assert.equal(byLabel("Telephone"), "phone");
  assert.equal(byLabel("Cell phone"), "phone");
  assert.equal(byLabel("Work phone"), "phone");
});

test("company email is an email, not a company", () => {
  assert.equal(byLabel("Company email"), "email");
  assert.equal(byLabel("Work email"), "email");
  assert.equal(byLabel("Company phone"), "phone");
  assert.equal(byLabel("Company website"), "website");
});

test("company and job title heuristics", () => {
  assert.equal(byLabel("Company"), "company");
  assert.equal(byLabel("Company name"), "company");
  assert.equal(byLabel("Employer"), "company");
  assert.equal(byLabel("Organization"), "company");
  assert.equal(byLabel("Organisation"), "company");
  assert.equal(byLabel("Current company"), "company");
  assert.equal(byLabel("Job title"), "job_title");
  assert.equal(byLabel("Current title"), "job_title");
  assert.equal(byLabel("Professional title"), "job_title");
  assert.equal(byLabel("Your role"), "job_title");
  assert.equal(byLabel("Position"), "job_title");
  assert.equal(byLabel("Occupation"), "job_title");
});

test("bare Title is ambiguous (Mr/Ms) and is not filled", () => {
  assert.equal(byLabel("Title"), null);
  assert.equal(byLabel("Your title"), null);
});

test("address heuristics", () => {
  assert.equal(byLabel("Street address"), "street_address");
  assert.equal(byLabel("Address line 1"), "street_address");
  assert.equal(byLabel("Address"), "street_address");
  assert.equal(byLabel("Mailing address"), "street_address");
  assert.equal(byLabel("Address line 2"), "address_line2");
  assert.equal(byLabel("Apt / Suite"), "address_line2");
  assert.equal(byLabel("Apartment"), "address_line2");
  assert.equal(byLabel("Suite"), "address_line2");
  assert.equal(byLabel("City"), "city");
  assert.equal(byLabel("Town"), "city");
  assert.equal(byLabel("City or Town"), "city");
  assert.equal(byLabel("State"), "state");
  assert.equal(byLabel("Province"), "state");
  assert.equal(byLabel("State / Province"), "state");
  assert.equal(byLabel("ZIP code"), "zip");
  assert.equal(byLabel("Zip"), "zip");
  assert.equal(byLabel("Postal code"), "zip");
  assert.equal(byLabel("Country"), "country");
  assert.equal(byLabel("Full address"), "full_address");
});

test("bare Address in a textarea means the full address", () => {
  assert.equal(
    classifyField({ type: "", tagName: "textarea", label: "Address" }),
    "full_address"
  );
  assert.equal(
    classifyField({ type: "", tagName: "textarea", label: "Street address" }),
    "street_address"
  );
});

test("social heuristics for every social key", () => {
  assert.equal(byLabel("LinkedIn"), "linkedin");
  assert.equal(byLabel("LinkedIn profile URL"), "linkedin");
  assert.equal(byLabel("Twitter"), "twitter");
  assert.equal(byLabel("Twitter handle"), "twitter");
  assert.equal(byLabel("X profile"), "twitter");
  assert.equal(byLabel("X (Twitter)"), "twitter");
  assert.equal(byLabel("Instagram"), "instagram");
  assert.equal(byLabel("Instagram handle"), "instagram");
  assert.equal(byLabel("Facebook"), "facebook");
  assert.equal(byLabel("Facebook page"), "facebook");
  assert.equal(byLabel("YouTube channel"), "youtube");
  assert.equal(byLabel("GitHub"), "github");
  assert.equal(byLabel("GitHub username"), "github");
});

test("bare X needs context", () => {
  assert.equal(byLabel("X"), null);
  assert.equal(
    classifyField({ type: "text", placeholder: "x.com/yourhandle" }),
    "twitter"
  );
});

test("specific socials beat generic website/url", () => {
  assert.equal(byLabel("LinkedIn URL"), "linkedin");
  assert.equal(byLabel("Instagram URL"), "instagram");
  assert.equal(byLabel("GitHub profile URL"), "github");
  assert.equal(byLabel("Website"), "website");
  assert.equal(byLabel("Personal website"), "website");
  assert.equal(byLabel("Portfolio"), "website");
  assert.equal(byLabel("Portfolio URL"), "website");
  assert.equal(byLabel("Blog"), "website");
  assert.equal(byLabel("Personal site"), "website");
  assert.equal(byLabel("Homepage"), "website");
  assert.equal(byLabel("URL"), "website");
});

test("camelCase / snake_case / kebab-case identifiers", () => {
  assert.equal(classifyField({ type: "text", name: "firstName" }), "first_name");
  assert.equal(classifyField({ type: "text", name: "lastName" }), "last_name");
  assert.equal(classifyField({ type: "text", name: "fullName" }), "full_name");
  assert.equal(
    classifyField({ type: "text", name: "linkedInUrl" }),
    "linkedin"
  );
  assert.equal(
    classifyField({ type: "text", name: "postalCode" }),
    "zip"
  );
  assert.equal(
    classifyField({ type: "text", id: "email_address" }),
    "email"
  );
  assert.equal(
    classifyField({ type: "text", id: "phone-number" }),
    "phone"
  );
  assert.equal(
    classifyField({ type: "text", name: "companyName" }),
    "company"
  );
  assert.equal(
    classifyField({ type: "text", name: "jobTitle" }),
    "job_title"
  );
  assert.equal(
    classifyField({ type: "text", name: "streetAddress" }),
    "street_address"
  );
  assert.equal(
    classifyField({ type: "text", name: "addressLine2" }),
    "address_line2"
  );
  assert.equal(
    classifyField({ type: "text", name: "websiteUrl" }),
    "website"
  );
  assert.equal(
    classifyField({ type: "text", name: "twitterHandle" }),
    "twitter"
  );
});

test("placeholder and aria-label are used when there is no label", () => {
  assert.equal(
    classifyField({ type: "text", placeholder: "Your email" }),
    "email"
  );
  assert.equal(
    classifyField({ type: "text", ariaLabel: "LinkedIn profile" }),
    "linkedin"
  );
  assert.equal(
    classifyField({ type: "text", placeholder: "City" }),
    "city"
  );
});

test("input type hints", () => {
  assert.equal(classifyField({ type: "email" }), "email");
  assert.equal(classifyField({ type: "tel" }), "phone");
  assert.equal(classifyField({ type: "url" }), "website");
  // ...but a specific social label wins over the generic url type.
  assert.equal(
    classifyField({ type: "url", label: "GitHub" }),
    "github"
  );
});

test("password and other never-fill types return null", () => {
  for (const type of [
    "password",
    "hidden",
    "file",
    "checkbox",
    "radio",
    "submit",
    "button",
    "reset",
    "image",
  ]) {
    assert.equal(
      classifyField({ type, label: "Email", autocomplete: "email" }),
      null,
      `type="${type}"`
    );
    assert.equal(isFillableType(type, "input"), false, `type="${type}"`);
  }
});

test("username fields are not filled", () => {
  assert.equal(byLabel("Username"), null);
  assert.equal(byLabel("User name"), null);
  assert.equal(classifyField({ type: "text", name: "username" }), null);
  assert.equal(
    classifyField({ type: "text", autocomplete: "username" }),
    null
  );
  // A clearly-social handle is still a social field.
  assert.equal(byLabel("Instagram username"), "instagram");
});

test("unrelated fields return null", () => {
  assert.equal(byLabel("Comments"), null);
  assert.equal(byLabel("How did you hear about us?"), null);
  assert.equal(byLabel("Search"), null);
  assert.equal(byLabel("IP address"), null);
  assert.equal(byLabel("Statement"), null);
  assert.equal(classifyField({ type: "text" }), null);
  assert.equal(classifyField({}), null);
  assert.equal(classifyField(), null);
});

test("isFillableType", () => {
  assert.equal(isFillableType("text", "input"), true);
  assert.equal(isFillableType("email", "input"), true);
  assert.equal(isFillableType("tel", "input"), true);
  assert.equal(isFillableType("url", "input"), true);
  assert.equal(isFillableType("", "input"), true);
  assert.equal(isFillableType(undefined, "textarea"), true);
  assert.equal(isFillableType("select-one", "select"), true);
  assert.equal(isFillableType("", "select"), true);
  assert.equal(isFillableType("password", "input"), false);
  assert.equal(isFillableType("checkbox", "input"), false);
  assert.equal(isFillableType("date", "input"), false);
});

test("select fields classify by label (state/country dropdowns)", () => {
  assert.equal(
    classifyField({ type: "select-one", tagName: "select", label: "State" }),
    "state"
  );
  assert.equal(
    classifyField({ type: "select-one", tagName: "select", label: "Country" }),
    "country"
  );
  assert.equal(
    classifyField({
      type: "select-one",
      tagName: "select",
      autocomplete: "address-level1",
      label: "State",
    }),
    "state"
  );
});
