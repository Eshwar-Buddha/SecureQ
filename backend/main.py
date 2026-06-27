"""
SECUREQ: Main Entry Point
Launches the complete multi-agent quantum security pipeline.

Usage:
    python main.py                    # Run 10 cycles
    python main.py --cycles 20        # Run 20 cycles
    python main.py --cycles 0         # Run indefinitely
    python main.py --train            # Train VQC first, then run
    python main.py --demo             # Run 3 attack demo scenarios
"""
import sys
import os
import argparse
import time

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agents.orchestrator import Orchestrator
from core.logger import get_logger

logger = get_logger("Main")


def run_pipeline(cycles: int = 10, interval: float = 1.0):
    """Run the full SECUREQ pipeline."""
    print("\n" + "=" * 58)
    print(" SECUREQ v1.0")
    print(" Multi-Agent Quantum Security System")
    print(" Agents: QML | PQC | QSDC | Monitor | Orchestrator")
    print("=" * 58 + "\n")

    # Create and initialize orchestrator
    orchestrator = Orchestrator()

    logger.info("Starting SECUREQ...")

    if not orchestrator.initialize_all():
        logger.error("System initialization failed!")
        return

    # Run pipeline
    orchestrator.run_pipeline(n_cycles=cycles, interval=interval)


def run_with_training(cycles: int = 10, epochs: int = 15):
    """Train VQC model first, then run pipeline."""
    print("\n" + "=" * 58)
    print(" SECUREQ v1.0 - Training Mode")
    print("=" * 58 + "\n")

    orchestrator = Orchestrator()

    if not orchestrator.initialize_all():
        logger.error("System initialization failed!")
        return

    # Train QML model
    logger.info(f"Training VQC model ({epochs} epochs)...")
    train_result = orchestrator.qml.train(epochs=epochs)

    print(f"\n  Training Complete!")
    print(f"  Best Accuracy: {train_result['best_accuracy']:.2%}")
    print(f"  Training Time: {train_result['training_time']:.1f}s\n")

    # Now run pipeline with trained model
    orchestrator.run_pipeline(n_cycles=cycles, interval=1.0)


def run_demo():
    """
    Run demo with 3 attack scenarios showing all 4 alert levels.
    """
    print("\n" + "=" * 58)
    print(" SECUREQ - DEMO MODE")
    print(" Demonstrating: Detection -> Encryption -> Transmission")
    print("=" * 58 + "\n")

    orchestrator = Orchestrator()

    if not orchestrator.initialize_all():
        logger.error("System initialization failed!")
        return

    # Run several cycles to demonstrate different alert levels
    logger.info("Running demo with multiple traffic samples...")
    print("\n" + "=" * 60)

    results = []
    for i in range(10):
        result = orchestrator.run_single_cycle()
        results.append(result)
        time.sleep(0.5)

    # Summary
    print("\n" + "=" * 60)
    print("  DEMO SUMMARY")
    print("=" * 60)

    for i, r in enumerate(results):
        detection = r.get("detection", {})
        verification = r.get("verification", {})
        alert = detection.get("alert_level", "N/A")
        conf = detection.get("confidence", 0)
        verified = verification.get("status", "N/A")
        print(
            f"  Cycle {i+1}: Alert={alert:<10} "
            f"Confidence={conf:.3f}  "
            f"Verified={verified}"
        )

    # Print report
    report = orchestrator.monitor.generate_report()
    print(report)

    orchestrator.monitor.export_metrics_csv()
    logger.info("Demo complete!")


def main():
    parser = argparse.ArgumentParser(
        description="SECUREQ: Multi-Agent Quantum Security System"
    )
    parser.add_argument(
        "--cycles", type=int, default=10,
        help="Number of pipeline cycles (0=infinite)"
    )
    parser.add_argument(
        "--interval", type=float, default=1.0,
        help="Seconds between cycles"
    )
    parser.add_argument(
        "--train", action="store_true",
        help="Train VQC model before running pipeline"
    )
    parser.add_argument(
        "--epochs", type=int, default=15,
        help="Training epochs (with --train)"
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="Run demo mode with attack scenarios"
    )

    args = parser.parse_args()

    if args.demo:
        run_demo()
    elif args.train:
        run_with_training(cycles=args.cycles, epochs=args.epochs)
    else:
        run_pipeline(cycles=args.cycles, interval=args.interval)


if __name__ == "__main__":
    main()
