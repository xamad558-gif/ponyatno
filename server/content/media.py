"""``/media/{asset_id}``: pictures from the server's own folder.

Until object storage (MinIO, Д-43) is set up, ``MediaUrls.url`` gives
``/media/img_<id>`` and this route answers it from ``server/content/media/``,
where the lesson files' pictures live under their ``storage_key``. With
``S3_ENDPOINT`` set the client gets presigned URLs instead and never comes here.

No token: an ``<img>`` cannot send one, and a published lesson picture is not
secret. Only published pictures are served, and only from inside the folder.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..core.db import get_session
from ..core.errors import ApiError
from .models.media import MediaAsset

MEDIA_ROOT = Path(__file__).resolve().parent / "media"
# ASCII digits only: str.isdigit() also accepts "²" or "٣", which int() or the
# database then refuses. media_asset.id is a BIGINT, so nothing above 2**63 - 1.
ASSET_ID = re.compile(r"img_([0-9]{1,19})")
MAX_ID = 2**63 - 1
media = APIRouter(tags=["media"])


def _not_found() -> ApiError:
    return ApiError(404, "not_found", "No such picture.")


def media_path(storage_key: str) -> Path | None:
    """The file for a key, or None when the key points outside the folder."""
    path = (MEDIA_ROOT / storage_key).resolve()
    return path if path.is_relative_to(MEDIA_ROOT) and path.is_file() else None


@media.get("/media/{asset_id}")
def picture(asset_id: str, session: Session = Depends(get_session)) -> FileResponse:
    match = ASSET_ID.fullmatch(asset_id)
    if match is None or not 0 < int(match.group(1)) <= MAX_ID:
        raise _not_found()
    asset = session.get(MediaAsset, int(match.group(1)))
    if asset is None or asset.status != "published":
        raise _not_found()
    path = media_path(asset.storage_key)
    if path is None:
        raise _not_found()
    return FileResponse(path, media_type=asset.mime, headers={"Cache-Control": "public, max-age=86400"})
