import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from youtube_batch_downloader.core import (  # noqa: E402
    AUDIO_FORMATS,
    PRESETS,
    DownloadOptions,
    build_ydl_opts,
    collect_urls,
    format_table,
    parse_rate_limit,
    read_batch_file,
)


class PresetTests(unittest.TestCase):
    def test_every_audio_format_has_a_preset(self):
        for audio in AUDIO_FORMATS:
            self.assertIn(audio, PRESETS)
            opts = build_ydl_opts(DownloadOptions(preset=audio))
            extractors = [
                p for p in opts["postprocessors"] if p["key"] == "FFmpegExtractAudio"
            ]
            self.assertEqual(len(extractors), 1)
            self.assertEqual(extractors[0]["preferredcodec"], audio)
            self.assertNotIn("merge_output_format", opts)

    def test_video_presets_cover_containers_and_heights(self):
        for container in ("mp4", "mkv", "webm"):
            for height in (2160, 1440, 1080, 720, 480, 360):
                preset = f"{container}-{height}"
                self.assertIn(preset, PRESETS)
                opts = build_ydl_opts(DownloadOptions(preset=preset))
                self.assertEqual(opts["merge_output_format"], container)
                self.assertIn(f"height<={height}", opts["format"])

    def test_best_and_all_formats(self):
        self.assertEqual(build_ydl_opts(DownloadOptions(preset="best"))["format"], "bv*+ba/b")
        self.assertEqual(
            build_ydl_opts(DownloadOptions(preset="all-formats"))["format"], "all"
        )

    def test_unknown_preset_is_rejected(self):
        with self.assertRaises(ValueError):
            build_ydl_opts(DownloadOptions(preset="does-not-exist"))

    def test_custom_format_overrides_preset(self):
        opts = build_ydl_opts(
            DownloadOptions(preset="mp3", format_selector="137+140")
        )
        self.assertEqual(opts["format"], "137+140")
        self.assertEqual(opts["postprocessors"], [])


class OptionTests(unittest.TestCase):
    def test_playlist_and_archive_options(self):
        opts = build_ydl_opts(
            DownloadOptions(
                output_dir="out",
                playlist_items="1-5,8",
                playlist_reverse=True,
                max_downloads=3,
            )
        )
        self.assertEqual(opts["playlist_items"], "1-5,8")
        self.assertTrue(opts["playlistreverse"])
        self.assertEqual(opts["max_downloads"], 3)
        self.assertTrue(opts["download_archive"].endswith(".download-archive.txt"))
        self.assertTrue(opts["ignoreerrors"])

    def test_no_archive_and_fail_fast(self):
        opts = build_ydl_opts(DownloadOptions(archive=False, fail_fast=True))
        self.assertNotIn("download_archive", opts)
        self.assertFalse(opts["ignoreerrors"])

    def test_subtitles_and_embedding(self):
        opts = build_ydl_opts(
            DownloadOptions(
                subtitles="en,ur",
                auto_subtitles=True,
                embed_thumbnail=True,
                embed_metadata=True,
                embed_chapters=True,
            )
        )
        self.assertEqual(opts["subtitleslangs"], ["en", "ur"])
        self.assertTrue(opts["writeautomaticsub"])
        keys = [p["key"] for p in opts["postprocessors"]]
        self.assertIn("EmbedThumbnail", keys)
        self.assertIn("FFmpegMetadata", keys)

    def test_rate_limit_parsing(self):
        self.assertIsNone(parse_rate_limit(None))
        self.assertEqual(parse_rate_limit("500K"), 500 * 1024)
        self.assertEqual(parse_rate_limit("5M"), 5 * 1024**2)
        self.assertEqual(parse_rate_limit("1024"), 1024)
        with self.assertRaises(ValueError):
            parse_rate_limit("fast please")


class BatchFileTests(unittest.TestCase):
    def test_read_batch_file_skips_comments_and_blanks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "urls.txt"
            path.write_text(
                "# my playlist\nhttps://example.com/a\n\nhttps://example.com/b\n",
                encoding="utf-8",
            )
            self.assertEqual(
                read_batch_file(path),
                ["https://example.com/a", "https://example.com/b"],
            )

    def test_collect_urls_dedupes_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "urls.txt"
            path.write_text("https://example.com/b\nhttps://example.com/c\n")
            self.assertEqual(
                collect_urls(
                    ["https://example.com/a", "https://example.com/b"], [str(path)]
                ),
                [
                    "https://example.com/a",
                    "https://example.com/b",
                    "https://example.com/c",
                ],
            )


class FormatTableTests(unittest.TestCase):
    def test_format_table_lists_every_format(self):
        info = {
            "title": "Sample",
            "id": "abc123",
            "formats": [
                {
                    "format_id": "137",
                    "ext": "mp4",
                    "width": 1920,
                    "height": 1080,
                    "fps": 30,
                    "filesize": 50 * 1024 * 1024,
                    "vcodec": "avc1",
                    "acodec": "none",
                    "format_note": "1080p",
                },
                {
                    "format_id": "140",
                    "ext": "m4a",
                    "acodec": "mp4a",
                    "vcodec": "none",
                },
            ],
        }
        table = format_table(info)
        self.assertIn("137", table)
        self.assertIn("1920x1080", table)
        self.assertIn("audio only", table)


if __name__ == "__main__":
    unittest.main()


class SpeedAndServerTests(unittest.TestCase):
    def test_fast_mode_options(self):
        opts = build_ydl_opts(
            DownloadOptions(preset="mp4-1080", fast=True, external_downloader="aria2c")
        )
        self.assertEqual(opts["concurrent_fragment_downloads"], 16)
        self.assertEqual(opts["http_chunk_size"], 10 * 1024 * 1024)
        self.assertEqual(opts["external_downloader"], "aria2c")
        self.assertIn("-x", opts["external_downloader_args"]["aria2c"])
        # MP4 presets prefer H.264 plus AAC for a fast remux.
        self.assertIn("vcodec^=avc1", opts["format"])
        self.assertIn("height<=1080", opts["format"])

    def test_server_payload_validation(self):
        from youtube_batch_downloader.server import validate_payload

        options = validate_payload(
            {
                "urls": ["https://www.youtube.com/watch?v=abc123"],
                "preset": "mp3",
                "jobs": 5,
            }
        )
        self.assertEqual(options.preset, "mp3")
        self.assertEqual(options.jobs, 5)
        self.assertTrue(options.fast)
        with self.assertRaises(ValueError):
            validate_payload({"urls": ["not a url"]})
        with self.assertRaises(ValueError):
            validate_payload(
                {"urls": ["https://example.com/v"], "preset": "nope"}
            )
        with self.assertRaises(ValueError):
            validate_payload({"urls": []})

    def test_extension_files_are_valid(self):
        import json

        root = Path(__file__).resolve().parents[1] / "extension"
        manifest = json.loads((root / "manifest.json").read_text())
        self.assertEqual(manifest["manifest_version"], 3)
        content = (root / "content.js").read_text()
        for marker in (
            "ytd-playlist-video-renderer",
            "Download all in playlist",
            "Download this video",
            "MutationObserver",
        ):
            self.assertIn(marker, content)
        background = (root / "background.js").read_text()
        self.assertIn("127.0.0.1:8765", background)
