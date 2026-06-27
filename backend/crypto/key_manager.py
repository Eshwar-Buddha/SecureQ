"""
QuantumShield-ML Key Manager
Manages public keys and simulates key distribution.
"""
import time
from typing import Dict, Optional

from crypto.kyber_wrapper import KyberKEM
from core.logger import get_logger

logger = get_logger("KeyManager")


class KeyManager:
    """
    Manages cryptographic keys for the system.
    Simulates PKI key distribution and rotation.
    """

    def __init__(self):
        self.kem = KyberKEM()
        self._trusted_keys: Dict[str, bytes] = {}
        self._key_created_at: Dict[str, float] = {}
        self._rotation_count = 0
        logger.info("KeyManager initialized")

    def generate_system_keys(self) -> Dict[str, bytes]:
        """Generate the system's keypair."""
        pk, sk = self.kem.keygen()
        logger.info("System keypair generated")
        return {"public_key": pk, "secret_key": sk}

    def register_recipient(self, name: str, public_key: bytes):
        """Register a trusted recipient's public key."""
        self._trusted_keys[name] = public_key
        self._key_created_at[name] = time.time()
        logger.info(f"Registered recipient: {name}")

    def get_recipient_key(self, name: str) -> Optional[bytes]:
        """Get a recipient's public key."""
        return self._trusted_keys.get(name)

    def rotate_keys(self) -> Dict[str, bytes]:
        """Rotate the system's keypair."""
        new_keys = self.generate_system_keys()
        self._rotation_count += 1
        logger.info(f"Key rotation #{self._rotation_count}")
        return new_keys

    def get_stats(self) -> dict:
        """Get key management statistics."""
        return {
            "trusted_recipients": len(self._trusted_keys),
            "rotations": self._rotation_count,
            "using_real_kyber": self.kem.is_real_kyber(),
        }
