"""Repeatable targeted mutations of decision boundaries in temporary copies."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

mutations = [
    ("gate.py", "p99 >= limits", "p99>limits"),
    ("gate.py", "100 * errors / total >=", "100*errors/total>"),
    ("gate.py", "total < limits", "total>limits"),
    ("gate.py", "if not accepted or", "if not accepted and"),
    ("gate.py", "total != accepted + errors", "False"),
    ("ledger.py", 'states[-1] != "pass"', "False"),
    ("ledger.py", "<= today", "< today"),
    ("ledger.py", 'elif "error" in states', "elif False"),
    ("evidence.py", "states = normal + retries", 'states=["pass"]'),
    ("evidence.py", 'states = retries + ["pass"]', 'states=["pass"]'),
]


def run():
    outcomes = []
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        shutil.copytree("examples", root / "examples")
        for source in Path(".").glob("*.py"):
            shutil.copy(source, root / source)

        def tests():
            return subprocess.run(
                [sys.executable, "-B", "-m", "unittest", "test_gate", "test_ledger"],
                cwd=root,
                capture_output=True,
            )

        if tests().returncode:
            raise RuntimeError("Baseline failed")
        for file, old, new in mutations:
            original = Path(file).read_text()
            assert old in original
            (root / file).write_text(original.replace(old, new, 1))
            p = tests()
            (root / file).write_text(original)
            outcomes.append(
                dict(file=file, before=old, after=new, killed=p.returncode != 0)
            )
    Path("results/mutations.json").write_text(json.dumps(outcomes, indent=2))
    print(sum(o["killed"] for o in outcomes), len(outcomes))


if __name__ == "__main__":
    run()
