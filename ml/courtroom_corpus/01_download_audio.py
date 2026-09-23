"""Download audio-only from specific, hand-picked hearing URLs.

Usage:
    python 01_download_audio.py https://www.youtube.com/watch?v=... [more urls...]

Deliberately takes explicit URLs, not a channel or playlist ID, so this never
turns into an unattended bulk scrape. Pick the hearings yourself.
"""
import argparse
import pathlib
import sys

import yt_dlp

HERE = pathlib.Path(__file__).parent
RAW_DIR = HERE / "raw"


def download(urls: list[str]) -> None:
    RAW_DIR.mkdir(exist_ok=True)
    options = {
        "format": "bestaudio/best",
        "outtmpl": str(RAW_DIR / "%(id)s.%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "m4a",
        }],
        "writeinfojson": True,
        "quiet": False,
        # This network drops/times out mid-download often enough that the
        # defaults aren't enough -- continuedl (resume partial files) is
        # already yt-dlp's default, but retries/timeout need raising.
        "retries": 30,
        "fragment_retries": 30,
        "socket_timeout": 60,
    }
    with yt_dlp.YoutubeDL(options) as downloader:
        for url in urls:
            print(f"Downloading {url}")
            try:
                downloader.download([url])
            except yt_dlp.utils.DownloadError as exception:
                print(f"Failed to download {url}: {exception}. Continuing with remaining URLs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urls", nargs="+", help="One or more specific hearing video URLs")
    args = parser.parse_args()
    if not args.urls:
        sys.exit("Provide at least one video URL.")
    download(args.urls)
