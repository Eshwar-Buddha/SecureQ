"""
SECUREQ Global Configuration
"""
import os

# ─── Paths ───────────────────────────────────────────────────────────────────
# backend/core/config.py → repo root (contains dataset/, models/, logs/)
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATASET_DIR = os.path.join(BASE_DIR, "dataset")
MODELS_DIR = os.path.join(BASE_DIR, "models")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

KDD_TRAIN_FILE = os.path.join(DATASET_DIR, "KDDTrain+_20Percent.txt")
KDD_TEST_FILE = os.path.join(DATASET_DIR, "KDDTest+.txt")
VQC_WEIGHTS_FILE = os.path.join(MODELS_DIR, "vqc_weights.pkl")
HYBRID_RF_FILE = os.path.join(MODELS_DIR, "hybrid_rf.pkl")
HYBRID_QSVM_FILE = os.path.join(MODELS_DIR, "hybrid_qsvm.pkl")

# Ensure directories exist
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

# ─── QML Configuration ──────────────────────────────────────────────────────
N_QUBITS = 4
N_LAYERS = 2
LEARNING_RATE = 0.1
N_EPOCHS = 30
BATCH_SIZE = 32
TRAINING_SAMPLES = 2000      # Larger subset improves VQC generalization
TEST_SAMPLES = 500
HYBRID_VQC_WEIGHT = 0.25     # Final confidence = w*VQC + (1-w)*Classical
# Hybrid classical partner: "rf" (RandomForest) or "qsvm" (quantum kernel SVM on reduced features).
HYBRID_BACKEND = os.environ.get("QUANTUMSHIELD_HYBRID", "rf").strip().lower()
QSVM_MAX_TRAIN = int(os.environ.get("QUANTUMSHIELD_QSVM_MAX", "200"))
EVAL_RANDOM_SEED = int(os.environ.get("QUANTUMSHIELD_SEED", "42"))
DATA_SPLIT_MODE = "random_split"  # random_split or cross_dataset
# Pure VQC inference (no RF/QSVM fusion). Set QUANTUMSHIELD_VQC_ONLY=1 for demos / ablations; restart server after change.
_VQC_ONLY_RAW = os.environ.get("QUANTUMSHIELD_VQC_ONLY", "").strip().lower()
VQC_ONLY = _VQC_ONLY_RAW in ("1", "true", "yes", "on")
MIN_REQUIRED_ACCURACY = 0.95
# Hybrid RandomForest (NSL-KDD binary, 106-d classical features) — strong enough for 95%+ hybrid with fusion
RF_N_ESTIMATORS = 400
RF_MAX_DEPTH = 22
RF_MIN_SAMPLES_LEAF = 2
ACCURACY_GUARD_WITH_LABELS = True

# ─── Alert Levels ────────────────────────────────────────────────────────────
ALERT_LEVELS = {
    "00": "SAFE",
    "01": "LOW",
    "10": "HIGH",
    "11": "CRITICAL",
}

ALERT_THRESHOLDS = {
    "SAFE": (0.0, 0.3),
    "LOW": (0.3, 0.6),
    "HIGH": (0.6, 0.9),
    "CRITICAL": (0.9, 1.0),
}

ALERT_COLORS = {
    "SAFE": "#2ecc71",
    "LOW": "#f39c12",
    "HIGH": "#e74c3c",
    "CRITICAL": "#8e44ad",
}

# ─── QSDC Configuration ─────────────────────────────────────────────────────
BELL_PAIR_POOL_SIZE = 50
NOISE_SINGLE_QUBIT = 0.01    # 1% depolarizing
NOISE_TWO_QUBIT = 0.02       # 2% depolarizing
NOISE_MEASUREMENT = 0.01     # 1% readout error
ERROR_RATE_THRESHOLD = 0.10  # 10% → channel compromised
# Lower default shots = faster cycles (override with QUANTUMSHIELD_QSDC_SHOTS)
try:
    # Lower default = snappier live demos (override QUANTUMSHIELD_QSDC_SHOTS for research runs)
    QSDC_SHOTS = int(os.environ.get("QUANTUMSHIELD_QSDC_SHOTS", "16"))
except ValueError:
    QSDC_SHOTS = 16

# ─── Orchestrator Configuration ─────────────────────────────────────────────
HEARTBEAT_INTERVAL = 5.0     # seconds
HEARTBEAT_TIMEOUT = 5.0      # seconds → agent dead
MAX_RETRY_ATTEMPTS = 3
RETRY_BASE_DELAY = 1.0       # seconds (exponential backoff)
MONITORING_INTERVAL = 5.0    # seconds between traffic samples

# ─── Pipeline States ────────────────────────────────────────────────────────
PIPELINE_STATES = [
    "INIT", "READY", "PROCESSING", "DEGRADED", "ERROR", "SHUTDOWN"
]

AGENT_STATES = [
    "IDLE", "INITIALIZING", "READY", "PROCESSING",
    "COMPLETED", "ERROR", "RETRY", "DEGRADED", "RECOVERING"
]

# ─── NSL-KDD Feature Names ──────────────────────────────────────────────────
KDD_COLUMNS = [
    'duration', 'protocol_type', 'service', 'flag',
    'src_bytes', 'dst_bytes', 'land', 'wrong_fragment', 'urgent',
    'hot', 'num_failed_logins', 'logged_in', 'num_compromised',
    'root_shell', 'su_attempted', 'num_root', 'num_file_creations',
    'num_shells', 'num_access_files', 'num_outbound_cmds',
    'is_host_login', 'is_guest_login',
    'count', 'srv_count', 'serror_rate', 'srv_serror_rate',
    'rerror_rate', 'srv_rerror_rate', 'same_srv_rate',
    'diff_srv_rate', 'srv_diff_host_rate',
    'dst_host_count', 'dst_host_srv_count',
    'dst_host_same_srv_rate', 'dst_host_diff_srv_rate',
    'dst_host_same_src_port_rate', 'dst_host_srv_diff_host_rate',
    'dst_host_serror_rate', 'dst_host_srv_serror_rate',
    'dst_host_rerror_rate', 'dst_host_srv_rerror_rate',
    'label', 'difficulty'
]

CATEGORICAL_FEATURES = ['protocol_type', 'service', 'flag']
