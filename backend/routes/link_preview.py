"""The endpoint that answers what the page behind a link says of itself, for the link cards under a reply.

The screen asks it for the cards that come into view. The work is `backend/link_preview/`. It is a POST so that the URL
travels in the body: the access log writes the path and the query of a request, and a link is not written to a log.
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Request

from backend._common.errors import raise_error
from backend._common.local_door import LOCAL_ONLY_MESSAGE, from_this_machine_or_its_screen
from backend.link_preview.address_rules import MAX_URL_LENGTH
from backend.link_preview.link_preview_reader import LinkPreviewReader

router = APIRouter()
reader = LinkPreviewReader()


@router.post("/link-preview")
async def post_link_preview(request: Request, url: str = Body(..., embed=True, max_length=MAX_URL_LENGTH)) -> dict:
    """The title and the picture of the page at `url`. → `{"title": <string|null>, "image": <URL|null>}`, both null for a
    page that is not read or gives neither.

    body:
        url (str): an `http` or `https` URL of the open internet
    """
    if not from_this_machine_or_its_screen(request):
        raise_error(403, "link_preview_local_only", LOCAL_ONLY_MESSAGE)
    preview = await reader.load(url)
    return {"title": preview.title, "image": preview.image}
