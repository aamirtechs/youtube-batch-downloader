// Sends download jobs to the local companion app. If the companion is
// not running, opens the free command builder page with the links and
// format prefilled, so the user is never stuck.

const COMPANION = "http://127.0.0.1:8765";
const BUILDER = "https://aamirtechs.github.io/youtube-batch-downloader/";

async function settings() {
  const stored = await chrome.storage.local.get({
    preset: "mp4-1080",
    jobs: 3,
    subtitles: "",
    embedThumbnail: false,
  });
  return stored;
}

async function startDownload(urls) {
  const clean = [...new Set(urls.filter(Boolean))];
  if (!clean.length) return { ok: false, error: "No video links found." };
  const config = await settings();
  try {
    const response = await fetch(COMPANION + "/download", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Youtube-Batch-Downloader": "1",
      },
      body: JSON.stringify({
        urls: clean,
        preset: config.preset,
        jobs: Number(config.jobs) || 3,
        subtitles: config.subtitles || null,
        embed_thumbnail: Boolean(config.embedThumbnail),
      }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      return { ok: false, error: data.error || "Companion refused the job." };
    }
    return { ok: true, message: data.message || "Download started." };
  } catch (error) {
    const params = new URLSearchParams({
      urls: clean.join("\n"),
      preset: config.preset,
    });
    await chrome.tabs.create({ url: BUILDER + "?" + params.toString() + "#builder" });
    return {
      ok: false,
      fallback: true,
      error:
        "Companion app is not running, so I opened the command builder with your links ready. Start it with: youtube-batch-downloader --serve",
    };
  }
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message && message.type === "download") {
    startDownload(message.urls || []).then(sendResponse);
    return true;
  }
  if (message && message.type === "health") {
    fetch(COMPANION + "/health", {
      headers: { "X-Youtube-Batch-Downloader": "1" },
    })
      .then((r) => r.json())
      .then((data) => sendResponse({ ok: true, version: data.version }))
      .catch(() => sendResponse({ ok: false }));
    return true;
  }
  return false;
});
