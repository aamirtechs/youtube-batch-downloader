"""Download multiple YouTube videos or playlists in any supported format."""

__version__ = "1.1.0"

from .core import PRESETS, DownloadOptions, build_ydl_opts, collect_urls

__all__ = ["__version__", "PRESETS", "DownloadOptions", "build_ydl_opts", "collect_urls"]
