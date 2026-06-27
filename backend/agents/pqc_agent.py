"""
SECUREQ: PQC Agent
Post-Quantum Cryptography agent for encrypting alerts.
"""
import time
import json
from typing import Dict, Optional
from datetime import datetime, timezone

from core.logger import get_logger
from core.message_bus import MessageBus, Message
from core.state_manager import StateManager
from crypto.kyber_wrapper import KyberKEM
from crypto.aes_gcm import AESEncryptor
from crypto.key_manager import KeyManager
from crypto.ecdh_fallback import ECDHFallback
from core.pqc_flow_diagram import build_pqc_flow_diagram

logger = get_logger("PQCAgent")


class PQCAgent:
    """
    Post-Quantum Cryptography Agent.
    Encrypts alert payloads using Kyber KEM + AES-256-GCM.
    """

    def __init__(self, message_bus: MessageBus, state_manager: StateManager):
        self.name = "PQCAgent"
        self.bus = message_bus
        self.state = state_manager
        self.key_manager = KeyManager()
        self.system_keys = None
        self.ecdh = ECDHFallback()
        self.fallback_private = None
        self.fallback_public = None
        self.metrics = {
            "encryptions": 0,
            "decryptions": 0,
            "avg_encrypt_time": 0.0,
            "using_real_kyber": False,
        }

    def initialize(self):
        """Initialize PQC Agent: generate keys."""
        self.state.transition_agent(self.name, "INITIALIZING")
        logger.info("Initializing PQC Agent...")

        try:
            # Generate system keypair
            self.system_keys = self.key_manager.generate_system_keys()

            # Register self as a recipient
            self.key_manager.register_recipient(
                "control_center", self.system_keys["public_key"]
            )
            self.fallback_private, self.fallback_public = self.ecdh.generate_keypair()

            self.metrics["using_real_kyber"] = (
                self.key_manager.kem.is_real_kyber()
            )

            self.state.transition_agent(self.name, "READY")
            logger.info(
                f"PQC Agent ready | "
                f"Kyber: {'real' if self.metrics['using_real_kyber'] else 'simulated'}"
            )
            return True

        except Exception as e:
            logger.error(f"PQC Agent init failed: {e}")
            self.state.record_error(self.name, str(e))
            self.state.transition_agent(self.name, "ERROR")
            return False

    def encrypt_alert(self, detection_result: Dict) -> Dict:
        """
        Encrypt an alert payload using Kyber + AES-256-GCM.
        
        Args:
            detection_result: Dict from QML Agent with alert info
            
        Returns:
            Encrypted package dict
        """
        self.state.transition_agent(self.name, "PROCESSING")
        start_time = time.time()

        try:
            # Build alert payload
            alert_payload = {
                "alert": detection_result.get("alert_level", "UNKNOWN"),
                "confidence": detection_result.get("confidence", 0.0),
                "prediction": detection_result.get("prediction", -1),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": "quantum_sensor_01",
                "alert_bits": detection_result.get("alert_bits", "00"),
            }

            # Step 1: Generate shared secret via Kyber encapsulation
            pk = self.system_keys["public_key"]
            kyber_ciphertext, shared_secret = (
                self.key_manager.kem.encapsulate(pk)
            )

            # Step 2: Derive AES key from shared secret
            aes_key = AESEncryptor.derive_key(shared_secret)

            # Step 3: Encrypt payload with AES-256-GCM
            aes_ciphertext, nonce = AESEncryptor.encrypt_json(
                alert_payload, aes_key
            )

            # Step 4: Package everything
            encrypted_package = {
                "kyber_ciphertext": kyber_ciphertext.hex(),
                "aes_ciphertext": aes_ciphertext.hex(),
                "nonce": nonce.hex(),
                "metadata": {
                    "version": "1.0",
                    "algorithm": "Kyber512+AES-256-GCM",
                    "alert_level": alert_payload["alert"],
                    "timestamp": alert_payload["timestamp"],
                    "encrypt_time": 0.0,
                },
                "original_alert": alert_payload,
            }

            encrypt_time = time.time() - start_time
            encrypted_package["metadata"]["encrypt_time"] = encrypt_time
            encrypted_package["pqc_flow_diagram"] = build_pqc_flow_diagram(
                alert_payload["alert"],
                algorithm_label="Kyber512 + AES-256-GCM",
            )
            encrypted_package["pqc_diagram_kind"] = "cryptographic_flow"
            self.metrics["encryptions"] += 1
            self.metrics["avg_encrypt_time"] = (
                (self.metrics["avg_encrypt_time"] *
                 (self.metrics["encryptions"] - 1) + encrypt_time) /
                self.metrics["encryptions"]
            )

            self.state.transition_agent(self.name, "COMPLETED")
            self.state.transition_agent(self.name, "READY")

            # Send result via message bus
            self.bus.publish(Message(
                sender=self.name,
                recipient="Orchestrator",
                message_type="ENCRYPTION_COMPLETE",
                payload=encrypted_package,
                priority=1
            ))

            logger.info(
                f"Encrypted alert | Level: {alert_payload['alert']} | "
                f"Kyber CT: {len(kyber_ciphertext)} bytes | "
                f"AES CT: {len(aes_ciphertext)} bytes | "
                f"Time: {encrypt_time * 1000:.1f}ms"
            )
            return encrypted_package

        except Exception as e:
            logger.error(f"Encryption failed: {e}")
            self.state.record_error(self.name, str(e))
            self.state.transition_agent(self.name, "ERROR")
            return self._fallback_encrypt(detection_result)

    def decrypt_and_verify(self, encrypted_package: Dict) -> Dict:
        """
        Decrypt and verify an encrypted alert package.
        
        Returns:
            Decrypted alert payload or error
        """
        start_time = time.time()

        try:
            if encrypted_package.get("mode") == "ECDH+AES-256-GCM":
                eph_public = bytes.fromhex(encrypted_package["ecdh_ephemeral_public"])
                aes_ct = bytes.fromhex(encrypted_package["aes_ciphertext"])
                nonce = bytes.fromhex(encrypted_package["nonce"])
                shared_secret = self.ecdh.derive_shared_secret_from_public(
                    self.fallback_private, eph_public
                )
                aes_key = AESEncryptor.derive_key(shared_secret)
                payload = AESEncryptor.decrypt_json(aes_ct, nonce, aes_key)
                return {"success": True, "payload": payload, "integrity": "VALID"}

            kyber_ct = bytes.fromhex(encrypted_package["kyber_ciphertext"])
            aes_ct = bytes.fromhex(encrypted_package["aes_ciphertext"])
            nonce = bytes.fromhex(encrypted_package["nonce"])

            # Decapsulate to get shared secret
            shared_secret = self.key_manager.kem.decapsulate(
                kyber_ct, self.system_keys["secret_key"]
            )

            # Derive AES key
            aes_key = AESEncryptor.derive_key(shared_secret)

            # Decrypt
            payload = AESEncryptor.decrypt_json(aes_ct, nonce, aes_key)

            decrypt_time = time.time() - start_time
            self.metrics["decryptions"] += 1

            logger.info(
                f"Decrypted & verified | "
                f"Alert: {payload.get('alert')} | "
                f"Time: {decrypt_time * 1000:.1f}ms"
            )
            return {"success": True, "payload": payload, "integrity": "VALID"}

        except Exception as e:
            logger.error(f"Decryption/verification failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "integrity": "INVALID - POSSIBLE TAMPERING"
            }

    def _fallback_encrypt(self, detection_result: Dict) -> Dict:
        """Fallback: ECDH + AES-256-GCM when Kyber path is unavailable."""
        logger.warning("Using FALLBACK mode - ECDH+AES")
        alert_payload = {
            "alert": detection_result.get("alert_level", "UNKNOWN"),
            "confidence": detection_result.get("confidence", 0.0),
            "prediction": detection_result.get("prediction", -1),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "quantum_sensor_01",
            "alert_bits": detection_result.get("alert_bits", "00"),
        }
        start_time = time.time()
        eph_private, eph_public = self.ecdh.generate_keypair()
        shared_secret = self.ecdh.derive_shared_secret(eph_private, self.fallback_public)
        aes_key = AESEncryptor.derive_key(shared_secret)
        aes_ciphertext, nonce = AESEncryptor.encrypt_json(alert_payload, aes_key)
        encrypt_time = time.time() - start_time
        pkg = {
            "fallback": True,
            "mode": "ECDH+AES-256-GCM",
            "ecdh_ephemeral_public": eph_public.hex(),
            "aes_ciphertext": aes_ciphertext.hex(),
            "nonce": nonce.hex(),
            "metadata": {
                "algorithm": "ECDH+AES-256-GCM",
                "alert_level": alert_payload["alert"],
                "timestamp": alert_payload["timestamp"],
                "encrypt_time": encrypt_time,
            },
            "original_alert": alert_payload,
        }
        pkg["pqc_flow_diagram"] = build_pqc_flow_diagram(
            alert_payload["alert"],
            algorithm_label="ECDH (fallback) + AES-256-GCM",
        )
        pkg["pqc_diagram_kind"] = "cryptographic_flow"
        return pkg

    def handle_message(self, message: Message):
        """Handle orchestrator commands via message bus."""
        if message.message_type == "ENCRYPT_ALERT":
            payload = message.payload or {}
            self.encrypt_alert(payload.get("detection_result", {}))
        elif message.message_type == "PING":
            self.bus.publish(Message(
                sender=self.name,
                recipient="Orchestrator",
                message_type="HEARTBEAT",
                payload={"agent": self.name, "status": "alive"},
                priority=1
            ))

    def get_metrics(self) -> dict:
        return {**self.metrics, "key_stats": self.key_manager.get_stats()}
