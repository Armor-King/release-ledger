"""Combine test decisions with measured performance evidence."""

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from ledger import digest, evaluate


def check(policy, reports, metrics, today, baseline_ms=None):
    if set(policy) != {"tests", "performance"}:
        raise ValueError("Expected tests and performance")
    limits = policy["performance"]
    if set(limits) != {
        "min_requests",
        "max_p99_ms",
        "max_errors_pct",
        "review_regression_pct",
    } or any(
        type(v) not in (int, float) or not math.isfinite(v) or v <= 0
        for v in limits.values()
    ):
        raise ValueError("Invalid performance thresholds")
    record = evaluate(policy["tests"], reports, today)
    total, accepted, errors = [metrics[k] for k in ("requests", "accepted", "errors")]
    if (
        any(type(n) != int or n < 0 for n in (total, accepted, errors))
        or total <= 0
        or total != accepted + errors
    ):
        raise ValueError("Inconsistent request counts")
    p99 = metrics["p99_ms"]
    if accepted and (
        type(p99) not in (int, float) or not math.isfinite(p99) or p99 < 0
    ):
        raise ValueError("Invalid latency")
    blocks = []
    if record["decision"] == "BLOCK":
        blocks.append("tests")
    if total < limits["min_requests"]:
        blocks.append("sample_size")
    if not accepted or p99 >= limits["max_p99_ms"]:
        blocks.append("latency")
    if 100 * errors / total >= limits["max_errors_pct"]:
        blocks.append("error_budget")
    review = []
    if baseline_ms is not None:
        if (
            type(baseline_ms) not in (float, int)
            or baseline_ms <= 0
            or not math.isfinite(baseline_ms)
        ):
            raise ValueError("Invalid baseline")
        if accepted and p99 > baseline_ms * (1 + limits["review_regression_pct"] / 100):
            review.append("latency_regression")
    if any(f["result"] == "WAIVED" for f in record["findings"]):
        review.append("waiver")
    record.update(
        decision="BLOCK" if blocks else "REVIEW" if review else "ALLOW",
        blocks=blocks,
        review=review,
        baseline_ms=baseline_ms,
        risk_points=10 * len(blocks) + len(review),
        metrics=metrics,
        policy_sha256=digest(json.dumps(policy, sort_keys=True).encode()),
    )
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("policy", type=Path)
    parser.add_argument("metrics", type=Path)
    parser.add_argument("reports", type=Path, nargs="+")
    parser.add_argument("--baseline-ms", type=float)
    args = parser.parse_args()
    record = check(
        json.loads(args.policy.read_bytes()),
        [p.read_bytes() for p in args.reports],
        json.loads(args.metrics.read_bytes()),
        datetime.now(timezone.utc).date(),
        args.baseline_ms,
    )
    print(json.dumps(record, indent=2))
    raise SystemExit(0 if record["decision"] == "ALLOW" else 1)


if __name__ == "__main__":
    main()
