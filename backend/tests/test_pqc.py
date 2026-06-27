"""Tests for PQC Agent - Kyber + AES encryption."""
import sys
import os
import json
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crypto.kyber_wrapper import KyberKEM
from crypto.aes_gcm import AESEncryptor
from crypto.key_manager import KeyManager


def test_kyber_keygen():
    """Test Kyber key generation."""
    kem = KyberKEM()
    pk, sk = kem.keygen()

    assert isinstance(pk, bytes)
    assert isinstance(sk, bytes)
    assert len(pk) > 0
    assert len(sk) > 0


def test_kyber_encapsulate_decapsulate():
    """Test Kyber encapsulation and decapsulation round-trip."""
    kem = KyberKEM()
    pk, sk = kem.keygen()

    ciphertext, shared_secret_enc = kem.encapsulate(pk)
    shared_secret_dec = kem.decapsulate(ciphertext, sk)

    assert isinstance(ciphertext, bytes)
    assert isinstance(shared_secret_enc, bytes)
    assert shared_secret_enc == shared_secret_dec


def test_aes_encrypt_decrypt():
    """Test AES-256-GCM encrypt/decrypt round-trip."""
    key = os.urandom(32)
    plaintext = b"Hello, quantum world!"

    ciphertext, nonce, _ = AESEncryptor.encrypt(plaintext, key)
    recovered = AESEncryptor.decrypt(ciphertext, nonce, key)

    assert recovered == plaintext


def test_aes_json_roundtrip():
    """Test JSON encrypt/decrypt."""
    key = os.urandom(32)
    data = {"alert": "HIGH", "confidence": 0.87, "timestamp": "2025-01-01"}

    ciphertext, nonce = AESEncryptor.encrypt_json(data, key)
    recovered = AESEncryptor.decrypt_json(ciphertext, nonce, key)

    assert recovered == data


def test_aes_tamper_detection():
    """Test that AES-GCM detects tampering."""
    key = os.urandom(32)
    plaintext = b"Secret alert data"

    ciphertext, nonce, _ = AESEncryptor.encrypt(plaintext, key)

    # Tamper with ciphertext
    tampered = bytearray(ciphertext)
    tampered[0] ^= 0xFF
    tampered = bytes(tampered)

    with pytest.raises(Exception):
        AESEncryptor.decrypt(tampered, nonce, key)


def test_full_pqc_pipeline():
    """Test full Kyber → AES encryption pipeline."""
    kem = KyberKEM()
    pk, sk = kem.keygen()

    # Encapsulate
    ct, shared_secret = kem.encapsulate(pk)

    # Derive AES key
    aes_key = AESEncryptor.derive_key(shared_secret)
    assert len(aes_key) == 32

    # Encrypt alert
    alert = {"alert": "CRITICAL", "confidence": 0.95}
    aes_ct, nonce = AESEncryptor.encrypt_json(alert, aes_key)

    # Decrypt
    shared_secret_dec = kem.decapsulate(ct, sk)
    aes_key_dec = AESEncryptor.derive_key(shared_secret_dec)
    recovered = AESEncryptor.decrypt_json(aes_ct, nonce, aes_key_dec)

    assert recovered == alert


def test_key_manager():
    """Test key manager operations."""
    km = KeyManager()
    keys = km.generate_system_keys()

    assert "public_key" in keys
    assert "secret_key" in keys

    km.register_recipient("bob", keys["public_key"])
    assert km.get_recipient_key("bob") == keys["public_key"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
