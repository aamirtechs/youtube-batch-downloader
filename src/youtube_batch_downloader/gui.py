"""A small Tkinter window for people who prefer clicking to typing.

Tkinter ships with Python on Windows and macOS, so the GUI adds no cost
and no extra dependency. It runs the same core download() as the CLI.
"""

from __future__ import annotations

import threading

from .core import PRESETS, DownloadOptions, download


def run_gui() -> int:  # pragma: no cover - interactive window
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except ImportError:
        print(
            "Tkinter is not available in this Python install. "
            "Use the command line interface instead."
        )
        return 1

    root = tk.Tk()
    root.title("YouTube Batch Downloader")
    root.geometry("720x560")

    tk.Label(root, text="Video or playlist URLs (one per line):").pack(
        anchor="w", padx=12, pady=(12, 4)
    )
    url_box = tk.Text(root, height=8)
    url_box.pack(fill="x", padx=12)

    controls = tk.Frame(root)
    controls.pack(fill="x", padx=12, pady=10)

    tk.Label(controls, text="Format:").grid(row=0, column=0, sticky="w")
    preset_var = tk.StringVar(value="mp4-1080")
    ttk.Combobox(
        controls,
        textvariable=preset_var,
        values=sorted(PRESETS),
        state="readonly",
        width=22,
    ).grid(row=0, column=1, padx=6)

    tk.Label(controls, text="Save to:").grid(row=0, column=2, sticky="w")
    output_var = tk.StringVar(value="downloads")
    tk.Entry(controls, textvariable=output_var, width=28).grid(row=0, column=3, padx=6)
    tk.Button(
        controls,
        text="Browse",
        command=lambda: output_var.set(
            filedialog.askdirectory() or output_var.get()
        ),
    ).grid(row=0, column=4)

    subs_var = tk.BooleanVar(value=False)
    tk.Checkbutton(
        controls, text="English subtitles", variable=subs_var
    ).grid(row=1, column=1, sticky="w", pady=6)
    thumb_var = tk.BooleanVar(value=False)
    tk.Checkbutton(
        controls, text="Embed thumbnail", variable=thumb_var
    ).grid(row=1, column=3, sticky="w", pady=6)

    log = tk.Text(root, height=14, state="disabled")
    log.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def write_log(message: str) -> None:
        def append() -> None:
            log.configure(state="normal")
            log.insert("end", message + "\n")
            log.see("end")
            log.configure(state="disabled")

        root.after(0, append)

    def progress_hook(status: dict) -> None:
        if status.get("status") == "downloading":
            percent = status.get("_percent_str", "").strip()
            filename = status.get("filename", "")
            if percent:
                write_log(f"{percent}  {filename}")
        elif status.get("status") == "finished":
            write_log(f"Finished: {status.get('filename', '')}")

    def start_download() -> None:
        urls = [line.strip() for line in url_box.get("1.0", "end").splitlines()]
        urls = [u for u in urls if u and not u.startswith("#")]
        if not urls:
            messagebox.showwarning("No URLs", "Paste at least one URL first.")
            return
        options = DownloadOptions(
            urls=urls,
            output_dir=output_var.get() or "downloads",
            preset=preset_var.get(),
            subtitles="en" if subs_var.get() else None,
            embed_thumbnail=thumb_var.get(),
        )
        download_button.configure(state="disabled")
        write_log(f"Starting {len(urls)} URL(s) as {options.preset} ...")

        def worker() -> None:
            try:
                code = download(options, progress_hook=progress_hook)
                write_log(f"Done. yt-dlp exit code: {code}")
            except Exception as exc:  # show the error instead of crashing
                write_log(f"Error: {exc}")
            finally:
                root.after(0, lambda: download_button.configure(state="normal"))

        threading.Thread(target=worker, daemon=True).start()

    download_button = tk.Button(
        root, text="Download", command=start_download, height=2
    )
    download_button.pack(fill="x", padx=12, pady=(0, 12))

    tk.Label(
        root,
        text="Only download content you own, have permission for, or that is public domain.",
        fg="grey",
    ).pack(pady=(0, 10))

    root.mainloop()
    return 0
