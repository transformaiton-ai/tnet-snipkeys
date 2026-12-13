"use strict";

var DEFAULT_PORT = 47821;

var tokenInput = document.getElementById("token");
var portInput = document.getElementById("port");
var message = document.getElementById("message");
var toggleButton = document.getElementById("toggle-token");

function setMessage(kind, text) {
  message.className = kind || "";
  message.textContent = text;
}

function readForm() {
  var port = parseInt(portInput.value, 10);
  if (!port || port < 1 || port > 65535) port = DEFAULT_PORT;
  return { token: tokenInput.value.trim(), port: port };
}

chrome.storage.local.get(["token", "port"], function (stored) {
  if (stored && typeof stored.token === "string") {
    tokenInput.value = stored.token;
  }
  if (stored && stored.port) {
    portInput.value = stored.port;
  }
});

toggleButton.addEventListener("click", function () {
  var showing = tokenInput.type === "text";
  tokenInput.type = showing ? "password" : "text";
  toggleButton.textContent = showing ? "Show" : "Hide";
  tokenInput.focus();
});

document.getElementById("save").addEventListener("click", function () {
  var settings = readForm();
  portInput.value = settings.port;
  chrome.storage.local.set(settings, function () {
    if (chrome.runtime.lastError) {
      setMessage("bad", "Could not save: " + chrome.runtime.lastError.message);
      return;
    }
    chrome.runtime.sendMessage({ type: "settings-updated" }, function () {
      void chrome.runtime.lastError; // background may be waking up; fine
    });
    setMessage(
      "ok",
      settings.token
        ? "Saved. Now click “Test connection” to check the pairing."
        : "Saved — but the token is empty, so filling will not work yet."
    );
  });
});

document.getElementById("test").addEventListener("click", function () {
  var settings = readForm();
  if (!settings.token) {
    setMessage("bad", "Paste the pairing token first, then test.");
    tokenInput.focus();
    return;
  }
  setMessage("", "Testing…");
  var controller = new AbortController();
  var timeout = setTimeout(function () {
    controller.abort();
  }, 4000);
  fetch("http://127.0.0.1:" + settings.port + "/health", {
    headers: { "X-SnipKeys-Token": settings.token },
    signal: controller.signal
  })
    .then(function (response) {
      if (response.status === 401 || response.status === 403) {
        throw new Error(
          "The app answered, but rejected the token. Copy it again from " +
            "the SnipKeys app and re-paste."
        );
      }
      if (!response.ok) {
        throw new Error("The app answered HTTP " + response.status + ".");
      }
      return response.json();
    })
    .then(function (data) {
      if (data && data.ok) {
        setMessage(
          "ok",
          "Connected to " +
            (data.app || "TNet SnipKeys") +
            (data.version ? " v" + data.version : "") +
            ". Pairing works — remember to click Save if you changed anything."
        );
      } else {
        setMessage("bad", "Something answered, but it was not SnipKeys.");
      }
    })
    .catch(function (err) {
      if (err && err.name === "AbortError") {
        setMessage(
          "bad",
          "No answer from the SnipKeys app. Is it running on this " +
            "computer, and is the port right?"
        );
      } else if (err instanceof TypeError) {
        setMessage(
          "bad",
          "Could not reach the SnipKeys app. Make sure it is running " +
            "on this computer, then test again."
        );
      } else {
        setMessage("bad", String((err && err.message) || err));
      }
    })
    .finally(function () {
      clearTimeout(timeout);
    });
});


// Desktop-initiated fill needs host access beyond activeTab (which only
// covers clicks on the extension itself). Request it as an optional
// permission from this user click — never demanded at install time.
const grantBtn = document.getElementById("grant");
if (grantBtn) {
  grantBtn.addEventListener("click", async () => {
    try {
      const granted = await chrome.permissions.request({
        origins: ["http://*/*", "https://*/*"]
      });
      setMessage(granted ? "ok" : "bad", granted
        ? "Page access granted ✔ The desktop Fill button can now fill forms."
        : "Page access not granted — the extension popup button still works.");
    } catch (err) {
      setMessage("bad", "Could not request page access: " + err.message);
    }
  });
}
