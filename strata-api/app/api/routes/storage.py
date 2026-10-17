from fastapi import APIRouter, HTTPException, status

from app.api.deps import OnboardedUser, RegistryDep, StorageServiceDep
from app.api.schemas import ConnectResult, S3ConnectIn, StorageBackendOut, StorageOut
from app.storage.base import StorageError
from app.storage.s3.adapter import S3ConnectionInput

router = APIRouter(prefix="/storage", tags=["storage"])


async def _out(user, service, registry) -> StorageOut:
    summary = await service.summary(user)
    return StorageOut(
        connected=summary is not None,
        backend=summary.backend if summary else None,
        details=summary.details if summary else {},
        available_backends=registry.backends,
    )


@router.get("", response_model=StorageOut)
async def get_storage(user: OnboardedUser, service: StorageServiceDep, registry: RegistryDep):
    return await _out(user, service, registry)


@router.get("/backends", response_model=list[StorageBackendOut])
async def list_backends(user: OnboardedUser, registry: RegistryDep):
    """The kinds of storage a user can connect, in display order."""
    return [
        StorageBackendOut(id=a.backend, name=a.name, description=a.description)
        for a in registry.adapters
    ]


@router.put("/s3", response_model=ConnectResult)
async def connect_s3(
    body: S3ConnectIn, user: OnboardedUser, service: StorageServiceDep, registry: RegistryDep
):
    try:
        cors_ok = await service.connect_s3(user, S3ConnectionInput(**body.model_dump()))
    except StorageError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, exc.message) from None
    out = await _out(user, service, registry)
    return ConnectResult(**out.model_dump(), cors_configured=cors_ok)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect(user: OnboardedUser, service: StorageServiceDep):
    await service.disconnect(user)
