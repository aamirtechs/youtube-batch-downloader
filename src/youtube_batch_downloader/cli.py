"""Command line interface for youtube-batch-downloader."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .core import (
    MERGE_FORMATS,
    PRESETS,
    DownloadOptions,
    collect_urls,
    download,
    list_formats,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="youtube-batch-downloader",
        description=(
            "Download multiple YouTube videos or whole playlists in the "
            "format you choose. Built on yt-dlp and ffmpeg, both free."
        ),
        epilog=(
            "Examples:\n"
            "  youtube-batch-downloader URL1 URL2 --preset mp4-1080\n"
            "  youtube-batch-downloader PLAYLIST_URL --preset mp3\n"
            "  youtube-batch-downloader --batch-file urls.txt --preset best\n"
            "  youtube-batch-downloader URL --list-formats\n"
            "  youtube-batch-downloader --gui\n"
            "\nOnly download content you own, have permission to download, "
            "or that is in the public domain."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("urls", nargs="*", help="Video or playlist URLs")
    parser.add_argument(
        "--batch-file",
        action="append",
        default=[],
        metavar="FILE",
        help="Text file with one URL per line (# comments allowed). Repeatable.",
    )
    parser.add_argument(
        "-o", "--output-dir", default="downloads", help="Folder to save into"
    )
    parser.add_argument(
        "--preset",
        default="mp4-1080",
        choices=sorted(PRESETS),
        help="Output format preset (default: mp4-1080). "
        "Video: best, mp4/mkv/webm at 144p to 2160p, video-only. "
        "Audio: mp3, m4a, aac, opus, vorbis, flac, alac, wav, audio-best. "
        "all-formats downloads every format the source offers.",
    )
    parser.add_argument(
        "-f",
        "--format",
        dest="format_selector",
        metavar="SELECTOR",
        help="Custom yt-dlp format selector, overrides --preset "
        "(example: '137+140' or 'bv*[height<=720]+ba/b')",
    )
    parser.add_argument(
        "--merge-format",
        choices=MERGE_FORMATS,
        help="Container used when merging separate video and audio streams",
    )
    parser.add_argument(
        "--audio-quality",
        default="0",
        help="Audio quality for converted audio: 0 (best) to 10, or a bitrate like 320K",
    )
    parser.add_argument(
        "--list-formats",
        action="store_true",
        help="List every format available for the given URLs and exit",
    )
    parser.add_argument(
        "--playlist-items",
        metavar="ITEMS",
        help="Only these playlist items, for example '1-5,8,10-12'",
    )
    parser.add_argument(
        "--no-playlist",
        action="store_true",
        help="If a URL contains both a video and a playlist, take only the video",
    )
    parser.add_argument(
        "--playlist-reverse", action="store_true", help="Download playlist in reverse"
    )
    parser.add_argument(
        "--max-downloads", type=int, help="Stop after this many videos"
    )
    parser.add_argument(
        "--subtitles",
        metavar="LANGS",
        help="Download subtitles for these languages, comma separated (example: en,ur)",
    )
    parser.add_argument(
        "--auto-subtitles",
        action="store_true",
        help="Also download auto-generated subtitles",
    )
    parser.add_argument(
        "--subtitle-format",
        default="srt/best",
        help="Subtitle format preference (default: srt/best)",
    )
    parser.add_argument("--embed-thumbnail", action="store_true", help="Embed cover art")
    parser.add_argument("--write-thumbnail", action="store_true", help="Save thumbnail file")
    parser.add_argument("--embed-metadata", action="store_true", help="Embed title and artist")
    parser.add_argument("--embed-chapters", action="store_true", help="Embed chapters")
    parser.add_argument("--write-info-json", action="store_true", help="Save metadata JSON")
    parser.add_argument(
        "--no-archive",
        action="store_true",
        help="Do not skip videos already downloaded in earlier runs",
    )
    parser.add_argument(
        "--concurrent-fragments",
        type=int,
        default=4,
        help="Parallel fragment downloads per video (default: 4)",
    )
    parser.add_argument(
        "--rate-limit", metavar="RATE", help="Limit speed, for example 500K or 5M"
    )
    parser.add_argument("--retries", type=int, default=10, help="Retry count (default: 10)")
    parser.add_argument(
        "--cookies-from-browser",
        metavar="BROWSER",
        help="Use cookies from your own browser (chrome, firefox, edge) "
        "for videos only your account can see",
    )
    parser.add_argument("--cookies-file", metavar="FILE", help="Netscape cookies.txt file")
    parser.add_argument("--proxy", metavar="URL", help="Proxy URL")
    parser.add_argument(
        "--output-template",
        metavar="TEMPLATE",
        help="Custom yt-dlp output template inside the output folder",
    )
    parser.add_argument(
        "--simulate",
        action="store_true",
        help="Show what would happen without downloading",
    )
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Stop the whole batch on the first error (default: keep going)",
    )
    parser.add_argument("--verbose", action="store_true", help="Verbose yt-dlp output")
    parser.add_argument("--quiet", action="store_true", help="Suppress progress output")
    parser.add_argument("--gui", action="store_true", help="Open the simple desktop window")
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Fast mode: 16 parallel fragments, 3 videos at once for batches, "
        "and aria2c with 16 connections when it is installed",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=1,
        help="Download this many separate URLs in parallel (default: 1, fast mode uses 3)",
    )
    parser.add_argument(
        "--external-downloader",
        metavar="NAME",
        help="External downloader for yt-dlp, for example aria2c",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Run the local companion server for the browser extension",
    )
    parser.add_argument(
        "--port", type=int, default=8765, help="Companion server port (default: 8765)"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def options_from_args(args: argparse.Namespace) -> DownloadOptions:
    return DownloadOptions(
        urls=collect_urls(args.urls, args.batch_file),
        output_dir=args.output_dir,
        preset=args.preset,
        format_selector=args.format_selector,
        merge_format=args.merge_format,
        audio_quality=args.audio_quality,
        playlist_items=args.playlist_items,
        no_playlist=args.no_playlist,
        playlist_reverse=args.playlist_reverse,
        max_downloads=args.max_downloads,
        subtitles=args.subtitles,
        auto_subtitles=args.auto_subtitles,
        subtitle_format=args.subtitle_format,
        embed_thumbnail=args.embed_thumbnail,
        write_thumbnail=args.write_thumbnail,
        embed_metadata=args.embed_metadata,
        embed_chapters=args.embed_chapters,
        write_info_json=args.write_info_json,
        archive=not args.no_archive,
        concurrent_fragments=args.concurrent_fragments,
        rate_limit=args.rate_limit,
        retries=args.retries,
        cookies_from_browser=args.cookies_from_browser,
        cookies_file=args.cookies_file,
        proxy=args.proxy,
        simulate=args.simulate,
        verbose=args.verbose,
        quiet=args.quiet,
        fail_fast=args.fail_fast,
        output_template=args.output_template,
        jobs=args.jobs,
        fast=args.fast,
        external_downloader=args.external_downloader,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.gui:
        from .gui import run_gui

        return run_gui()

    if args.serve:
        from .server import serve

        return serve(port=args.port, output_dir=args.output_dir)

    try:
        options = options_from_args(args)
    except FileNotFoundError as exc:
        parser.error(f"Batch file not found: {exc.filename}")
    if not options.urls:
        parser.error("Give at least one URL, a --batch-file, --gui, or --serve.")

    if options.preset == "all-formats" and not options.format_selector:
        print(
            "Warning: all-formats downloads every stream the source offers. "
            "This can be many gigabytes per video.",
            file=sys.stderr,
        )

    try:
        if args.list_formats:
            for table in list_formats(options):
                print(table)
                print()
            return 0
        return download(options)
    except ValueError as exc:
        parser.error(str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
