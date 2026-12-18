# YouTube Batch Downloader

Download multiple YouTube videos, or whole playlists, in the format you
choose. Free and open source, with no server, no API key, and no paid
service anywhere in the stack.

Built on [yt-dlp](https://github.com/yt-dlp/yt-dlp) for extraction and
[ffmpeg](https://ffmpeg.org/) for merging and converting. Both are free.

> Only download content you own, have permission to download, or that is
> in the public domain. Respect YouTube's Terms of Service and the rights
> of creators.

## Why it costs nothing

| Piece | Cost |
| --- | --- |
| This repository (public, on GitHub) | Free |
| Python 3.10+ | Free |
| yt-dlp | Free, open source |
| ffmpeg | Free, open source |
| Hosting or API keys | None needed, it runs on your own computer |

It is a local tool, not a hosted website. That is deliberate: a public
download website would need paid bandwidth and storage, and would carry
legal risk. Running locally avoids both.

## Features

- Multiple videos in one command, or a whole playlist, or a text file of URLs
- Every supported output format, via simple presets:
  - Video: `best`, plus `mp4`, `mkv`, and `webm` at 144p, 240p, 360p,
    480p, 720p, 1080p, 1440p, and 2160p (4K), and `video-only` variants
  - Audio: `mp3`, `m4a`, `aac`, `opus`, `vorbis`, `flac`, `alac`, `wav`,
    and `audio-best` (original stream, no conversion)
  - `all-formats`: literally every stream the source offers (huge)
  - Or any custom yt-dlp format selector with `-f`
- `--list-formats` shows every format a video offers before you choose
- Playlist controls: pick items (`1-5,8`), reverse order, cap the count
- Subtitles (including auto-generated), thumbnails, embedded metadata
  and chapters
- Resume friendly: interrupted downloads continue, and a download
  archive skips videos you already have when you rerun a playlist
- One bad URL does not stop the batch
- Simple desktop window with `--gui` for people who prefer clicking
- Works for other sites yt-dlp supports too, not only YouTube

## Install

You need Python 3.10 or newer, and ffmpeg on your PATH for merging
separate video and audio streams and for audio conversion.

```bash
git clone https://github.com/aamirtechs/youtube-batch-downloader.git
cd youtube-batch-downloader
pip install -r requirements.txt
```

Install ffmpeg:

- Windows: `winget install ffmpeg`
- macOS: `brew install ffmpeg`
- Ubuntu or Debian: `sudo apt install ffmpeg`

Optional, to get the `youtube-batch-downloader` command everywhere:

```bash
pip install .
```

Without installing, run it as `python -m youtube_batch_downloader` from
the `src` folder, or set `PYTHONPATH=src`.

## Usage

```bash
# Two videos at 1080p MP4 (the default preset)
youtube-batch-downloader "VIDEO_URL_1" "VIDEO_URL_2"

# A whole playlist as MP3 files
youtube-batch-downloader "PLAYLIST_URL" --preset mp3

# Best possible quality, MKV container
youtube-batch-downloader "VIDEO_URL" --preset best

# 4K MP4, with English subtitles and embedded thumbnail
youtube-batch-downloader "VIDEO_URL" --preset mp4-2160 --subtitles en --embed-thumbnail

# Only items 1 to 5 and item 8 of a playlist, as 720p MP4
youtube-batch-downloader "PLAYLIST_URL" --preset mp4-720 --playlist-items 1-5,8

# A batch file with one URL per line (see examples/urls.txt)
youtube-batch-downloader --batch-file urls.txt --preset mkv-1080 -o "D:/Videos"

# See every format a video offers, then pick one by ID
youtube-batch-downloader "VIDEO_URL" --list-formats
youtube-batch-downloader "VIDEO_URL" -f "137+140"

# Desktop window
youtube-batch-downloader --gui
```

Files land in `downloads/` by default. Playlist videos go into a folder
named after the playlist, numbered in playlist order. Rerunning the same
command skips videos already downloaded. Use `--no-archive` to force a
fresh download.

Run `youtube-batch-downloader --help` for every option, including rate
limiting, proxies, and using cookies from your own browser for videos
only your account can see.

## Notes on formats

YouTube serves most videos as separate video and audio streams. ffmpeg
merges them into one file, which is why it is required for quality above
720p and for audio conversion. If a video does not offer the exact
height you asked for, the closest format at or below it is used.

`all-formats` is available because some people ask for it, but be warned:
it downloads every stream separately and can be many gigabytes for one
video.

## Development

```bash
python -m unittest discover -s tests -v
```

The tests cover preset and option building and need no network access.

## License

MIT. See [LICENSE](LICENSE).
