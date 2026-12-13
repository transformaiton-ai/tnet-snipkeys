/*
 * TNet SnipKeys Fill — background service worker (Manifest V3).
 *
 * Talks ONLY to the SnipKeys desktop app on this computer:
 *   http://127.0.0.1:<port>   (default port 47821)
 * Every request carries the pairing token the user pasted in Options:
 *   X-SnipKeys-Token: <token>
 *
 * Two fill paths:
 *   1. Desktop-initiated: long-poll GET /command?wait=25; on a
 *      {type:"fill"} command, fill the active tab and POST /result.
 *   2. Popup-initiated: runtime message {type:"fill-now"} ->
 *      GET /profile, fill the active tab, reply with the report.
 * Plus {type:"status"} -> {hasToken, lastPollOk, lastError}
 * (lastPollOk is a Date.now() timestamp of the last successful poll or
 * health check, or null if none yet).
 */
"use strict";

var DEFAULT_PORT = 47821;
var POLL_WAIT_SECONDS = 25;
var POLL_TIMEOUT_MS = 35000;
var QUICK_TIMEOUT_MS = 5000;
var FAILURE_BACKOFF_MS = 5000;
var NO_TOKEN_RETRY_MS = 30000;
var ALARM_NAME = "snipkeys-poll-keepalive";

var polling = false;
var lastPollOk = null;
var lastError = null;
var wakeResolvers = [];

function sleep(ms) {
  return new Promise(function (resolve) {
    var timer = setTimeout(function () {
      wakeResolvers = wakeResolvers.filter(function (r) {
        return r !== wake;
      });
      resolve();
    }, ms);
    function wake() {
      clearTimeout(timer);
      resolve();
    }
    wakeResolvers.push(wake);
  });
}

// Interrupt a backoff / no-token sleep (e.g. the user just saved a token).
function wakeUp() {
  var resolvers = wakeResolvers;
  wakeResolvers = [];
  resolvers.forEach(function (resolve) {
    resolve();
  });
}

function getSettings() {
  return chrome.storage.local
    .get(["token", "port"])
    .then(function (stored) {
      var port = parseInt(stored.port, 10);
      if (!port || port < 1 || port > 65535) port = DEFAULT_PORT;
      return {
        token: typeof stored.token === "string" ? stored.token.trim() : "",
        port: port
      };
    });
}

function baseUrl(settings) {
  return "http://127.0.0.1:" + settings.port;
}

function apiFetch(settings, path, options) {
  options = options || {};
  var controller = new AbortController();
  var timeout = setTimeout(
    function () {
      controller.abort();
    },
    options.timeoutMs || QUICK_TIMEOUT_MS
  );
  var headers = { "X-SnipKeys-Token": settings.token };
  var init = {
    method: options.method || "GET",
    headers: headers,
    signal: controller.signal
  };
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }
  return fetch(baseUrl(settings) + path, init)
    .then(function (response) {
      if (!response.ok) {
        throw new Error("SnipKeys app answered HTTP " + response.status);
      }
      return response.json();
    })
    .finally(function () {
      clearTimeout(timeout);
    });
}

function errorMessage(err) {
  if (!err) return "Unknown error";
  if (err.name === "AbortError") return "Timed out talking to the SnipKeys app";
  return String(err.message || err);
}

function emptyReport(tab, error) {
  return {
    filled: [],
    skipped: [],
    noValue: [],
    url: (tab && tab.url) || "",
    title: (tab && tab.title) || "",
    error: error
  };
}

/**
 * Fill the active tab of the current window. Resolves with the report
 * from the page; rejects only on unexpected internal errors — page-level
 * problems (chrome:// tab, injection blocked) come back as a report
 * with an `error` field so the desktop app still gets a result.
 */
function fillActiveTab(profile, overwrite) {
  return chrome.tabs
    .query({ active: true, currentWindow: true })
    .then(function (tabs) {
      var tab = tabs && tabs[0];
      if (!tab || typeof tab.id !== "number") {
        return emptyReport(null, "No active tab to fill.");
      }
      if (!/^https?:\/\//.test(tab.url || "")) {
        return emptyReport(
          tab,
          "SnipKeys can only fill http/https pages. Open the form page " +
            "in the active tab and try again."
        );
      }
      return chrome.scripting
        .executeScript({
          target: { tabId: tab.id },
          files: ["matcher.js", "content.js"]
        })
        .then(function () {
          return chrome.scripting.executeScript({
            target: { tabId: tab.id },
            func: function (profileArg, overwriteArg) {
              return window.__snipKeysFill(profileArg, overwriteArg);
            },
            args: [profile || {}, !!overwrite]
          });
        })
        .then(function (results) {
          var report = results && results[0] && results[0].result;
          if (!report) {
            return emptyReport(tab, "The page did not return a fill report.");
          }
          return report;
        })
        .catch(function (err) {
          return emptyReport(
            tab,
            "Could not fill this page: " + errorMessage(err) +
              " — if this keeps happening, open the extension options and click Grant page access."
          );
        });
    });
}

function handleCommand(settings, command) {
  if (!command || command.type !== "fill") return Promise.resolve();
  return fillActiveTab(command.profile || {}, !!command.overwrite)
    .catch(function (err) {
      return emptyReport(null, errorMessage(err));
    })
    .then(function (report) {
      return apiFetch(settings, "/result", {
        method: "POST",
        body: { id: command.id, report: report }
      });
    })
    .catch(function (err) {
      // The fill may have happened; only reporting it back failed.
      lastError = "Could not send the fill result to the app: " +
        errorMessage(err);
    });
}

async function pollLoop() {
  if (polling) return;
  polling = true;
  try {
    for (;;) {
      try {
        var settings = await getSettings();
        if (!settings.token) {
          lastError = "no-token";
          await sleep(NO_TOKEN_RETRY_MS);
          continue;
        }
        var data = await apiFetch(
          settings,
          "/command?wait=" + POLL_WAIT_SECONDS,
          { timeoutMs: POLL_TIMEOUT_MS }
        );
        lastPollOk = Date.now();
        lastError = null;
        if (data && data.command) {
          await handleCommand(settings, data.command);
        }
      } catch (err) {
        lastError = errorMessage(err);
        await sleep(FAILURE_BACKOFF_MS);
      }
    }
  } finally {
    polling = false;
  }
}

function ensureAlarm() {
  chrome.alarms.create(ALARM_NAME, { periodInMinutes: 1 });
}

// Service workers are killed when idle; the 1-minute alarm revives us
// and restarts the poll loop if it died with the worker.
chrome.alarms.onAlarm.addListener(function (alarm) {
  if (alarm.name === ALARM_NAME) pollLoop();
});

chrome.runtime.onInstalled.addListener(function () {
  ensureAlarm();
  pollLoop();
});
chrome.runtime.onStartup.addListener(function () {
  ensureAlarm();
  pollLoop();
});

// If the token/port changes in Options, retry immediately.
chrome.storage.onChanged.addListener(function (changes, area) {
  if (area === "local" && (changes.token || changes.port)) {
    wakeUp();
    pollLoop();
  }
});

chrome.runtime.onMessage.addListener(function (message, sender, sendResponse) {
  if (!message || typeof message.type !== "string") return false;

  if (message.type === "status") {
    getSettings()
      .then(function (settings) {
        if (!settings.token) {
          sendResponse({
            hasToken: false,
            lastPollOk: lastPollOk,
            lastError: "no-token"
          });
          return null;
        }
        // Quick health check so the popup status is current, not stale.
        return apiFetch(settings, "/health", { timeoutMs: 2000 })
          .then(function () {
            lastPollOk = Date.now();
            lastError = null;
          })
          .catch(function (err) {
            lastError = errorMessage(err);
          })
          .then(function () {
            sendResponse({
              hasToken: true,
              lastPollOk: lastPollOk,
              lastError: lastError
            });
          });
      })
      .catch(function (err) {
        sendResponse({
          hasToken: false,
          lastPollOk: lastPollOk,
          lastError: errorMessage(err)
        });
      });
    return true; // async sendResponse
  }

  if (message.type === "fill-now") {
    getSettings()
      .then(function (settings) {
        if (!settings.token) {
          sendResponse({ ok: false, error: "no-token" });
          return null;
        }
        return apiFetch(settings, "/profile")
          .then(function (data) {
            lastPollOk = Date.now();
            lastError = null;
            return fillActiveTab(
              (data && data.profile) || {},
              !!(data && data.overwrite)
            );
          })
          .then(function (report) {
            sendResponse({ ok: !report.error, report: report, error: report.error || null });
          })
          .catch(function (err) {
            lastError = errorMessage(err);
            sendResponse({ ok: false, error: lastError });
          });
      })
      .catch(function (err) {
        sendResponse({ ok: false, error: errorMessage(err) });
      });
    return true; // async sendResponse
  }

  if (message.type === "settings-updated") {
    wakeUp();
    pollLoop();
    sendResponse({ ok: true });
    return false;
  }

  return false;
});

// Top level: (re)start whenever the worker spins up.
ensureAlarm();
pollLoop();
