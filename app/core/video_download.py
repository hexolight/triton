"""Downloads a video (or just its audio) from a link via yt-dlp.

Works for YouTube, Instagram, TikTok and the other sites yt-dlp knows. The
separate best video and audio streams are merged with Triton's own FFmpeg
(see ffmpeg_manager), so the quality ladder goes all the way to 4K.

Content behind a login -- channel memberships, private Instagram accounts --
is reachable only with the user's own browser session: yt-dlp reads that
browser's cookies. Nothing here gets around a membership; it only lets the
user download what their own account can already watch.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from app.core import ffmpeg_manager
from app.i18n import t

# label key -> yt-dlp format selector; None means "audio only, as MP3"
QUALITIES: list[tuple[str, Optional[str]]] = [
    ("dl_quality_best", "bv*+ba/b"),
    ("dl_quality_2160", "bv*[height<=2160]+ba/b[height<=2160]"),
    ("dl_quality_1440", "bv*[height<=1440]+ba/b[height<=1440]"),
    ("dl_quality_1080", "bv*[height<=1080]+ba/b[height<=1080]"),
    ("dl_quality_720", "bv*[height<=720]+ba/b[height<=720]"),
    ("dl_quality_480", "bv*[height<=480]+ba/b[height<=480]"),
    ("dl_quality_360", "bv*[height<=360]+ba/b[height<=360]"),
    ("dl_quality_audio", None),
]

BROWSERS = ["chrome", "edge", "firefox", "brave", "opera"]

ProgressCB = Optional[Callable[[float, str], None]]  # (fraction, status text)


@dataclass
class Result:
    title: str
    path: Optional[Path]


class DownloadError(Exception):
    """Carries a message already worded for the user."""


def download(url: str, out_dir: Path, format_selector: Optional[str], browser: Optional[str] = None,
             progress: ProgressCB = None) -> Result:
    import yt_dlp  # heavy import, only paid when a download actually starts

    def status(fraction: float, text: str) -> None:
        if progress:
            progress(fraction, text)

    # merging the separate video/audio streams needs FFmpeg; fetch it on first use
    ffmpeg, _ = ffmpeg_manager.ensure_ffmpeg(lambda text: status(0.0, text))

    def hook(d: dict) -> None:
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            frac = d.get("downloaded_bytes", 0) / total if total else 0.0
            speed = (d.get("_speed_str") or "").strip()
            eta = (d.get("_eta_str") or "").strip()
            status(frac, t("dl_status_downloading", pct=int(frac * 100), speed=speed, eta=eta))
        elif d.get("status") == "finished":
            status(1.0, t("dl_status_merging"))

    out_dir.mkdir(parents=True, exist_ok=True)
    opts: dict = {
        "outtmpl": str(out_dir / "%(title).150B [%(id)s].%(ext)s"),
        "ffmpeg_location": str(ffmpeg.parent),
        "progress_hooks": [hook],
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "windowsfilenames": True,
    }
    if format_selector is None:
        opts["format"] = "ba/b"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"}]
    else:
        opts["format"] = format_selector
        opts["merge_output_format"] = "mp4"
        # prefer codecs every player opens, among streams of the same resolution
        opts["format_sort"] = ["res", "fps", "vcodec:h264", "acodec:m4a"]
    if browser:
        opts["cookiesfrombrowser"] = (browser,)

    status(0.0, t("dl_status_fetching"))
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            path = _final_path(ydl, info, format_selector is None)
    except Exception as exc:  # noqa: BLE001 - yt-dlp raises many types; all end up in front of the user
        raise DownloadError(explain(str(exc))) from exc
    return Result(title=info.get("title") or "video", path=path)


def _final_path(ydl, info: dict, audio_only: bool) -> Optional[Path]:
    for item in info.get("requested_downloads") or []:
        p = item.get("filepath")
        if p and Path(p).exists():
            return Path(p)
    guess = Path(ydl.prepare_filename(info))
    guess = guess.with_suffix(".mp3" if audio_only else ".mp4")
    return guess if guess.exists() else None


def explain(err: str) -> str:
    """Put the likely fix in front of yt-dlp's raw message."""
    low = err.lower()
    if "members" in low or "join this channel" in low:
        hint = t("dl_err_members")
    elif "cookie" in low and any(w in low for w in ("database", "copy", "decrypt", "locked")):
        hint = t("dl_err_cookies")
    elif any(w in low for w in ("login", "sign in", "private", "rate-limit")):
        hint = t("dl_err_login")
    elif "unsupported url" in low:
        hint = t("dl_err_unsupported")
    elif any(w in low for w in ("getaddrinfo", "connection", "timed out", "network")):
        hint = t("dl_err_network")
    else:
        return err.replace("ERROR: ", "", 1)
    return f"{hint}\n\n{err.replace('ERROR: ', '', 1)}"
