import csv
import statistics
from collections import defaultdict

groups = defaultdict(list)
with open("results/runs.csv") as data:
    for row in csv.DictReader(data):
        groups[int(row["tests"])].append(row)
print("| Cases | Median ms | p95 ms | False blocks | Missed blocks |")
print("|---:|---:|---:|---:|---:|")
for n, rows in sorted(groups.items()):
    assert len(rows) == 100
    times = sorted(float(r["elapsed_ms"]) for r in rows)
    mistakes = [r["expected"] for r in rows if r["actual"] != r["expected"]]
    print(
        f"| {n} | {statistics.median(times):.3f} | {times[94]:.3f} | {mistakes.count('ALLOW')} | {mistakes.count('BLOCK')} |"
    )
