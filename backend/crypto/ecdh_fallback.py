"""
QuantumShield-ML ECDH fallback cryptography.
Used when Kyber path is unavailable.
"""
from typing import Tuple

from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


class ECDHFallback:
    """Simple X25519 ECDH helper."""

    @staticmethod
    def generate_keypair() -> Tuple[x25519.X25519PrivateKey, bytes]:
        private_key = x25519.X25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            encoding=Encoding.Raw, format=PublicFormat.Raw
        )
        return private_key, public_key

    @staticmethod
    def derive_shared_secret(
        private_key: x25519.X25519PrivateKey, peer_public_bytes: bytes
    ) -> bytes:
        peer_public = x25519.X25519PublicKey.from_public_bytes(peer_public_bytes)
        return private_key.exchange(peer_public)

    @staticmethod
    def derive_shared_secret_from_public(
        private_key: x25519.X25519PrivateKey, peer_public_bytes: bytes
    ) -> bytes:
        return ECDHFallback.derive_shared_secret(private_key, peer_public_bytes)
