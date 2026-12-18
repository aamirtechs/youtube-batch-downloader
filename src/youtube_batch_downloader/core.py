"""Core option building for youtube-batch-downloader.

The option builder is deliberately free of any yt_dlp import so it can be
unit tested without network access or third party packages installed.
yt_dlp is imported lazily only when a real download or format listing runs.
"""

from __future__ import annotations

import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

# Every audio format yt-dlp can convert to with FFmpegExtractAudio.
AUDIO_FORMATS = ("mp3", "m4a", "aac", "opus", "vorbis", "flac", "alac", "wav")

# Containers yt-dlp accepts for --merge-output-format.
MERGE_FORMATS = ("mp4", "mkv", "webm", "mov", "avi", "flv")

HEIGHTS = (2160, 1440, 1080, 720, 480, 360, 240, 144)


def _video_selector(height: Optional[int] = None) -> str:
    if height:
        return f"bv*[height<={height}]+ba/b[height<={height}]/b"
    return "bv*+ba/b"


def _mp4_selector(height: Optional[int] = None) -> str:
    """Prefer H.264 video plus AAC audio: merging is then a fast remux."""
    cap = f"[height<={height}]" if height else ""
    return (
        f"bv*[ext=mp4][vcodec^=avc1]{cap}+ba[ext=m4a]"
        f"/bv*{cap}+ba/b{cap}/b"
    )


def _build_presets() -> dict[str, dict[str, Any]]:
    presets: dict[str, dict[str, Any]] = {
        # Best available quality in an MKV container (any codec).
        "best": {"format": _video_selector(), "merge_output_format": "mkv"},
        # Best available quality forced into MP4 (most compatible).
        "mp4-best": {"format": _mp4_selector(), "merge_output_format": "mp4"},
        "mkv-best": {"format": _video_selector(), "merge_output_format": "mkv"},
        "webm-best": {
            "format": "bv*[ext=webm]+ba[ext=webm]/bv*+ba/b",
            "merge_output_format": "webm",
        },
        # Video stream only, no audio track.
        "video-only": {"format": "bv/bv*"},
        # Best audio stream, kept in its original format (no conversion).
        "audio-best": {"format": "ba/b"},
        # Literally every format the source offers. Very large downloads.
        "all-formats": {"format": "all"},
    }
    for height in HEIGHTS:
        presets[f"mp4-{height}"] = {
            "format": _mp4_selector(height),
            "merge_output_format": "mp4",
        }
        presets[f"mkv-{height}"] = {
            "format": _video_selector(height),
            "merge_output_format": "mkv",
        }
        presets[f"webm-{height}"] = {
            "format": f"bv*[ext=webm][height<={height}]+ba[ext=webm]"
            f"/bv*[height<={height}]+ba/b[height<={height}]/b",
            "merge_output_format": "webm",
        }
        presets[f"video-only-{height}"] = {"format": f"bv[height<={height}]/bv*"}
    for audio in AUDIO_FORMATS:
        presets[audio] = {"format": "ba/b", "audio_format": audio}
    return presets


PRESETS: dict[str, dict[str, Any]] = _build_presets()

DEFAULT_OUTPUT_TEMPLATE = (
    "%(playlist_title|)s/%(playlist_index&{:03d} - |)s%(title)s [%(id)s].%(ext)s"
)


@dataclass
class DownloadOptions:
    urls: list[str] = field(default_factory=list)
    output_dir: str = "downloads"
    preset: str = "mp4-1080"
    format_selector: Optional[str] = None
    merge_format: Optional[str] = None
    audio_quality: str = "0"
    playlist_items: Optional[str] = None
    no_playlist: bool = False
    playlist_reverse: bool = False
    max_downloads: Optional[int] = None
    subtitles: Optional[str] = None
    auto_subtitles: bool = False
    subtitle_format: str = "srt/best"
    embed_thumbnail: bool = False
    write_thumbnail: bool = False
    embed_metadata: bool = False
    embed_chapters: bool = False
    write_info_json: bool = False
    archive: bool = True
    concurrent_fragments: int = 8
    rate_limit: Optional[str] = None
    retries: int = 10
    fragment_retries: int = 10
    cookies_from_browser: Optional[str] = None
    cookies_file: Optional[str] = None
    proxy: Optional[str] = None
    simulate: bool = False
    verbose: bool = False
    quiet: bool = False
    fail_fast: bool = False
    output_template: Optional[str] = None
    jobs: int = 1
    fast: bool = False
    external_downloader: Optional[str] = None


def parse_rate_limit(value: Optional[str]) -> Optional[int]:
    """Parse values like 500K, 5M, 1G or a plain byte count into bytes/sec."""
    if not value:
        return None
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([KMG])?\s*", value, re.IGNORECASE)
    if not match:
        raise ValueError(f"Invalid rate limit: {value!r} (examples: 500K, 5M, 1G)")
    amount = float(match.group(1))
    multiplier = {"K": 1024, "M": 1024**2, "G": 1024**3}.get(
        (match.group(2) or "").upper(), 1
    )
    return int(amount * multiplier)


def read_batch_file(path: str | Path) -> list[str]:
    """Read URLs from a text file, ignoring blank lines and # comments."""
    urls: list[str] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            urls.append(line)
    return urls


def collect_urls(urls: Iterable[str], batch_files: Iterable[str]) -> list[str]:
    """Merge positional URLs and batch files, keeping order, dropping dupes."""
    seen: set[str] = set()
    collected: list[str] = []
    for url in list(urls) + [u for f in batch_files for u in read_batch_file(f)]:
        url = url.strip()
        if url and url not in seen:
            seen.add(url)
            collected.append(url)
    return collected


def build_ydl_opts(options: DownloadOptions) -> dict[str, Any]:
    """Translate DownloadOptions into a yt-dlp options dict."""
    if options.preset not in PRESETS:
        raise ValueError(
            f"Unknown preset {options.preset!r}. "
            f"Choose one of: {', '.join(sorted(PRESETS))}"
        )
    preset = PRESETS[options.preset]
    output_dir = Path(options.output_dir)

    postprocessors: list[dict[str, Any]] = []
    audio_format = preset.get("audio_format")
    if audio_format and not options.format_selector:
        postprocessors.append(
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_format,
                "preferredquality": options.audio_quality,
            }
        )
    if options.embed_thumbnail:
        postprocessors.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    if options.embed_metadata or options.embed_chapters:
        postprocessors.append(
            {
                "key": "FFmpegMetadata",
                "add_metadata": options.embed_metadata,
                "add_chapters": options.embed_chapters,
            }
        )

    opts: dict[str, Any] = {
        "format": options.format_selector or preset["format"],
        "outtmpl": str(output_dir / (options.output_template or DEFAULT_OUTPUT_TEMPLATE)),
        "noplaylist": options.no_playlist,
        "playlistreverse": options.playlist_reverse,
        "ignoreerrors": not options.fail_fast,
        "continuedl": True,
        "windowsfilenames": True,
        "trim_file_name": 180,
        "concurrent_fragment_downloads": max(
            1, 16 if options.fast else options.concurrent_fragments
        ),
        "retries": options.retries,
        "fragment_retries": options.fragment_retries,
        "simulate": options.simulate,
        "verbose": options.verbose,
        "quiet": options.quiet,
        "no_warnings": options.quiet,
        "writethumbnail": options.write_thumbnail or options.embed_thumbnail,
        "writeinfojson": options.write_info_json,
        "postprocessors": postprocessors,
    }

    merge_format = options.merge_format or preset.get("merge_output_format")
    if merge_format and not audio_format:
        if merge_format not in MERGE_FORMATS:
            raise ValueError(
                f"Unknown merge format {merge_format!r}. "
                f"Choose one of: {', '.join(MERGE_FORMATS)}"
            )
        opts["merge_output_format"] = merge_format

    if options.playlist_items:
        opts["playlist_items"] = options.playlist_items
    if options.max_downloads:
        opts["max_downloads"] = options.max_downloads
    if options.archive:
        opts["download_archive"] = str(output_dir / ".download-archive.txt")
    rate_limit = parse_rate_limit(options.rate_limit)
    if rate_limit:
        opts["ratelimit"] = rate_limit
    if options.subtitles or options.auto_subtitles:
        opts["writesubtitles"] = bool(options.subtitles)
        opts["writeautomaticsub"] = options.auto_subtitles
        langs = [s.strip() for s in (options.subtitles or "en").split(",") if s.strip()]
        opts["subtitleslangs"] = langs
        opts["subtitlesformat"] = options.subtitle_format
    if options.cookies_from_browser:
        opts["cookiesfrombrowser"] = (options.cookies_from_browser,)
    if options.cookies_file:
        opts["cookiefile"] = options.cookies_file
    if options.proxy:
        opts["proxy"] = options.proxy
    if options.fast:
        # Larger HTTP chunks mean fewer round trips on fast connections.
        opts["http_chunk_size"] = 10 * 1024 * 1024
    downloader = options.external_downloader
    if downloader is None and options.fast and shutil.which("aria2c"):
        downloader = "aria2c"
    if downloader:
        opts["external_downloader"] = downloader
        if downloader == "aria2c":
            # 16 connections per file, split into 1 MiB pieces.
            opts["external_downloader_args"] = {
                "aria2c": ["-x", "16", "-s", "16", "-k", "1M"]
            }
    return opts


def _import_yt_dlp():
    try:
        import yt_dlp
    except ImportError as exc:  # pragma: no cover - exercised by users
        raise SystemExit(
            "yt-dlp is not installed. Run: pip install -r requirements.txt"
        ) from exc
    return yt_dlp


def _download_one(options: DownloadOptions, progress_hook=None) -> int:
    yt_dlp = _import_yt_dlp()
    opts = build_ydl_opts(options)
    if progress_hook is not None:
        opts["progress_hooks"] = [progress_hook]
    Path(options.output_dir).mkdir(parents=True, exist_ok=True)
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.download(options.urls)


def download(options: DownloadOptions, progress_hook=None) -> int:
    """Download every URL (videos and playlists). Returns yt-dlp exit code.

    With jobs above 1, separate URLs download in parallel. That is how a
    playlist sent by the browser extension (one URL per video) downloads
    several videos at once instead of one after another.
    """
    if not options.urls:
        raise ValueError("No URLs given. Pass URLs or use --batch-file.")
    jobs = max(1, options.jobs)
    if options.fast and jobs == 1 and len(options.urls) > 1:
        jobs = 3
    if jobs == 1 or len(options.urls) == 1:
        return _download_one(options, progress_hook)

    def run(index_url):
        index, url = index_url
        # A shared archive file would race between workers, so each worker
        # gets its own and they are merged back afterwards.
        worker = replace(options, urls=[url], jobs=1)
        if worker.archive:
            worker = replace(
                worker,
                output_template=worker.output_template,
            )
            archive_dir = Path(worker.output_dir)
            archive_dir.mkdir(parents=True, exist_ok=True)
            worker_archive = archive_dir / f".download-archive-{index}.txt"
            main_archive = archive_dir / ".download-archive.txt"
            if main_archive.exists():
                worker_archive.write_text(
                    main_archive.read_text(encoding="utf-8"), encoding="utf-8"
                )
            code = _download_with_archive(worker, worker_archive, progress_hook)
            return code, worker_archive
        return _download_one(worker, progress_hook), None

    codes = []
    archives = []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for code, archive in pool.map(run, enumerate(options.urls)):
            codes.append(code)
            if archive is not None:
                archives.append(archive)
    if archives:
        main_archive = Path(options.output_dir) / ".download-archive.txt"
        seen = []
        for archive in archives:
            if archive.exists():
                for line in archive.read_text(encoding="utf-8").splitlines():
                    if line and line not in seen:
                        seen.append(line)
                archive.unlink()
        if seen:
            main_archive.write_text("\n".join(seen) + "\n", encoding="utf-8")
    return 0 if all(code == 0 for code in codes) else 1


def _download_with_archive(options, archive_path, progress_hook=None) -> int:
    yt_dlp = _import_yt_dlp()
    opts = build_ydl_opts(options)
    opts["download_archive"] = str(archive_path)
    if progress_hook is not None:
        opts["progress_hooks"] = [progress_hook]
    Path(options.output_dir).mkdir(parents=True, exist_ok=True)
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.download(options.urls)


def _format_size(num_bytes: Any) -> str:
    if not isinstance(num_bytes, (int, float)) or not num_bytes:
        return "-"
    size = float(num_bytes)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{size:.1f}{unit}"
        size /= 1024
    return "-"


def format_table(info: dict[str, Any]) -> str:
    """Render the available formats of one video as a plain text table."""
    lines = [
        f"{info.get('title', 'Untitled')} [{info.get('id', '?')}]",
        f"{'ID':<10} {'EXT':<6} {'RESOLUTION':<12} {'FPS':<5} "
        f"{'SIZE':<10} {'VCODEC':<14} {'ACODEC':<14} NOTE",
    ]
    for fmt in info.get("formats") or []:
        resolution = fmt.get("resolution") or (
            f"{fmt['width']}x{fmt['height']}" if fmt.get("height") else "audio only"
        )
        lines.append(
            f"{str(fmt.get('format_id', '-')):<10} {str(fmt.get('ext', '-')):<6} "
            f"{str(resolution):<12} {str(fmt.get('fps') or '-'):<5} "
            f"{_format_size(fmt.get('filesize') or fmt.get('filesize_approx')):<10} "
            f"{str(fmt.get('vcodec') or '-'):<14} {str(fmt.get('acodec') or '-'):<14} "
            f"{fmt.get('format_note') or ''}"
        )
    return "\n".join(lines)


def list_formats(options: DownloadOptions) -> list[str]:
    """Return a format table for every video behind the given URLs."""
    if not options.urls:
        raise ValueError("No URLs given. Pass URLs or use --batch-file.")
    yt_dlp = _import_yt_dlp()
    opts = build_ydl_opts(options)
    opts.update({"simulate": True, "quiet": True, "no_warnings": True})
    opts.pop("download_archive", None)
    tables: list[str] = []
    with yt_dlp.YoutubeDL(opts) as ydl:
        for url in options.urls:
            info = ydl.extract_info(url, download=False)
            if not info:
                continue
            entries = info.get("entries") if info.get("_type") == "playlist" else None
            if entries:
                for entry in entries:
                    if entry:
                        tables.append(format_table(entry))
            else:
                tables.append(format_table(info))
    return tables
