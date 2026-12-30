#!/usr/bin/env python3
"""Generate a small SVG card from a public ListenBrainz user profile."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

USER_AGENT = "Aeri-ListenBrainz-Profile-Card/1.0"


def api_endpoint(api_root: str, username: str, resource: str) -> str:
    root = api_root.strip().rstrip("/")
    parsed = urlsplit(root)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("api-root must be an HTTP or HTTPS URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("api-root must not contain credentials, a query, or a fragment")
    if "/" in username or "\\" in username or any(ord(char) < 32 for char in username):
        raise ValueError("username must be a single ListenBrainz user name")
    return f"{root}/user/{quote(username, safe='')}/{resource}"


def fetch_json(url: str) -> dict:
    request = Request(url, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise RuntimeError(f"ListenBrainz returned HTTP {error.code} for the requested profile") from None
    except (URLError, TimeoutError, OSError) as error:
        raise RuntimeError(f"Could not reach ListenBrainz: {error}") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("ListenBrainz returned an invalid JSON response") from None
    if not isinstance(data, dict):
        raise RuntimeError("ListenBrainz returned an unexpected response")
    return data


def first_track(response: dict) -> dict | None:
    payload = response.get("payload")
    if not isinstance(payload, dict):
        return None
    listens = payload.get("listens")
    if not isinstance(listens, list) or not listens:
        return None
    listen = listens[0]
    if not isinstance(listen, dict):
        return None
    metadata = listen.get("track_metadata")
    if not isinstance(metadata, dict):
        return None
    title = metadata.get("track_name")
    artist = metadata.get("artist_name")
    if not isinstance(title, str) or not title.strip() or not isinstance(artist, str) or not artist.strip():
        return None
    album = metadata.get("release_name")
    timestamp = listen.get("listened_at")
    return {
        "title": title.strip(),
        "artist": artist.strip(),
        "album": album.strip() if isinstance(album, str) and album.strip() else None,
        "listened_at": timestamp if isinstance(timestamp, int) and not isinstance(timestamp, bool) else None,
    }


def get_track(api_root: str, username: str) -> tuple[dict | None, bool]:
    playing_url = api_endpoint(api_root, username, "playing-now")
    playing = first_track(fetch_json(playing_url))
    if playing:
        return playing, True
    recent_url = api_endpoint(api_root, username, "listens?count=1")
    return first_track(fetch_json(recent_url)), False


def shorten(value: str, limit: int) -> str:
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "…"


def _xml(value: str) -> str:
    return escape(value, quote=True)


def _recent_label(timestamp: int | None) -> str:
    if timestamp is None:
        return "LATEST LISTEN"
    try:
        listened = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return "LATEST LISTEN"
    return f"LAST LISTEN · {listened:%b %d, %Y %H:%M UTC}"


def render_svg(track: dict | None, is_playing: bool) -> str:
    if track is None:
        label = "AERI · LISTENBRAINZ"
        title = "No public listens yet"
        artist = "Connect Aeri to ListenBrainz and play some music."
        album = "This card updates from your public listening profile."
    else:
        label = "NOW PLAYING" if is_playing else _recent_label(track.get("listened_at"))
        title = shorten(track["title"], 44)
        artist = shorten(track["artist"], 54)
        album = shorten(track.get("album") or "", 56)

    title = _xml(title)
    artist = _xml(artist)
    album = _xml(album)
    label = _xml(label)
    album_line = f'<text x="116" y="112" fill="#8b949e" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="12">{album}</text>' if album else ""
    status_color = "#58d68d" if is_playing else "#ff6b63"
    status_dot = '<circle cx="119" cy="42" r="4" fill="' + status_color + '"/>'
    label_x = 132

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="640" height="156" viewBox="0 0 640 156" role="img" aria-labelledby="title desc">
  <title id="title">Aeri listening card</title>
  <desc id="desc">{label}: {title} by {artist}</desc>
  <defs>
    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#ff6b63"/>
      <stop offset="1" stop-color="#c93852"/>
    </linearGradient>
  </defs>
  <rect x="1" y="1" width="638" height="154" rx="16" fill="#0d1117" stroke="#30363d" stroke-width="2"/>
  <rect x="1" y="1" width="7" height="154" rx="3.5" fill="url(#accent)"/>
  <circle cx="62" cy="78" r="35" fill="#171b22" stroke="#424a53" stroke-width="2"/>
  <circle cx="62" cy="78" r="25" fill="none" stroke="#343b45" stroke-width="2"/>
  <circle cx="62" cy="78" r="14" fill="none" stroke="#343b45" stroke-width="2"/>
  <circle cx="62" cy="78" r="5" fill="#ff6b63"/>
  {status_dot}
  <text x="{label_x}" y="46" fill="{status_color}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="11" font-weight="700" letter-spacing="1.2">{label}</text>
  <text x="116" y="78" fill="#f0f6fc" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="20" font-weight="700">{title}</text>
  <text x="116" y="98" fill="#c9d1d9" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="14">{artist}</text>
  {album_line}
  <text x="612" y="138" text-anchor="end" fill="#6e7681" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="10" letter-spacing="1">AERI</text>
</svg>
'''


def write_card(output: Path, svg: str) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", required=True, help="Public ListenBrainz username")
    parser.add_argument("--output", default="aeri-listening.svg", help="Destination SVG path")
    parser.add_argument("--api-root", default="https://api.listenbrainz.org/1", help="ListenBrainz API root")
    args = parser.parse_args(argv)

    username = args.username.strip()
    if not username or len(username) > 128:
        parser.error("username must contain between 1 and 128 characters")
    try:
        track, is_playing = get_track(args.api_root, username)
        write_card(Path(args.output), render_svg(track, is_playing))
    except (ValueError, RuntimeError) as error:
        print(f"aeri profile card: {error}", file=sys.stderr)
        return 1
    print(f"Generated {args.output} from {username}'s public ListenBrainz profile.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
