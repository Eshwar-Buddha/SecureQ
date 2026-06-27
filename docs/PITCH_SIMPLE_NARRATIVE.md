# SECUREQ — Simple pitch (spoken style)

Use this for slides or a 3–5 minute talk. Words are plain on purpose.

---

## 1) Problem with the classical-only way

**What people do today**

- Security teams use **normal machine learning** on network data: random forests, SVMs, etc. They work well on **tables of numbers** and are easy to deploy.
- For **encryption**, they use **classical crypto** (RSA, ECDH, AES). That is fine today, but **quantum computers in the future** could break many of today’s public-key systems. The world is moving to **post-quantum** standards.
- **Sending secrets over a channel** is usually modeled as classical bits on a wire. It does not naturally show **quantum ideas** like entanglement or quantum channels—so students and judges do not see one **joined story**: *detect → protect → send*.

**Why that is a gap for a hackathon / demo**

- A **pure classical** demo is strong on accuracy but **weak on story** if the theme is “quantum and security.”
- Tools are often **split**: ML here, crypto there, quantum toy there—not **one running system**.

**One line for the slide**

> Classical stacks are practical, but they do not **glue together** quantum-era detection, post-quantum protection, and a quantum-style send path in **one product** you can run live.

---

## 2) How we solve it using quantum (honest framing)

We do **not** claim quantum is always faster or always more accurate on every dataset.

We use quantum where it **fits the story and the stack**:

- **Detection:** We use a **pure quantum model only**—a **variational quantum classifier (VQC)** in **PennyLane**. Features are embedded into qubits; trainable layers and entanglement produce a **threat probability**. There is **no classical fusion** (no random forest / QSVM blend) in our implementation: the score comes from the **VQC alone**.
- **Security:** When there is a real alert, we wrap the payload with **post-quantum cryptography (PQC)**—Kyber-style KEM plus AES. That part is **classical post-quantum + symmetric crypto** (industry standard), not a qubit circuit.
- **Sending:** We simulate **quantum secure direct communication** using **superdense coding** (Bell pair, encode 2 bits, simulate noise)—so the “send” step is **visibly quantum** in the UI (circuit + QASM).

**Optional honest line (builds trust)**

> VQC accuracy on a small simulator is a **research-style** trade-off; our pitch is **correctness of the quantum stack**, not beating every classical leaderboard.

---

## 3) The basic idea of the project

**One sentence**

> **SECUREQ** watches traffic, scores risk with a **pure VQC (quantum-only detector)**, and if the risk is not SAFE it **encrypts with post-quantum crypto** and **sends the alert symbol over a simulated quantum channel**, then **checks** what arrived.

**Three steps (say slowly)**

1. **Monitor / detect** — Is this traffic normal or attack-like?
2. **Escalate** — If not SAFE, **lock the alert** with PQC.
3. **Transmit + verify** — Send the 2-bit severity over a **superdense-style** quantum simulation and compare sent vs received bits.

**Why it is useful**

- One **dashboard**: metrics, circuits, crypto flow, path comparison (monitor-only vs full escalation).
- Good for **judges**: they see **end-to-end behavior**, not three separate repos.

---

## 4) Topics and libraries / quantum ideas — by pillar

### A) Detection (threat scoring)

| Topic | Quantum idea | Main libraries |
|--------|----------------|----------------|
| **Quantum ML (only)** | **VQC**: encode features into qubits, train rotations, entangle, read Pauli expectations → probability of “attack.” **No classical model fused** into the score in our build. | **PennyLane**, **NumPy** |
| **Data** | Network intrusion–style **binary labels** (e.g. NSL-KDD–style split). | **pandas** (in the pipeline) |

### B) Security (protect the alert)

| Topic | Quantum idea | Main libraries |
|--------|----------------|----------------|
| **Post-quantum crypto** | **Kyber-like** encapsulation → shared secret → **AES-GCM** encrypt payload. Not a qubit circuit; it is the **real-world** answer to “quantum computers breaking old PK.” | Custom **Kyber wrapper**, **AES** helpers |
| **Visualization** | ASCII **flow diagram** of Kyber + AES so non-experts see the pipeline. | App draws the diagram from the backend |

### C) Sending (quantum channel simulation)

| Topic | Quantum idea | Main libraries |
|--------|----------------|----------------|
| **Superdense coding** | Share a **Bell pair**, Alice encodes **2 classical bits** with one-qubit gates, Bob decodes with **CNOT + H + measure**. | **Qiskit** circuits, **Aer** simulator |
| **Noise** | Optional **noise model** → **fidelity** and “channel quality” for the story. | Aer + custom noise helpers |

---

## 5) How we used those libraries — what they actually do

**PennyLane**

- Builds the **VQC** as a **quantum function**: inputs → rotations → **CNOT ring** → expectation values.
- We **train** weights with a classical optimizer (e.g. Adam) on batches—this is standard **variational quantum algorithms** (the optimizer is classical; the **model** is quantum).
- **What to say:** “PennyLane runs our **only** threat classifier on a **simulated quantum device** and gives a probability we map to SAFE / LOW / HIGH / CRITICAL.”

**Qiskit + Aer**

- **Builds** the superdense circuit, **transpiles** it, **runs** many shots on a simulator (with optional noise).
- Outputs **counts**, **decoded bits**, **fidelity**—fed to the dashboard.
- **What to say:** “This is a **real quantum circuit** on a **simulator**—same object you could later run on hardware within limits.”

**FastAPI + React**

- **FastAPI** serves **one dashboard API**: status, last pipeline result, circuits blueprint, run cycle.
- **React** shows **Overview, Circuits, Analytics**—judges see **live** behavior.

**Impact line**

> “Everything I described is **wired**: one **Run cycle** button drives **QML → PQC → QSDC → verify → UI**.”

---

## 6) Conclusion

- **Problem:** Classical ML and classical crypto are fine in production, but they do not **by themselves** tell a **unified quantum-era security** story in one demo.
- **Our answer:** **SECUREQ** combines **pure-VQC detection**, **post-quantum encryption**, and a **quantum simulated send** with **verification**—all in **one runnable system** with **visible circuits and flows**.
- **Takeaway:** We are not replacing the world’s firewalls; we are building a **credible teaching and judging artifact** that matches **where security is going** (PQC + quantum literacy) while staying **honest** about simulator limits and VQC accuracy.

---

## Extra lines that increase impact (use 1–2, not all)

1. **Live demo:** “I can run a cycle now—SAFE skips crypto; **non-SAFE** shows **PQC diagram + QSDC circuit** on the Circuits tab.”
2. **Reproducibility:** “Same **random seed** and **train script** so results are not hand-waved.”
3. **Purity:** “**Detection is quantum-only (VQC)**—no classical model blended into the score in our implementation.”
4. **Future:** “Swap **simulator → hardware** when access allows—the **pipeline** stays the same.”
5. **Judges’ rubric:** “**Idea clarity**, **quantum usage**, **working proof**—we hit all three in **one repo**.”

---

## Optional 60-second script (read aloud)

“Classical ML is great at spotting attacks on tabular data, and classical crypto still runs the world—but the industry is **moving to post-quantum algorithms**, and security education needs **one story** that ties **learning, protection, and quantum channels** together.

**SECUREQ** does that: we use **PennyLane** for a **pure variational quantum classifier**—that is our **only** detection model—and when the score is not SAFE we **wrap the alert** with **Kyber-style PQC plus AES**, then we **simulate sending** the alert bits with **Qiskit superdense coding** on **Aer**, with fidelity and verification on the dashboard.

We use **FastAPI and React** so judges see **live cycles**, **circuits**, and **exports**.

**Conclusion:** we built a **single, runnable quantum-era security pipeline** with **quantum-only threat scoring**—not three disconnected demos.”

---

*Tailor names (team, hackathon, dates) before presenting.*
