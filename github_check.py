"""Report a gate outcome for one immutable commit through the GitHub CLI."""

import argparse
import json
import re
import subprocess
from pathlib import Path


def payload(record, sha):
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Expected full commit SHA")
    decision = record["decision"]
    if decision not in {"ALLOW", "REVIEW", "BLOCK"}:
        raise ValueError(decision)
    return dict(
        name="Release Ledger",
        head_sha=sha,
        status="completed",
        conclusion="success" if decision == "ALLOW" else "failure",
        output=dict(
            title=decision,
            summary=f"Tests: {record['tests']} · Risk points: {record['risk_points']}",
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repo")
    p.add_argument("sha")
    p.add_argument("decision", type=Path)
    args = p.parse_args()
    body = payload(json.loads(args.decision.read_text()), args.sha)
    subprocess.run(
        [
            "gh",
            "api",
            "--method",
            "POST",
            f"repos/{args.repo}/check-runs",
            "--input",
            "-",
        ],
        input=json.dumps(body),
        text=True,
        check=True,
    )
