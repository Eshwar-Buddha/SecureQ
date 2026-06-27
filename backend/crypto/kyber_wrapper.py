"""
QuantumShield-ML Kyber Wrapper
Post-quantum key encapsulation using CRYSTALS-Kyber (ML-KEM).
Falls back to simulated Kyber if kyber-py is not available.
"""
import os
import hashlib
from typing import Tuple

from core.logger import get_logger

logger = get_logger("KyberWrapper")

# Try to import kyber-py
_KYBER_AVAILABLE = False
try:
    from kyber_py.kyber import Kyber512
    _KYBER_AVAILABLE = True
    logger.info("Using kyber-py library for post-quantum crypto")
except ImportError:
    logger.warning(
        "kyber-py not available, using simulated Kyber implementation"
    )


class KyberKEM:
    """
    CRYSTALS-Kyber Key Encapsulation Mechanism wrapper.
    Provides keygen, encapsulate, and decapsulate operations.
    """

    def __init__(self):
        self.public_key = None
        self.secret_key = None
        self._using_real_kyber = _KYBER_AVAILABLE
        logger.info(
            f"KyberKEM initialized | "
            f"Real Kyber: {self._using_real_kyber}"
        )

    def keygen(self) -> Tuple[bytes, bytes]:
        """
        Generate a Kyber keypair.
        Returns: (public_key, secret_key)
        """
        if self._using_real_kyber:
            self.public_key, self.secret_key = Kyber512.keygen()
        else:
            # Simulated keygen with cryptographic random bytes
            self.public_key = os.urandom(800)   # ~Kyber512 pk size
            self.secret_key = os.urandom(1632)  # ~Kyber512 sk size

        logger.info(
            f"Keypair generated | "
            f"PK: {len(self.public_key)} bytes | "
            f"SK: {len(self.secret_key)} bytes"
        )
        return self.public_key, self.secret_key

    def encapsulate(self, public_key: bytes = None) -> Tuple[bytes, bytes]:
        """
        Encapsulate: generate ciphertext + shared secret from public key.
        Returns: (ciphertext, shared_secret)
        """
        pk = public_key or self.public_key
        if pk is None:
            raise ValueError("No public key available. Call keygen() first.")

        if self._using_real_kyber:
            shared_secret, ciphertext = Kyber512.encaps(pk)
        else:
            # Simulated encapsulation
            ciphertext = os.urandom(768)  # ~Kyber512 ct size
            # Derive deterministic shared secret from pk + ct
            shared_secret = hashlib.sha256(pk + ciphertext).digest()

        logger.info(
            f"Encapsulated | "
            f"CT: {len(ciphertext)} bytes | "
            f"SS: {len(shared_secret)} bytes"
        )
        return ciphertext, shared_secret

    def decapsulate(self, ciphertext: bytes,
                    secret_key: bytes = None) -> bytes:
        """
        Decapsulate: recover shared secret from ciphertext + secret key.
        Returns: shared_secret
        """
        sk = secret_key or self.secret_key
        if sk is None:
            raise ValueError("No secret key available. Call keygen() first.")

        if self._using_real_kyber:
            shared_secret = Kyber512.decaps(sk, ciphertext)
        else:
            # In simulation, we can't truly decapsulate
            # So we derive the same shared secret client-side
            # This is a simulation limitation
            shared_secret = hashlib.sha256(
                self.public_key + ciphertext
            ).digest()

        logger.info(f"Decapsulated | SS: {len(shared_secret)} bytes")
        return shared_secret

    def is_real_kyber(self) -> bool:
        """Check if using real Kyber implementation."""
        return self._using_real_kyber
