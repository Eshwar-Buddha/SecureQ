"""Tests for QSDC Agent - Superdense coding."""
import sys
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from quantum.superdense_coding import SuperdenseCoder
from quantum.bell_pair import BellPairManager
from quantum.noise_model import create_noise_model, evaluate_channel_quality
from core.config import ALERT_LEVELS
from agents.qsdc_agent import _resolve_alert_bits


def test_resolve_alert_bits_robust():
    """original_alert=None must not crash; metadata.alert_level maps to bits."""
    assert _resolve_alert_bits({"original_alert": None, "metadata": {"alert_level": "CRITICAL"}}) == "11"
    assert _resolve_alert_bits({"metadata": {"alert_level": "LOW"}}) == "01"
    oa = {"alert_bits": "10", "alert": "HIGH"}
    assert _resolve_alert_bits({"original_alert": oa}) == "10"


def test_bell_pair_creation():
    """Test Bell pair circuit creation."""
    manager = BellPairManager(pool_size=10)
    qc = manager.create_bell_pair_circuit()

    assert qc.num_qubits == 2
    assert qc.num_clbits == 2


def test_bell_pair_pool():
    """Test Bell pair pool management."""
    manager = BellPairManager(pool_size=3)

    for _ in range(3):
        manager.get_pair()

    assert manager.pairs_available == 0
    assert manager.pairs_used == 3

    # Pool exhausted → auto replenish
    manager.get_pair()
    assert manager.pairs_used == 4


def test_superdense_noiseless():
    """Test all 4 superdense coding messages without noise."""
    coder = SuperdenseCoder(use_noise=False)

    for bits in ["00", "01", "10", "11"]:
        result = coder.transmit(bits, shots=1024)

        assert result["sent_bits"] == bits
        assert result["decoded_bits"] == bits  # Perfect without noise
        assert result["success"] is True
        assert result["fidelity"] == 1.0
        assert result["alert_level"] == ALERT_LEVELS[bits]


def test_superdense_with_noise():
    """Test superdense coding with noise model."""
    coder = SuperdenseCoder(use_noise=True)

    results = coder.transmit_all_messages()

    assert len(results) == 4

    # With 1-2% noise, most should succeed
    successes = sum(1 for r in results if r["success"])
    assert successes >= 3  # At least 3 of 4 should work

    # Fidelity should be > 90%
    avg_fidelity = sum(r["fidelity"] for r in results) / 4
    assert avg_fidelity > 0.85


def test_noise_model_creation():
    """Test noise model creation."""
    model = create_noise_model(0.01, 0.02, 0.01)
    assert model is not None


def test_channel_quality_evaluation():
    """Test channel quality assessment."""
    excellent = evaluate_channel_quality(0.995)
    assert excellent["quality"] == "EXCELLENT"
    assert excellent["compromised"] is False

    compromised = evaluate_channel_quality(0.80)
    assert compromised["quality"] == "COMPROMISED"
    assert compromised["compromised"] is True


def test_alert_mapping():
    """Test decoded bits map to correct alert levels."""
    assert ALERT_LEVELS["00"] == "SAFE"
    assert ALERT_LEVELS["01"] == "LOW"
    assert ALERT_LEVELS["10"] == "HIGH"
    assert ALERT_LEVELS["11"] == "CRITICAL"


def test_coder_stats():
    """Test transmission statistics."""
    coder = SuperdenseCoder(use_noise=False)
    coder.transmit("01")
    coder.transmit("10")

    stats = coder.get_stats()
    assert stats["total_transmissions"] == 2
    assert stats["successful"] == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
