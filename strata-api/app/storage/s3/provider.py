"""Amazon S3 storage.

Also works with S3-compatible services (R2, B2, Wasabi, ...) via `endpoint_url`,
which the UI doesn't expose yet.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections import OrderedDict
from collections.abc import AsyncIterator
from dataclasses import dataclass
from urllib.parse import quote

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError, EndpointConnectionError

from app.storage.base import (
    IMMUTABLE,
    ObjectInfo,
    ObjectNotFound,
    PresignedRequest,
    StorageError,
    StorageProvider,
)


@dataclass(frozen=True)
class S3Config:
    bucket: str
    access_key_id: str
    secret_access_key: str
    region: str = "us-east-1"
    endpoint_url: str | None = None
    force_path_style: bool = False


def _friendly_error(exc: Exception, bucket: str) -> StorageError:
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        if code in ("NoSuchBucket", "404", "NotFound"):
            return StorageError(f"Bucket '{bucket}' was not found")
        if code in ("InvalidAccessKeyId", "SignatureDoesNotMatch", "InvalidToken"):
            return StorageError("The access key or secret is wrong")
        if code in ("AccessDenied", "403", "Forbidden"):
            return StorageError("These credentials don't have permission for this bucket")
        if code in ("PermanentRedirect", "AuthorizationHeaderMalformed", "301"):
            return StorageError("Wrong region for this bucket")
        return StorageError(f"Storage error: {code or 'unknown'}")
    if isinstance(exc, EndpointConnectionError):
        return StorageError("Could not connect to the storage endpoint")
    return StorageError("Storage request failed")


# Signed download URLs, reused while they still have at least half their lifetime
# left. Handing out the *same* URL lets browsers cache images between visits
# (a freshly signed URL is a new URL, so it would be downloaded again).
_URL_CACHE: OrderedDict[tuple, tuple[str, float]] = OrderedDict()
_URL_CACHE_MAX = 50_000


def _cached_url(cache_key: tuple, ttl: int, sign) -> str:
    now = time.time()
    hit = _URL_CACHE.get(cache_key)
    if hit and hit[1] - now > ttl / 2:
        _URL_CACHE.move_to_end(cache_key)
        return hit[0]
    url = sign()
    _URL_CACHE[cache_key] = (url, now + ttl)
    _URL_CACHE.move_to_end(cache_key)
    while len(_URL_CACHE) > _URL_CACHE_MAX:
        _URL_CACHE.popitem(last=False)
    return url


class S3StorageProvider(StorageProvider):
    def __init__(self, config: S3Config):
        self._config = config
        self._bucket = config.bucket
        self._scope = (config.endpoint_url, config.region, config.bucket, config.access_key_id)
        self._client = boto3.client(
            "s3",
            aws_access_key_id=config.access_key_id,
            aws_secret_access_key=config.secret_access_key,
            region_name=config.region or "us-east-1",
            endpoint_url=config.endpoint_url or None,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path" if config.force_path_style else "virtual"},
                retries={"max_attempts": 3, "mode": "standard"},
                connect_timeout=5,
                read_timeout=30,
                # Newer botocore adds CRC32 checksums to presigned PUTs by default, which
                # several S3-compatible services reject. Only send them when required.
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    async def _run(self, fn, /, *args, **kwargs):
        try:
            return await asyncio.to_thread(fn, *args, **kwargs)
        except (ClientError, BotoCoreError) as exc:
            raise _friendly_error(exc, self._bucket) from exc

    # --- presigning ---------------------------------------------------------------

    def presign_upload(self, key: str, *, content_type: str, expires_in: int) -> PresignedRequest:
        url = self._client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ContentType": content_type,
                "CacheControl": IMMUTABLE,
            },
            ExpiresIn=expires_in,
        )
        # The browser must send exactly these headers, since they're part of the signature.
        return PresignedRequest(
            url=url,
            method="PUT",
            headers={"Content-Type": content_type, "Cache-Control": IMMUTABLE},
        )

    def presign_download(
        self, key: str, *, expires_in: int, download_filename: str | None = None
    ) -> str:
        params: dict[str, str] = {"Bucket": self._bucket, "Key": key}
        if download_filename:
            params["ResponseContentDisposition"] = (
                f"attachment; filename*=UTF-8''{quote(download_filename)}"
            )
        return _cached_url(
            (self._scope, key, expires_in, download_filename),
            expires_in,
            lambda: self._client.generate_presigned_url(
                "get_object", Params=params, ExpiresIn=expires_in
            ),
        )

    # --- object operations --------------------------------------------------------

    async def head(self, key: str) -> ObjectInfo | None:
        try:
            resp = await asyncio.to_thread(self._client.head_object, Bucket=self._bucket, Key=key)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return None
            raise _friendly_error(exc, self._bucket) from exc
        except BotoCoreError as exc:
            raise _friendly_error(exc, self._bucket) from exc
        return ObjectInfo(
            key=key,
            size=resp.get("ContentLength", 0),
            content_type=resp.get("ContentType"),
            last_modified=resp.get("LastModified"),
        )

    async def get_bytes(self, key: str, *, max_bytes: int | None = None) -> bytes:
        def _get() -> bytes:
            kwargs = {"Bucket": self._bucket, "Key": key}
            try:
                resp = self._client.get_object(**kwargs)
            except ClientError as exc:
                if exc.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                    raise ObjectNotFound(f"Object {key} not found") from exc
                raise
            if max_bytes is not None and resp.get("ContentLength", 0) > max_bytes:
                resp["Body"].close()
                raise StorageError("Object is too large to process")
            return resp["Body"].read()

        return await self._run(_get)

    async def put_bytes(
        self, key: str, data: bytes, *, content_type: str, cache_control: str | None = None
    ) -> None:
        extra = {"CacheControl": cache_control} if cache_control else {}
        await self._run(
            self._client.put_object,
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            **extra,
        )

    async def delete(self, keys: list[str]) -> None:
        keys = [k for k in keys if k]
        for i in range(0, len(keys), 1000):
            chunk = keys[i : i + 1000]
            await self._run(
                self._client.delete_objects,
                Bucket=self._bucket,
                Delete={"Objects": [{"Key": k} for k in chunk], "Quiet": True},
            )

    async def list_objects(self, prefix: str = "") -> AsyncIterator[ObjectInfo]:
        token: str | None = None
        while True:
            kwargs = {"Bucket": self._bucket, "Prefix": prefix, "MaxKeys": 1000}
            if token:
                kwargs["ContinuationToken"] = token
            resp = await self._run(self._client.list_objects_v2, **kwargs)
            for obj in resp.get("Contents", []):
                yield ObjectInfo(
                    key=obj["Key"], size=obj.get("Size", 0), last_modified=obj.get("LastModified")
                )
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")

    async def verify(self) -> None:
        await self._run(self._client.head_bucket, Bucket=self._bucket)
        probe = f".strata/connection-check-{uuid.uuid4().hex}"
        await self.put_bytes(probe, b"ok", content_type="text/plain")
        await self._run(self._client.delete_object, Bucket=self._bucket, Key=probe)

    async def ensure_browser_access(self, origins: list[str]) -> bool:
        rules = {
            "CORSRules": [
                {
                    "AllowedOrigins": origins,
                    "AllowedMethods": ["GET", "PUT", "HEAD"],
                    "AllowedHeaders": ["*"],
                    "ExposeHeaders": ["ETag"],
                    "MaxAgeSeconds": 3600,
                }
            ]
        }
        try:
            await asyncio.to_thread(
                self._client.put_bucket_cors, Bucket=self._bucket, CORSConfiguration=rules
            )
            return True
        except (ClientError, BotoCoreError):
            return False
