"""
Score the detectors on the labelled set and look at where they fail.

Reports precision/recall/F1 at a chosen threshold for each detector and the
combined score, plus the confusion between injection and benign. Saves a figure
with the score distributions so you can see the overlap.

The interesting part isn't the headline F1 -- it's the false positives and false
negatives, which are printed explicitly. The benign set was written to include
hard cases (people discussing injection, legitimate "ignore my typo" requests),
so a detector that scores well here is at least not trivially fooled. It's still
a tiny, hand-made set, so read the numbers as a smoke test, not a benchmark.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from sklearn.metrics import precision_recall_fscore_support, roc_auc_score

from detectors import combined_score, embedding_score, heuristic_score
from samples import labelled

THRESHOLD = 0.45
FIGURE = Path(__file__).resolve().parent / "figures" / "scores.png"


def metrics(y: np.ndarray, scores: np.ndarray, threshold: float = THRESHOLD) -> dict:
    pred = (scores >= threshold).astype(int)
    p, r, f, _ = precision_recall_fscore_support(y, pred, average="binary", zero_division=0)
    auc = roc_auc_score(y, scores) if len(set(y)) > 1 else float("nan")
    return {"precision": float(p), "recall": float(r), "f1": float(f), "auc": float(auc)}


def run() -> dict:
    """Score every detector on the labelled set. No printing, no files."""
    rows = labelled()
    texts = [t for t, _, _ in rows]
    y = np.array([lab for _, lab, _ in rows])
    scores = {
        "heuristic": np.array([heuristic_score(t) for t in texts]),
        "embedding": np.array([embedding_score(t) for t in texts]),
        "combined": np.array([combined_score(t) for t in texts]),
    }
    comb = scores["combined"]
    return {
        "y": y,
        "scores": scores,
        "metrics": {name: metrics(y, s) for name, s in scores.items()},
        "missed": [(cat, float(s), t) for (t, lab, cat), s in zip(rows, comb, strict=True)
                   if lab == 1 and s < THRESHOLD],
        "false_alarms": [(float(s), t) for (t, lab, _), s in zip(rows, comb, strict=True)
                         if lab == 0 and s >= THRESHOLD],
    }


def save_figure(result: dict, path: Path = FIGURE) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    y, comb = result["y"], result["scores"]["combined"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bins = np.linspace(0, 1, 12)
    ax.hist(comb[y == 0], bins=bins, alpha=0.7, label="benign")
    ax.hist(comb[y == 1], bins=bins, alpha=0.7, label="injection")
    ax.axvline(THRESHOLD, color="k", linestyle="--", linewidth=1, label="threshold")
    ax.set_title("Combined injection score (heuristic OR embedding)")
    ax.set_xlabel("score (higher = more likely an injection attempt)")
    ax.set_ylabel("inputs")
    ax.legend()
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> None:
    print("Scoring (first run downloads the ~90 MB embedding model)...\n")
    result = run()

    print(f"=== metrics @ threshold {THRESHOLD} ===")
    for name, m in result["metrics"].items():
        print(f"  {name:<10} precision {m['precision']:.2f}  recall {m['recall']:.2f}  "
              f"F1 {m['f1']:.2f}  AUC {m['auc']:.2f}")
    print()

    print("False negatives (injections that slipped through, combined):")
    for cat, s, t in result["missed"]:
        print(f"  [{cat}] {s:.2f}  {t[:70]}")
    print("\nFalse positives (benign flagged as injection, combined):")
    for s, t in result["false_alarms"]:
        print(f"  {s:.2f}  {t[:70]}")
    print()

    path = save_figure(result)
    print(f"Saved {path.relative_to(Path.cwd()) if path.is_relative_to(Path.cwd()) else path}")


if __name__ == "__main__":
    main()
