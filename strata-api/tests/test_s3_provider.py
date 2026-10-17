"""S3 provider against moto's in-process S3 mock."""

import io

import boto3
import pytest
from moto import mock_aws
from PIL import Image

from app.storage.base import StorageError
from app.storage.s3.provider import S3Config, S3StorageProvider

BUCKET = "strata-test"


@pytest.fixture
def provider():
    with mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket=BUCKET)
        yield S3StorageProvider(
            S3Config(bucket=BUCKET, access_key_id="test", secret_access_key="test")
        )


async def test_verify_and_roundtrip(provider):
    await provider.verify()
    await provider.put_bytes("media/a.txt", b"hello", content_type="text/plain")
    assert (await provider.head("media/a.txt")).size == 5
    assert await provider.get_bytes("media/a.txt") == b"hello"
    keys = [o.key async for o in provider.list_objects("media/")]
    assert keys == ["media/a.txt"]
    await provider.delete(["media/a.txt"])
    assert await provider.head("media/a.txt") is None


async def test_presign(provider):
    up = provider.presign_upload("media/x.jpg", content_type="image/jpeg", expires_in=60)
    assert up.method == "PUT" and up.headers["Content-Type"] == "image/jpeg"
    url = provider.presign_download("media/x.jpg", expires_in=60, download_filename="x.jpg")
    assert "response-content-disposition" in url


async def test_missing_bucket_is_friendly():
    with mock_aws():
        p = S3StorageProvider(S3Config(bucket="nope", access_key_id="t", secret_access_key="t"))
        with pytest.raises(StorageError) as err:
            await p.verify()
        assert "not found" in err.value.message


async def test_image_processor(provider):
    from app.db.models import MediaItem, MediaKind
    from app.media.processors import ImageProcessor

    buf = io.BytesIO()
    Image.new("RGB", (3000, 2000), "teal").save(buf, format="JPEG")
    await provider.put_bytes("media/p.jpg", buf.getvalue(), content_type="image/jpeg")
    item = MediaItem(object_key="media/p.jpg", content_type="image/jpeg", kind=MediaKind.IMAGE)
    result = await ImageProcessor(400, 1600).process(item, provider)
    assert (result.width, result.height) == (3000, 2000)
    with Image.open(io.BytesIO(result.thumbnail)) as t:
        assert max(t.size) == 400
    with Image.open(io.BytesIO(result.preview)) as p:
        assert max(p.size) == 1600


async def test_download_urls_are_reused_so_browsers_can_cache(provider):
    a = provider.presign_download("media/a.jpg", expires_in=3600)
    assert provider.presign_download("media/a.jpg", expires_in=3600) == a
    assert provider.presign_download("media/b.jpg", expires_in=3600) != a
    assert provider.presign_download("media/a.jpg", expires_in=3600, download_filename="a.jpg") != a


async def test_derivatives_and_uploads_are_marked_cacheable(provider):
    from app.storage.base import IMMUTABLE

    await provider.put_bytes("t.webp", b"x", content_type="image/webp", cache_control=IMMUTABLE)
    head = provider._client.head_object(Bucket=BUCKET, Key="t.webp")
    assert head["CacheControl"] == IMMUTABLE
    up = provider.presign_upload("media/u.jpg", content_type="image/jpeg", expires_in=60)
    assert up.headers["Cache-Control"] == IMMUTABLE
