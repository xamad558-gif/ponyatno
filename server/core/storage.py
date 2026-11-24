"""Turning a stored key into something a client may see.

The storage key never leaves the server as an identifier: clients get a stable
``asset_id`` and a URL that may expire. Audio has no row of its own, so its
``asset_id`` is a hash of the key rather than the key itself.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache

from fastapi import Depends

from .settings import Settings, get_settings

URL_LIFETIME_SECONDS = 3600


def audio_asset_id(key: str) -> str:
    return "aud_" + hashlib.sha256(key.encode()).hexdigest()[:16]


def image_asset_id(image_id: int) -> str:
    return f"img_{image_id}"


class MediaUrls:
    """Presigned URLs from an S3-compatible store.

    Signing is local computation: no request reaches the store here.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def _client(self):
        return _s3_client(
            self.settings.s3_endpoint,
            self.settings.s3_access_key,
            self.settings.s3_secret_key,
        )

    def url(self, key: str, asset_id: str) -> str:
        if not self.settings.s3_endpoint:
            return f"/media/{asset_id}"
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.settings.s3_bucket, "Key": key},
            ExpiresIn=URL_LIFETIME_SECONDS,
        )


@lru_cache
def _s3_client(endpoint: str, access_key: str | None, secret_key: str | None):
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="us-east-1",
    )


def get_media_urls(settings: Settings = Depends(get_settings)) -> MediaUrls:
    return MediaUrls(settings)
