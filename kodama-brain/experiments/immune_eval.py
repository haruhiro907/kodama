"""3検出器を実際の本番モジュールで同一の未使用合成系列に評価する。"""

import json
import random
from pathlib import Path

from kodama.immune.detector import AnomalyDetector

ROOT = Path(__file__).resolve().parent


def main():
    rows = []
    for seed in range(200, 210):
        random_source = random.Random(seed)
        stream = []
        for tick in range(1000):
            anomalous = tick >= 30 and tick % 83 in (0, 1, 2)
            baseline = 6 + max(0, tick - 500) * 0.008
            value = max(0.0, random_source.gauss(baseline, 1.5)) + (
                random_source.choice([4.0, 8.0, 40.0]) if anomalous else 0.0
            )
            stream.append((value, anomalous))
        for method in ["ewma", "window", "online_z"]:
            detector = AnomalyDetector(method)
            tp = fp = tn = fn = 0
            for value, label in stream:
                alarm = detector.observe(value)
                tp += alarm and label
                fp += alarm and not label
                fn += not alarm and label
                tn += not alarm and not label
            precision = tp / max(1, tp + fp)
            recall = tp / max(1, tp + fn)
            rows.append(
                dict(
                    seed=seed,
                    method=method,
                    tp=tp,
                    fp=fp,
                    tn=tn,
                    fn=fn,
                    precision=precision,
                    recall=recall,
                    f1=2 * precision * recall / max(1e-15, precision + recall),
                    false_positive_rate=fp / (fp + tn),
                )
            )
    (ROOT / "results/immune-v02.json").write_text(
        json.dumps(
            {
                "note": "synthetic spikes and normal drift; all three are production implementations; not malware detection",
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
