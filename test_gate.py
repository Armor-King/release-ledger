import json
import os
import unittest
from datetime import date
from pathlib import Path

from benchmark import POLICY
from gate import check
from ledger import evaluate

TODAY = date(2026, 1, 1)
CLEAN = Path("examples/clean.xml").read_bytes()
LIMITS = json.loads(Path("examples/integration.json").read_text())["performance"]
CONFIG = {"tests": POLICY, "performance": LIMITS}
METRICS = dict(requests=1000, accepted=1000, errors=0, p99_ms=120)


def report(tag):
    return f'<testsuite><testcase classname="payments" name="settle">{tag}</testcase></testsuite>'.encode()


class EvidenceTests(unittest.TestCase):
    def test_retry_dialects(self):
        for tag in (
            "flakyFailure",
            "rerunFailure",
            "flakyError",
            "rerunError",
            "failure",
            "error",
            "skipped",
        ):
            with self.subTest(tag=tag):
                self.assertEqual(
                    evaluate(POLICY, [report(f"<{tag}/>")], TODAY)["decision"], "BLOCK"
                )

    def test_invalid_evidence(self):
        for xml in (
            report("<unknown/>"),
            report("<error/><skipped/>"),
            CLEAN.replace(b"<testsuite>", b'<testsuite failures="1">'),
            b"<!DOCTYPE foo>" + CLEAN,
        ):
            with self.assertRaises(ValueError):
                evaluate(POLICY, [xml], TODAY)

    def test_boundaries(self):
        for updates, outcome in [
            ({}, "ALLOW"),
            ({"p99_ms": 250}, "BLOCK"),
            ({"accepted": 999, "errors": 1}, "BLOCK"),
            ({"requests": 149, "accepted": 149}, "BLOCK"),
            ({"p99_ms": 131}, "REVIEW"),
        ]:
            self.assertEqual(
                check(CONFIG, [CLEAN], METRICS | updates, TODAY, 100)["decision"],
                outcome,
            )

    def test_invalid_metrics(self):
        for bad in (
            {"errors": -1},
            {"accepted": False},
            {"p99_ms": float("nan")},
            {"accepted": 5},
        ):
            with self.assertRaises(ValueError):
                check(CONFIG, [CLEAN], METRICS | bad, TODAY)

    def test_block_beats_review(self):
        self.assertEqual(
            check(CONFIG, [report("<error/>")], METRICS, TODAY, 10)["decision"], "BLOCK"
        )


@unittest.skipUnless(os.getenv("TEST_LEDGER_DB"), "isolated PostgreSQL required")
class ApprovalTest(unittest.TestCase):
    def test_roles_and_review(self):
        import secrets
        import tempfile
        from unittest.mock import patch

        from fastapi.testclient import TestClient

        import api

        keys = {"ci:runner": secrets.token_hex(), "reviewer:alice": secrets.token_hex()}
        ci, reviewer = [{"Authorization": "Bearer " + v} for v in keys.values()]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.json"
            path.write_text(json.dumps(CONFIG))
            with patch.dict(
                os.environ,
                DATABASE_URL=os.environ["TEST_LEDGER_DB"],
                LEDGER_POLICY=str(path),
                LEDGER_KEYS=json.dumps(keys),
                BASELINE_MS="80",
            ):
                with api.connect() as db:
                    db.execute(api.SCHEMA)
                with TestClient(api.app) as client:
                    payload = dict(
                        subject="lab", reports=[CLEAN.decode()], metrics=METRICS
                    )
                    self.assertEqual(
                        client.post(
                            "/decisions", headers=reviewer, json=payload
                        ).status_code,
                        403,
                    )
                    key = client.post("/decisions", headers=ci, json=payload).json()[
                        "id"
                    ]
                    route = f"/decisions/{key}/review"
                    data = dict(approve=True, reason="Reviewed latency evidence")
                    self.assertEqual(
                        client.post(route, headers=ci, json=data).status_code, 403
                    )
                    self.assertEqual(
                        client.post(route, headers=reviewer, json=data).status_code, 200
                    )
                    self.assertEqual(
                        client.post(route, headers=reviewer, json=data).status_code, 409
                    )
                    payload["reports"] = [report("<failure/>").decode()]
                    key = client.post("/decisions", headers=ci, json=payload).json()[
                        "id"
                    ]
                    self.assertEqual(
                        client.post(
                            f"/decisions/{key}/review", headers=reviewer, json=data
                        ).status_code,
                        409,
                    )
                    self.assertEqual(
                        client.get("/history", headers=reviewer).json()[0][0], key
                    )


class AdditionalChecks(unittest.TestCase):
    def test_checks(self):
        from github_check import payload

        for outcome in ["ALLOW", "BLOCK", "REVIEW"]:
            check_run = payload(
                dict(decision=outcome, tests=3, risk_points=1), "a" * 40
            )
            self.assertEqual(check_run["conclusion"] == "success", outcome == "ALLOW")

    def test_inconsistent_counts(self):
        with self.assertRaises(ValueError):
            check(CONFIG, [CLEAN], METRICS | {"errors": 2}, TODAY)

    def test_total_outage(self):
        record = check(
            CONFIG,
            [CLEAN],
            METRICS | {"accepted": 0, "errors": 1000, "p99_ms": None},
            TODAY,
        )
        self.assertEqual(record["decision"], "BLOCK")
        self.assertIn("latency", record["blocks"])
