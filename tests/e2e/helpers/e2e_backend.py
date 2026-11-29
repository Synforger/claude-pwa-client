"""Starts the test backend (`uvicorn`, with the arguments given) for `run-backend.mjs`, with no way to the sites
outside: the pages behind link cards are read from one stand-in only (`outside-site.js` listening on this machine under
`STAND_IN_HOST`), and every other name is unknown. Each page read is noted, with the bytes taken of it, in
`outside-reads.jsonl` of the log folder.

The stand-in is on this machine, which the backend never reads: its name alone is let through here, in the test
backend, and stands for a public address.
"""
from __future__ import annotations

import json
import os
import socket
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import uvicorn  # noqa: E402

from backend.link_preview import address_rules, page_fetcher  # noqa: E402

STAND_IN_HOST = "preview.example.localhost"
STAND_IN_ADDRESS = "93.184.215.14"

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

if __name__ == "__main__":
    uvicorn.main()
