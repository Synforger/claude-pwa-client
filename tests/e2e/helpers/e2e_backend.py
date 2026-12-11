"""Starts the test backend (`uvicorn`, with the arguments given) for `run-backend.mjs`, with no way to the sites
outside: the pages behind link cards are read from one stand-in only (`outside-site.js` listening on this machine under
`STAND_IN_HOST`), and every other name is unknown. Each page read is noted, with the bytes taken of it, in
`outside-reads.jsonl` of the log folder. Google's calendar is answered here too, with sample events.

The stand-in is on this machine, which the backend never reads: its name alone is let through here, in the test
backend, and stands for a public address.
"""
from __future__ import annotations

import json
import os
import socket
import sys
import urllib.request
from datetime import date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import uvicorn  # noqa: E402

from backend.google_calendar import google_transport  # noqa: E402
from backend.link_preview import address_rules, page_fetcher  # noqa: E402

STAND_IN_HOST = "preview.example.localhost"
STAND_IN_ADDRESS = "93.184.215.14"

#: The sample calendars: color → events as (days from today, from, to, title); without times, (first day, days, title).
SAMPLE_CALENDARS = {
    "#9fe1e7": [
        (0, "10:00", "11:00", "設計レビュー (見本)"),
        (0, "13:00", "14:30", "打ち合わせ (見本)"),
        (1, "09:00", "09:30", "朝会 (見本)"),
        (1, "15:00", "17:00", "資料を作る時間 (見本)"),
        (2, "11:00", "12:00", "面談 (見本)"),
        (4, "14:00", "15:00", "定例 (見本)"),
    ],
    "#7986cb": [
        (0, 1, "経費の締切 (見本)"),
        (1, 2, "出張 (見本)"),
        (0, "17:30", "18:30", "歯医者 (見本)"),
        (2, "15:30", "16:30", "引き継ぎ (見本)"),
        (8, "10:00", "12:00", "勉強会 (見本)"),
    ],
}


def sample_event(name: str, sample: tuple) -> dict:
    """One sample as an item of Google's answer."""
    day = date.today() + timedelta(days=sample[0])
    if len(sample) == 3:
        start, end = {"date": day.isoformat()}, {"date": (day + timedelta(days=sample[1])).isoformat()}
    else:
        start, end = ({"dateTime": datetime.combine(day, time.fromisoformat(at)).astimezone().isoformat()}
                      for at in sample[1:3])
    return {"id": name, "summary": sample[-1], "start": start, "end": end}


def answer_for_google(request: urllib.request.Request, timeout_sec: float) -> bytes:
    path = urlsplit(request.full_url).path
    if request.full_url == google_transport.TOKEN_URL:
        body = {"access_token": "e2e", "expires_in": 3600}
    elif path.endswith("/calendarList"):
        body = {"items": [{"id": color, "backgroundColor": color} for color in SAMPLE_CALENDARS]}
    else:
        color = unquote(path.split("/")[-2])
        body = {"items": [sample_event(f"{color}-{at}", sample) for at, sample in enumerate(SAMPLE_CALENDARS[color])]}
    return json.dumps(body).encode()


_is_refused_name = address_rules.is_refused_name
_fetch = page_fetcher.PageFetcher.fetch


def resolve_host(host: str, port: int) -> list[str]:
    if host != STAND_IN_HOST:
        raise socket.gaierror(f"the test backend knows no site outside: {host}")
    return [STAND_IN_ADDRESS]


def connect_address(address: str, port: int, timeout_sec: float) -> socket.socket:
    if address != STAND_IN_ADDRESS:
        raise ConnectionRefusedError(f"the test backend reaches no site outside: {address}")
    return socket.create_connection(("127.0.0.1", port), timeout=timeout_sec)


def fetch(self, url: str):
    facts = _fetch(self, url)
    with (Path(os.environ["CPC_LOGS_DIR"]) / "outside-reads.jsonl").open("a", encoding="utf-8") as notes:
        notes.write(json.dumps({"path": urlsplit(url).path, "bytes": facts.bytes_read}) + "\n")
    return facts


address_rules.is_refused_name = lambda host: host != STAND_IN_HOST and _is_refused_name(host)
page_fetcher.resolve_host = resolve_host
page_fetcher.connect_address = connect_address
page_fetcher.PageFetcher.fetch = fetch
google_transport.send = answer_for_google

if __name__ == "__main__":
    uvicorn.main()
