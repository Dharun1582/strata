from app.core.crypto import AesGcmCipher
from app.db.models import StorageBackend
from app.storage.registry import StorageRegistry
from app.storage.s3.adapter import S3BackendAdapter


def test_every_adapter_can_be_listed():
    registry = StorageRegistry()
    registry.register(S3BackendAdapter(AesGcmCipher({1: b"k" * 32})))
    [s3] = registry.adapters
    assert s3.backend == StorageBackend.S3
    assert s3.name and s3.description
