import subprocess
import sys
import unittest
from copy import deepcopy
from datetime import date

from benchmark import POLICY, scenario
from ledger import evaluate


class GateTests(unittest.TestCase):
    def test_decisions(self):
        for kind, result in [
            ("clean", None),
            ("regression", "FAIL"),
            ("waiver", "WAIVED"),
            ("retry", "FAIL"),
            ("expired", "EXPIRED"),
        ]:
            with self.subTest(kind=kind):
                record = evaluate(POLICY, *scenario(kind, 10))
                self.assertEqual(
                    record["decision"],
                    "ALLOW" if result in (None, "WAIVED") else "BLOCK",
                )
                if result:
                    self.assertEqual(record["findings"][0]["result"], result)
                if kind == "waiver":
                    self.assertEqual(
                        record["findings"][0]["attempts"], ["failure", "pass"]
                    )

    def test_missing_error_skipped(self):
        for tag in ["<error/>", "<skipped/>", "<failure/>"]:
            data = f'<testsuite><testcase classname="payments" name="settle">{tag}</testcase></testsuite>'
            self.assertEqual(
                evaluate(POLICY, [data.encode()], date.today())["decision"], "BLOCK"
            )
        data = b'<testsuite><testcase classname="other" name="ok"/></testsuite>'
        self.assertEqual(
            evaluate(POLICY, [data], date.today())["findings"][0]["result"], "MISSING"
        )

    def test_invalid_exception(self):
        for key in POLICY["exceptions"][0]:
            policy = deepcopy(POLICY)
            del policy["exceptions"][0][key]
            with self.assertRaises(ValueError):
                evaluate(policy, *scenario("clean", 10))

    def test_no_waiver_for_persistent_failure(self):
        reports, today = scenario("waiver", 5)
        self.assertEqual(evaluate(POLICY, reports[:1], today)["decision"], "BLOCK")

    def test_cli(self):
        for path, code in [("clean.xml", 0), ("regression.xml", 1), ("policy.json", 2)]:
            proc = subprocess.run(
                [
                    sys.executable,
                    "ledger.py",
                    "examples/policy.json",
                    "examples/" + path,
                ],
                capture_output=True,
            )
            self.assertEqual(proc.returncode, code)
