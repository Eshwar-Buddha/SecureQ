"""Feature processor on synthetic frame."""
import pandas as pd

from data.feature_processor import FeatureProcessor


def test_fit_transform_shapes():
    rows = []
    for i in range(40):
        rows.append({
            "duration": float(i),
            "protocol_type": "tcp" if i % 2 == 0 else "udp",
            "service": "http",
            "flag": "SF",
            "src_bytes": 100 + i,
            "dst_bytes": 200,
            "land": 0,
            "wrong_fragment": 0,
            "urgent": 0,
            "hot": 0,
            "num_failed_logins": 0,
            "logged_in": 1,
            "num_compromised": 0,
            "root_shell": 0,
            "su_attempted": 0,
            "num_root": 0,
            "num_file_creations": 0,
            "num_shells": 0,
            "num_access_files": 0,
            "num_outbound_cmds": 0,
            "is_host_login": 0,
            "is_guest_login": 0,
            "count": 1,
            "srv_count": 1,
            "serror_rate": 0.0,
            "srv_serror_rate": 0.0,
            "rerror_rate": 0.0,
            "srv_rerror_rate": 0.0,
            "same_srv_rate": 1.0,
            "diff_srv_rate": 0.0,
            "srv_diff_host_rate": 0.0,
            "dst_host_count": 1,
            "dst_host_srv_count": 1,
            "dst_host_same_srv_rate": 1.0,
            "dst_host_diff_srv_rate": 0.0,
            "dst_host_same_src_port_rate": 1.0,
            "dst_host_srv_diff_host_rate": 0.0,
            "dst_host_serror_rate": 0.0,
            "dst_host_srv_serror_rate": 0.0,
            "dst_host_rerror_rate": 0.0,
            "dst_host_srv_rerror_rate": 0.0,
            "label": "normal" if i % 3 != 0 else "neptune",
            "difficulty": 0,
        })
    df = pd.DataFrame(rows)
    df["binary_label"] = (df["label"] != "normal").astype(int)
    proc = FeatureProcessor(n_components=4)
    X = proc.fit_transform(df)
    assert X.shape == (40, 4)
