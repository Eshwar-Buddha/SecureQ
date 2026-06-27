"""
QuantumShield-ML Synthetic Data Generator
Generates synthetic network traffic data as fallback when NSL-KDD is unavailable.
"""
import numpy as np
import pandas as pd

from core.config import KDD_COLUMNS
from core.logger import get_logger

logger = get_logger("SyntheticGenerator")


def generate_synthetic_data(n_samples: int = 1000,
                            attack_ratio: float = 0.4,
                            seed: int = 42) -> pd.DataFrame:
    """
    Generate synthetic network traffic data matching KDD feature structure.
    Normal traffic has lower values; attack traffic has anomalous patterns.
    """
    np.random.seed(seed)
    n_attack = int(n_samples * attack_ratio)
    n_normal = n_samples - n_attack

    logger.info(
        f"Generating synthetic data: "
        f"{n_normal} normal + {n_attack} attack samples"
    )

    # Protocols and services
    protocols = ['tcp', 'udp', 'icmp']
    services = ['http', 'smtp', 'ftp_data', 'private', 'other',
                'domain_u', 'telnet', 'finger']
    flags = ['SF', 'S0', 'REJ', 'RSTR', 'RSTO', 'SH', 'S1']

    records = []

    # Normal traffic
    for _ in range(n_normal):
        record = _generate_normal_record(protocols, services, flags)
        record['label'] = 'normal'
        record['difficulty'] = np.random.randint(15, 22)
        records.append(record)

    # Attack traffic
    attack_types = ['neptune', 'smurf', 'ipsweep', 'portsweep',
                    'satan', 'back', 'teardrop', 'nmap']
    for _ in range(n_attack):
        record = _generate_attack_record(protocols, services, flags)
        record['label'] = np.random.choice(attack_types)
        record['difficulty'] = np.random.randint(10, 21)
        records.append(record)

    df = pd.DataFrame(records, columns=KDD_COLUMNS)
    df = df.sample(frac=1, random_state=seed).reset_index(drop=True)
    df['binary_label'] = (df['label'] != 'normal').astype(int)

    logger.info(f"Generated {len(df)} synthetic samples")
    return df


def _generate_normal_record(protocols, services, flags) -> dict:
    """Generate a normal traffic record."""
    return {
        'duration': np.random.exponential(50),
        'protocol_type': np.random.choice(protocols, p=[0.6, 0.3, 0.1]),
        'service': np.random.choice(services, p=[0.4, 0.15, 0.1, 0.1,
                                                  0.1, 0.05, 0.05, 0.05]),
        'flag': np.random.choice(flags, p=[0.7, 0.1, 0.05, 0.05,
                                            0.03, 0.04, 0.03]),
        'src_bytes': np.random.exponential(300),
        'dst_bytes': np.random.exponential(2000),
        'land': 0,
        'wrong_fragment': 0,
        'urgent': 0,
        'hot': np.random.choice([0, 1], p=[0.9, 0.1]),
        'num_failed_logins': 0,
        'logged_in': np.random.choice([0, 1], p=[0.3, 0.7]),
        'num_compromised': 0,
        'root_shell': 0,
        'su_attempted': 0,
        'num_root': 0,
        'num_file_creations': 0,
        'num_shells': 0,
        'num_access_files': 0,
        'num_outbound_cmds': 0,
        'is_host_login': 0,
        'is_guest_login': 0,
        'count': np.random.randint(1, 50),
        'srv_count': np.random.randint(1, 50),
        'serror_rate': np.random.uniform(0, 0.1),
        'srv_serror_rate': np.random.uniform(0, 0.1),
        'rerror_rate': np.random.uniform(0, 0.1),
        'srv_rerror_rate': np.random.uniform(0, 0.1),
        'same_srv_rate': np.random.uniform(0.8, 1.0),
        'diff_srv_rate': np.random.uniform(0, 0.2),
        'srv_diff_host_rate': np.random.uniform(0, 0.3),
        'dst_host_count': np.random.randint(50, 256),
        'dst_host_srv_count': np.random.randint(50, 256),
        'dst_host_same_srv_rate': np.random.uniform(0.5, 1.0),
        'dst_host_diff_srv_rate': np.random.uniform(0, 0.2),
        'dst_host_same_src_port_rate': np.random.uniform(0, 0.5),
        'dst_host_srv_diff_host_rate': np.random.uniform(0, 0.1),
        'dst_host_serror_rate': np.random.uniform(0, 0.1),
        'dst_host_srv_serror_rate': np.random.uniform(0, 0.1),
        'dst_host_rerror_rate': np.random.uniform(0, 0.1),
        'dst_host_srv_rerror_rate': np.random.uniform(0, 0.1),
    }


def _generate_attack_record(protocols, services, flags) -> dict:
    """Generate an attack traffic record with anomalous patterns."""
    record = _generate_normal_record(protocols, services, flags)

    # Make it anomalous
    record['serror_rate'] = np.random.uniform(0.5, 1.0)
    record['srv_serror_rate'] = np.random.uniform(0.5, 1.0)
    record['same_srv_rate'] = np.random.uniform(0, 0.3)
    record['diff_srv_rate'] = np.random.uniform(0.5, 1.0)
    record['count'] = np.random.randint(100, 500)
    record['dst_host_serror_rate'] = np.random.uniform(0.5, 1.0)
    record['dst_host_srv_serror_rate'] = np.random.uniform(0.5, 1.0)
    record['flag'] = np.random.choice(['S0', 'REJ', 'RSTR'], p=[0.5, 0.3, 0.2])
    record['src_bytes'] = 0
    record['dst_bytes'] = 0

    return record
