const fields = ["preset", "jobs", "subtitles"];
const statusEl = document.getElementById("status");
const companionEl = document.getElementById("companion");

function setStatus(text, ok) {
  statusEl.textContent = text;
  statusEl.className = ok ? "ok" : "bad";
}

async function loadSettings() {
  const stored = await chrome.storage.local.get({
    preset: "mp4-1080",
    jobs: 3,
    subtitles: "",
  });
  document.getElementById("preset").value = stored.preset;
  document.getElementById("jobs").value = String(stored.jobs);
  document.getElementById("subtitles").value = stored.subtitles;
}

async function saveSettings() {
  await chrome.storage.local.set({
    preset: document.getElementById("preset").value,
    jobs: Number(document.getElementById("jobs").value),
    subtitles: document.getElementById("subtitles").value.trim(),
  });
}

fields.forEach((id) =>
  document.getElementById(id).addEventListener("change", saveSettings)
);

chrome.runtime.sendMessage({ type: "health" }, (response) => {
  if (response && response.ok) {
    companionEl.innerHTML =
      '<span class="ok">Companion app connected</span> (v' + response.version + ")";
  } else {
    companionEl.innerHTML =
      '<span class="bad">Companion app not running.</span> Start it with ' +
      "<code>youtube-batch-downloader --serve</code>";
  }
});

async function activeTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  return tabs[0];
}

function download(urls) {
  if (!urls.length) {
    setStatus("No YouTube videos found on this page.", false);
    return;
  }
  setStatus("Starting " + urls.length + " download(s)...", true);
  chrome.runtime.sendMessage({ type: "download", urls }, (response) => {
    if (response && response.ok) setStatus(response.message, true);
    else setStatus((response && response.error) || "Could not start.", false);
  });
}

document.getElementById("current").addEventListener("click", async () => {
  await saveSettings();
  const tab = await activeTab();
  download(tab && tab.url ? [tab.url] : []);
});

document.getElementById("all").addEventListener("click", async () => {
  await saveSettings();
  const tab = await activeTab();
  if (!tab || !tab.id) return download([]);
  chrome.tabs.sendMessage(tab.id, { type: "collect" }, (response) => {
    if (chrome.runtime.lastError || !response) {
      download(tab.url ? [tab.url] : []);
    } else {
      download(response.urls || []);
    }
  });
});

loadSettings();
