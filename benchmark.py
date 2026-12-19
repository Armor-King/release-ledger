"""Measure parsing, policy evaluation, hashes and JSON serialization."""

import csv
import json
import time
from datetime import date
from pathlib import Path

from ledger import evaluate

POLICY = json.loads(Path("examples/policy.json").read_text())


def scenario(kind, n):
    extra = "".join(
        f'<testcase classname="batch" name="case{i}"/>' for i in range(n - 2)
    )
    source = {"waiver": "flaky", "expired": "flaky", "retry": "regression"}.get(
        kind, kind
    )
    xml = (
        Path(f"examples/{source}.xml")
        .read_text()
        .replace("</testsuite>", extra + "</testsuite>")
    )
    reports = [xml.encode()]
    if kind in ("waiver", "expired", "retry"):
        reports.append(Path("examples/clean.xml").read_bytes())
    return reports, date(2027 if kind == "expired" else 2026, 1, 1)


def run():
    with open("results/runs.csv", "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(
            ["tests", "scenario", "repeat", "expected", "actual", "elapsed_ms"]
        )
        for n in (100, 1000, 10000):
            for kind in ("clean", "regression", "waiver", "expired", "retry"):
                reports, today = scenario(kind, n)
                expected = "ALLOW" if kind in ("clean", "waiver") else "BLOCK"
                for i in range(21):
                    start = time.perf_counter_ns()
                    record = evaluate(POLICY, reports, today)
                    json.dumps(record)
                    elapsed = (time.perf_counter_ns() - start) / 1e6
                    if i:
                        writer.writerow(
                            [n, kind, i, expected, record["decision"], elapsed]
                        )
                    assert record["decision"] == expected and record["tests"] == n


if __name__ == "__main__":
    run()
