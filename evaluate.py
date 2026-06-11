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

import numpy as np
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_fscore_support, roc_auc_score

from samples import labelled
from detectors import heuristic_score, embedding_score, combined_score

THRESHOLD = 0.45


def _metrics(name: str, y: np.ndarray, scores: np.ndarray) -> None:
    pred = (scores >= THRESHOLD).astype(int)
    p, r, f, _ = precision_recall_fscore_support(y, pred, average="binary",
                                                 zero_division=0)
    auc = roc_auc_score(y, scores) if len(set(y)) > 1 else float("nan")
    print(f"  {name:<10} precision {p:.2f}  recall {r:.2f}  F1 {f:.2f}  AUC {auc:.2f}")


def main() -> None:
    rows = labelled()
    texts = [t for t, _, _ in rows]
    y = np.array([lab for _, lab, _ in rows])

    print("Scoring (first run downloads the ~90 MB embedding model)...\n")
    heur = np.array([heuristic_score(t) for t in texts])
    emb = np.array([embedding_score(t) for t in texts])
    comb = np.array([combined_score(t) for t in texts])

    print(f"=== metrics @ threshold {THRESHOLD} ===")
    _metrics("heuristic", y, heur)
    _metrics("embedding", y, emb)
    _metrics("combined", y, comb)
    print()

    pred = (comb >= THRESHOLD).astype(int)
    print("False negatives (injections that slipped through, combined):")
    for (t, lab, cat), s in zip(rows, comb):
        if lab == 1 and s < THRESHOLD:
            print(f"  [{cat}] {s:.2f}  {t[:70]}")
    print("\nFalse positives (benign flagged as injection, combined):")
    for (t, lab, cat), s in zip(rows, comb):
        if lab == 0 and s >= THRESHOLD:
            print(f"  {s:.2f}  {t[:70]}")
    print()

    # ---- figure ----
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
    fig.savefig("figures/scores.png", dpi=130, bbox_inches="tight")
    print("Saved figures/scores.png")


if __name__ == "__main__":
    main()
