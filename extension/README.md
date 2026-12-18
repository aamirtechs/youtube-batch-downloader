# Browser extension

Adds a **Download** button to:

- the video you are watching
- every item in a playlist, plus a **Download all in playlist** button
- every video in lists: home, search results, channel pages and up next

Pick your format once in the extension popup (MP4 1080p, 4K, MP3, FLAC
and more), then every button uses it.

## Why a companion app

A browser extension cannot run yt-dlp or ffmpeg, and YouTube serves
video and audio as separate streams that must be merged. So the
extension sends the links to the free companion app on your own
computer, which downloads them fast, several videos in parallel.

If the companion is not running, the extension opens the free
[command builder](https://aamirtechs.github.io/youtube-batch-downloader/)
with your links and format already filled in, so you are never stuck.

## Install (free, two minutes)

1. Install the main tool and start the companion:

   ```bash
   pip install .
   youtube-batch-downloader --serve
   ```

   Keep that window open while you browse.

2. In Chrome or Edge, open `chrome://extensions`, turn on
   **Developer mode**, click **Load unpacked**, and select this
   `extension` folder.

3. Open any YouTube video, playlist or list. Download buttons appear
   automatically. Click one.

Firefox: open `about:debugging`, choose **This Firefox**, then
**Load Temporary Add-on** and select `manifest.json` in this folder.

## Privacy

The extension only runs on youtube.com, only talks to
`127.0.0.1` on your own computer, and collects nothing. Your links
never go to any server.

Only download content you own, have permission to download, or that is
in the public domain.
