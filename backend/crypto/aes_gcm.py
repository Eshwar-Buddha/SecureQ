"""
QuantumShield-ML AES-256-GCM Encryption
Symmetric encryption using AES-256-GCM with Kyber-derived keys.
"""
import os
import json
import hashlib
from typing import Tuple, Dict, Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from core.logger import get_logger

logger = get_logger("AESGCM")


class AESEncryptor:
    """
    AES-256-GCM encryption/decryption.
    Key is derived from Kyber shared secret via SHA-256.
    """

    @staticmethod
    def derive_key(shared_secret: bytes) -> bytes:
        """Derive 256-bit AES key from Kyber shared secret."""
        return hashlib.sha256(shared_secret).digest()

    @staticmethod
    def encrypt(plaintext: bytes, key: bytes) -> Tuple[bytes, bytes, bytes]:
        """
        Encrypt with AES-256-GCM.
        
        Args:
            plaintext: Data to encrypt
            key: 32-byte AES key
            
        Returns:
            (ciphertext, nonce, tag) - tag is included in ciphertext
        """
        nonce = os.urandom(12)  # 96-bit nonce
        aesgcm = AESGCM(key)
        ciphertext = aesgcm.encrypt(nonce, plaintext, None)
        # AESGCM.encrypt appends the 16-byte auth tag to ciphertext

        logger.info(
            f"Encrypted | "
            f"Plaintext: {len(plaintext)} bytes → "
            f"Ciphertext: {len(ciphertext)} bytes"
        )
        return ciphertext, nonce, b""  # tag is embedded in ciphertext

    @staticmethod
    def decrypt(ciphertext: bytes, nonce: bytes, key: bytes) -> bytes:
        """
        Decrypt with AES-256-GCM.
        Raises InvalidTag if authentication fails (tampering detected).
        """
        aesgcm = AESGCM(key)
        try:
            plaintext = aesgcm.decrypt(nonce, ciphertext, None)
            logger.info(f"Decrypted | {len(plaintext)} bytes recovered")
            return plaintext
        except Exception as e:
            logger.error(f"Decryption failed (integrity violation): {e}")
            raise

    @staticmethod
    def encrypt_json(data: Dict[str, Any],
                     key: bytes) -> Tuple[bytes, bytes]:
        """Encrypt a JSON-serializable dict."""
        plaintext = json.dumps(data).encode('utf-8')
        ciphertext, nonce, _ = AESEncryptor.encrypt(plaintext, key)
        return ciphertext, nonce

    @staticmethod
    def decrypt_json(ciphertext: bytes, nonce: bytes,
                     key: bytes) -> Dict[str, Any]:
        """Decrypt and parse JSON."""
        plaintext = AESEncryptor.decrypt(ciphertext, nonce, key)
        return json.loads(plaintext.decode('utf-8'))
