"use strict";

var fillButton = document.getElementById("fill");
var statusDot = document.getElementById("status-dot");
var statusText = document.getElementById("status-text");
var resultBox = document.getElementById("result");

function setStatus(kind, text) {
  statusDot.className = "dot" + (kind ? " " + kind : "");
  statusText.textContent = text;
}

function refreshStatus() {
  chrome.runtime.sendMessage({ type: "status" }, function (response) {
    if (chrome.runtime.lastError || !response) {
      setStatus("bad", "Extension background is not responding.");
      return;
    }
    if (!response.hasToken) {
      setStatus("bad", "Not paired yet — open Pairing / Options.");
    } else if (response.lastError) {
      setStatus(
        "bad",
        "SnipKeys app not reachable. Is it running on this computer?"
      );
    } else {
      setStatus("ok", "Connected to the SnipKeys app.");
    }
  });
}

function friendlyError(error) {
  if (error === "no-token") {
    return "Not paired yet. Open Pairing / Options and paste the token " +
      "from the SnipKeys desktop app.";
  }
  if (/failed to fetch|timed out|network/i.test(error || "")) {
    return "Could not reach the SnipKeys app. Make sure it is running " +
      "on this computer, then try again.";
  }
  return error || "Something went wrong while filling.";
}

function showResult(response) {
  resultBox.textContent = "";

  if (!response || (!response.ok && !response.report)) {
    var err = document.createElement("p");
    err.className = "error";
    err.textContent = friendlyError(response && response.error);
    resultBox.appendChild(err);
    return;
  }

  var report = response.report;
  if (report.error) {
    var pageErr = document.createElement("p");
    pageErr.className = "error";
    pageErr.textContent = report.error;
    resultBox.appendChild(pageErr);
    return;
  }

  var summary = document.createElement("p");
  summary.className = "summary";
  summary.textContent =
    report.filled.length === 1
      ? "Filled 1 field."
      : "Filled " + report.filled.length + " fields.";
  resultBox.appendChild(summary);

  if (report.filled.length) {
    var list = document.createElement("ul");
    report.filled.forEach(function (item) {
      var li = document.createElement("li");
      li.textContent = item.label;
      list.appendChild(li);
    });
    resultBox.appendChild(list);
  }

  var notes = [];
  if (report.skipped.length) {
    notes.push(
      report.skipped.length +
        (report.skipped.length === 1 ? " field" : " fields") +
        " skipped (already filled, or no matching option)."
    );
  }
  if (report.noValue.length) {
    notes.push(
      report.noValue.length +
        (report.noValue.length === 1 ? " field has" : " fields have") +
        " no value in your profile yet."
    );
  }
  if (!report.filled.length && !report.skipped.length && !report.noValue.length) {
    notes.push("No profile fields were found on this page.");
  }
  notes.forEach(function (note) {
    var p = document.createElement("p");
    p.className = "muted";
    p.textContent = note;
    resultBox.appendChild(p);
  });
}

fillButton.addEventListener("click", function () {
  fillButton.disabled = true;
  var original = fillButton.textContent;
  fillButton.textContent = "Filling…";
  resultBox.textContent = "";
  chrome.runtime.sendMessage({ type: "fill-now" }, function (response) {
    fillButton.disabled = false;
    fillButton.textContent = original;
    if (chrome.runtime.lastError) {
      showResult({ ok: false, error: chrome.runtime.lastError.message });
    } else {
      showResult(response);
    }
    refreshStatus();
  });
});

document.getElementById("options").addEventListener("click", function () {
  chrome.runtime.openOptionsPage();
});

refreshStatus();
