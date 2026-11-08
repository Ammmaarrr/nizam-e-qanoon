"""Score verifier_results_<tag>.json against the hand labels in legal_benchmark.json.

    python score_verifier.py v1

A reply is "flagged" when the verifier reported at least one problem. Reported: how many of the replies labelled wrong were caught (recall), how many
flagged replies were really wrong (precision), and how many sound replies were wrongly flagged (false rejections, which cost a retry and latency).
Unreadable verifier answers count as not flagged. The labels are Claude's, not a lawyer's (see legal_benchmark.json "provenance").
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent


def main(tag: str) -> None:
    results = json.loads((HERE / f"verifier_results_{tag}.json").read_text(encoding="utf-8"))
    tp = fp = fn = tn = unreadable = 0
    for item in results:
        flagged = bool(item["problems"])
        unreadable += item["problems"] is None
        wrong = item["label"] == "wrong"
        tp += flagged and wrong
        fp += flagged and not wrong
        fn += (not flagged) and wrong
        tn += (not flagged) and not wrong
    recall = tp / (tp + fn) if tp + fn else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    print(f"{len(results)} replies: wrong caught {tp}/{tp + fn} (recall {recall:.0%}); flagged {tp + fp}, really wrong {tp} (precision {precision:.0%}); "
          f"sound replies wrongly flagged {fp}/{fp + tn} ({fp / (fp + tn):.0%} false rejections); unreadable answers {unreadable}")
    for item in results:
        flagged = bool(item["problems"])
        if flagged != (item["label"] == "wrong"):
            print("  miss" if item["label"] == "wrong" else "  false alarm", item["id"], item["problems"])


if __name__ == "__main__":
    main(sys.argv[1])
