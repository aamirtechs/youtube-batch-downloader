// Adds a Download button to the video you are watching, to every
// playlist item, and to every video in lists (home, search, channel,
// up next). A Download all button appears on playlist pages.

(function () {
  "use strict";
  if (window.__youtubeBatchDownloader) return;
  window.__youtubeBatchDownloader = true;

  const STYLE = `
    .ybd-btn{display:inline-flex;align-items:center;gap:6px;margin:6px 8px 6px 0;
      padding:6px 14px;border:none;border-radius:999px;background:#ff3b30;color:#fff;
      font:600 13px/1.4 system-ui,sans-serif;cursor:pointer;white-space:nowrap}
    .ybd-btn:hover{background:#e02e24}
    .ybd-btn:disabled{opacity:.65;cursor:default}
    .ybd-btn.ybd-all{padding:9px 18px;font-size:14px}
    .ybd-toast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%);
      background:#1a1a20;color:#fff;padding:12px 20px;border-radius:12px;z-index:99999;
      font:500 14px/1.45 system-ui,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.45);
      max-width:min(92vw,560px);text-align:center}
  `;
  const style = document.createElement("style");
  style.textContent = STYLE;
  document.documentElement.appendChild(style);

  function toast(text) {
    document.querySelectorAll(".ybd-toast").forEach((el) => el.remove());
    const el = document.createElement("div");
    el.className = "ybd-toast";
    el.textContent = text;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 6000);
  }

  function videoUrlFromHref(href) {
    try {
      const url = new URL(href, location.origin);
      const id = url.searchParams.get("v");
      if (id) return "https://www.youtube.com/watch?v=" + id;
      if (url.pathname.startsWith("/shorts/")) {
        return "https://www.youtube.com/watch?v=" + url.pathname.split("/")[2];
      }
    } catch (e) { /* not a video link */ }
    return null;
  }

  function sendDownload(urls, button) {
    const original = button ? button.textContent : "";
    if (button) {
      button.disabled = true;
      button.textContent = "Starting...";
    }
    chrome.runtime.sendMessage({ type: "download", urls }, (response) => {
      if (button) {
        button.disabled = false;
        button.textContent = original;
      }
      if (chrome.runtime.lastError) {
        toast("Extension error: " + chrome.runtime.lastError.message);
      } else if (response && response.ok) {
        toast(response.message + " Check the companion window for progress.");
      } else {
        toast((response && response.error) || "Could not start the download.");
      }
    });
  }

  function makeButton(label, urls, extraClass) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ybd-btn" + (extraClass ? " " + extraClass : "");
    button.textContent = label;
    button.title = "Download with YouTube Batch Downloader";
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      sendDownload(typeof urls === "function" ? urls() : urls, button);
    });
    return button;
  }

  function collectPlaylistUrls() {
    const urls = [];
    document
      .querySelectorAll(
        "ytd-playlist-video-renderer a#video-title, " +
        "ytd-playlist-panel-video-renderer a#wc-endpoint, " +
        "ytd-playlist-video-renderer a#thumbnail"
      )
      .forEach((anchor) => {
        const url = videoUrlFromHref(anchor.href);
        if (url && !urls.includes(url)) urls.push(url);
      });
    return urls;
  }

  function collectPageUrls() {
    const urls = collectPlaylistUrls();
    document
      .querySelectorAll("a#video-title, a#thumbnail, a.yt-simple-endpoint[href*='/watch']")
      .forEach((anchor) => {
        const url = videoUrlFromHref(anchor.href);
        if (url && !urls.includes(url)) urls.push(url);
      });
    const current = videoUrlFromHref(location.href);
    if (current && !urls.includes(current)) urls.unshift(current);
    return urls;
  }

  function addWatchButton() {
    if (!location.pathname.startsWith("/watch")) return;
    if (document.querySelector(".ybd-watch")) return;
    const title =
      document.querySelector("ytd-watch-metadata h1") ||
      document.querySelector("h1.ytd-watch-metadata") ||
      document.querySelector("#title h1");
    const url = videoUrlFromHref(location.href);
    if (!title || !url) return;
    const button = makeButton("Download this video", [url], "ybd-watch");
    title.insertAdjacentElement("afterend", button);
  }

  function addPlaylistAllButton() {
    const isPlaylistPage = location.pathname.startsWith("/playlist");
    const header =
      document.querySelector("ytd-playlist-header-renderer #actions") ||
      document.querySelector("ytd-playlist-header-renderer") ||
      document.querySelector("ytd-playlist-panel-renderer #header-contents");
    if (!header || document.querySelector(".ybd-all")) return;
    if (!isPlaylistPage && !document.querySelector("ytd-playlist-panel-renderer")) return;
    const button = makeButton(
      "Download all in playlist",
      () => {
        const urls = collectPlaylistUrls();
        if (!urls.length) toast("No playlist videos are loaded yet. Scroll a little, then try again.");
        return urls;
      },
      "ybd-all"
    );
    header.appendChild(button);
  }

  const ITEM_SELECTORS = [
    "ytd-playlist-video-renderer",
    "ytd-playlist-panel-video-renderer",
    "ytd-video-renderer",
    "ytd-rich-item-renderer",
    "ytd-compact-video-renderer",
    "ytd-grid-video-renderer",
    "ytd-reel-item-renderer",
  ].join(",");

  function addItemButtons() {
    document.querySelectorAll(ITEM_SELECTORS).forEach((item) => {
      if (item.dataset.ybdDone) return;
      const anchor =
        item.querySelector("a#video-title") ||
        item.querySelector("a#thumbnail") ||
        item.querySelector("a[href*='/watch']") ||
        item.querySelector("a[href*='/shorts/']");
      if (!anchor) return;
      const url = videoUrlFromHref(anchor.href);
      if (!url) return;
      item.dataset.ybdDone = "1";
      const host =
        item.querySelector("#meta") ||
        item.querySelector("#details") ||
        item.querySelector("#dismissible") ||
        item;
      host.appendChild(makeButton("Download", [url]));
    });
  }

  let scheduled = false;
  function scan() {
    if (scheduled) return;
    scheduled = true;
    setTimeout(() => {
      scheduled = false;
      addWatchButton();
      addPlaylistAllButton();
      addItemButtons();
    }, 250);
  }

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message && message.type === "collect") {
      sendResponse({ urls: collectPageUrls() });
    }
    return false;
  });

  new MutationObserver(scan).observe(document.documentElement, {
    childList: true,
    subtree: true,
  });
  document.addEventListener("yt-navigate-finish", scan);
  scan();
})();
