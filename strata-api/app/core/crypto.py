"""Encryption for secrets we store on behalf of users (e.g. their S3 keys).

AES-256-GCM, with the row's identity bound in as associated data so a ciphertext
copied onto another user's row (or another column) fails to decrypt.
"""

import base64
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_SIZE = 12


class DecryptionError(Exception):
    pass


@dataclass(frozen=True)
class EncryptedValue:
    ciphertext: bytes  # nonce || ciphertext || tag
    key_version: int


class SecretCipher(ABC):
    @abstractmethod
    def encrypt(self, plaintext: str, *, context: str) -> EncryptedValue: ...

    @abstractmethod
    def decrypt(self, value: EncryptedValue, *, context: str) -> str: ...


class AesGcmCipher(SecretCipher):
    def __init__(self, keys: dict[int, bytes]):
        if not keys:
            raise ValueError("At least one encryption key is required")
        for version, key in keys.items():
            if len(key) != 32:
                raise ValueError(f"Encryption key v{version} must be 32 bytes")
        self._keys = keys
        self._current = max(keys)

    @classmethod
    def from_config(cls, raw: str) -> "AesGcmCipher":
        """Parse "1:<base64>,2:<base64>"."""
        keys: dict[int, bytes] = {}
        for part in raw.split(","):
            part = part.strip()
            if not part:
                continue
            version, _, b64 = part.partition(":")
            if not b64:
                raise ValueError("CREDENTIALS_ENCRYPTION_KEYS must look like '1:<base64key>'")
            keys[int(version)] = base64.b64decode(b64)
        return cls(keys)

    def encrypt(self, plaintext: str, *, context: str) -> EncryptedValue:
        nonce = os.urandom(NONCE_SIZE)
        aead = AESGCM(self._keys[self._current])
        ct = aead.encrypt(nonce, plaintext.encode(), context.encode())
        return EncryptedValue(ciphertext=nonce + ct, key_version=self._current)

    def decrypt(self, value: EncryptedValue, *, context: str) -> str:
        key = self._keys.get(value.key_version)
        if key is None:
            raise DecryptionError(f"No key for version {value.key_version}")
        nonce, ct = value.ciphertext[:NONCE_SIZE], value.ciphertext[NONCE_SIZE:]
        try:
            return AESGCM(key).decrypt(nonce, ct, context.encode()).decode()
        except Exception as exc:  # InvalidTag
            raise DecryptionError("Could not decrypt stored credential") from exc


def generate_key() -> str:
    return base64.b64encode(os.urandom(32)).decode()


if __name__ == "__main__":
    print(f"1:{generate_key()}")
