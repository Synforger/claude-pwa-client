"""The hand `open-url`: ask the operator, in the window, to open a link in their browser. The window opens it only when
the operator presses the button of its confirmation, which shows the whole link."""
from __future__ import annotations

import re
from typing import Annotated
from urllib.parse import urlsplit

from pydantic import AfterValidator

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import HandArgs

#: The longest link the hand takes.
URL_CHARS = 2048
_BLANK_OR_CONTROL = re.compile(r"[\s\x00-\x1f\x7f]")


def _web_address(url: str) -> str:
    if len(url) > URL_CHARS:
        raise ValueError(f"must be at most {URL_CHARS} characters")
    if _BLANK_OR_CONTROL.search(url):
        raise ValueError("must hold no space and no control character")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError("must be an http or https address with a host")
    return url


class OpenUrlArgs(HandArgs):
    url: Annotated[str, AfterValidator(_web_address)]


HAND = Hand(kind="open-url", flow="action", args=OpenUrlArgs)
