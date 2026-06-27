"""
ASCII flow for PQC path (Kyber KEM + AES-GCM). Not a quantum circuit.
"""


def _trim(s: str, max_len: int) -> str:
    s = s.strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1] + "…"


def build_pqc_flow_diagram(
    alert_level: str,
    algorithm_label: str = "Kyber512 + AES-256-GCM",
) -> str:
    """
    Human-readable cryptographic pipeline diagram for judges / dashboard.
    Fixed-width lines for monospace alignment in the UI.
    """
    algo = _trim(algorithm_label, 52)
    alert = _trim(str(alert_level), 12)
    # Inner width between side borders (│ … │) = 71 chars
    W = 71

    def row(inner: str) -> str:
        inner = inner.rstrip()
        if len(inner) > W:
            inner = inner[: W - 1] + "…"
        return "│ " + inner.ljust(W) + " │"

    top = "┌" + "─" * (W + 2) + "┐"
    sep = "├" + "─" * (W + 2) + "┤"
    bot = "└" + "─" * (W + 2) + "┘"

    lines = [
        top,
        row(f"  PQC  ·  Post-quantum envelope  (classical PQC + symmetric)"),
        row(f"  Algorithm  {algo}"),
        sep,
        row(""),
        row(f"  ①  INPUT"),
        row(f"      ┌─────────────────────────────────────────────────────────┐"),
        row(f"      │  Payload  ·  alert={alert:<12}  ·  bits + metadata      │"),
        row(f"      └──────────────────────────┬──────────────────────────────┘"),
        row(f"                                 │"),
        row(f"                                 ▼"),
        row(f"      ┌────────────────┐   encaps(pk)    ┌─────────────────────┐"),
        row(f"      │   Kyber KEM    │ ──────────────► │   shared_secret     │"),
        row(f"      └────────┬───────┘                 └──────────┬──────────┘"),
        row(f"               │                                    │"),
        row(f"               │                                    ▼"),
        row(f"               │                         HKDF / derive  →  AES key"),
        row(f"               │                                    │"),
        row(f"               └────────────────────────────────────┼"),
        row(f"                                                      ▼"),
        row(f"                                    ┌─────────────────────────┐"),
        row(f"                                    │  AES-256-GCM encrypt    │"),
        row(f"                                    │  + nonce + auth tag     │"),
        row(f"                                    └────────────┬────────────┘"),
        row(f"                                                 │"),
        row(f"                                                 ▼"),
        row(f"                              [ kyber_ct ║ aes_ct ║ nonce ]"),
        row(f"                                                 │"),
        row(f"                                                 ▼"),
        row(f"                                         control plane"),
        row(""),
        bot,
    ]
    return "\n".join(lines)
