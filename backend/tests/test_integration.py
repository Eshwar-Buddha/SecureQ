"""Integration test: full pipeline from detection to dashboard."""
import sys
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.orchestrator import Orchestrator


def test_orchestrator_initialization():
    """Test that all agents initialize successfully."""
    orch = Orchestrator()
    success = orch.initialize_all()

    assert success is True
    assert orch.state.get_pipeline_state() == "READY"

    # All agents should be READY
    for name in ["QMLAgent", "PQCAgent", "QSDCAgent", "MonitorAgent"]:
        assert orch.state.get_agent_state(name) == "READY"


def test_single_pipeline_cycle():
    """Test one full pipeline cycle."""
    orch = Orchestrator()
    assert orch.initialize_all()

    result = orch.run_single_cycle()

    # Detection should have run
    assert "detection" in result
    assert "prediction" in result["detection"]
    assert "confidence" in result["detection"]
    assert "alert_level" in result["detection"]

    # If alert is not SAFE, encryption and transmission should have run
    alert = result["detection"]["alert_level"]
    if alert != "SAFE":
        assert "encryption" in result
        assert "transmission" in result
        assert "verification" in result


def test_multiple_cycles():
    """Test multiple pipeline cycles."""
    orch = Orchestrator()
    assert orch.initialize_all()

    results = []
    for _ in range(3):
        result = orch.run_single_cycle()
        results.append(result)

    assert len(results) == 3

    # Monitor should have recorded events
    dashboard = orch.monitor.get_dashboard_data()
    assert dashboard["total_cycles"] >= 3


def test_pipeline_status():
    """Test system status reporting."""
    orch = Orchestrator()
    orch.initialize_all()
    orch.run_single_cycle()

    status = orch.get_status()

    assert "session_id" in status
    assert "pipeline_state" in status
    assert "agents" in status
    assert len(status["agents"]) == 4


def test_monitor_report():
    """Test session report generation."""
    orch = Orchestrator()
    orch.initialize_all()

    for _ in range(3):
        orch.run_single_cycle()

    report = orch.monitor.generate_report()
    assert "SECUREQ Session Report" in report
    assert "Total Cycles" in report


def test_end_to_end_message_flow():
    """Test that messages flow through the bus correctly."""
    orch = Orchestrator()
    orch.initialize_all()
    orch.run_single_cycle()

    # Check message log
    messages = orch.bus.get_message_log()
    assert len(messages) > 0

    # Check for detection message
    msg_types = [m["message_type"] for m in messages]
    assert "DETECTION_COMPLETE" in msg_types


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
