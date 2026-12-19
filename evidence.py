"""Normalize pytest, JUnit and Surefire retry evidence without guessing success."""

import xml.etree.ElementTree as ET

META = {"properties", "system-out", "system-err"}
RETRIES = {"flakyFailure", "flakyError", "rerunError", "rerunFailure"}


def normalize(data):
    if len(data) > 32000000 or b"<!DOCTYPE" in data.upper() or b"\0" in data:
        raise ValueError("Unsupported XML declaration, encoding or size")
    root = ET.fromstring(data)
    seen = set()
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError("Expected JUnit")
    for suite in root.iter():
        if suite.tag not in ("testsuite", "testsuites"):
            continue
        if any(c.tag not in META | {"testsuite", "testcase"} for c in suite):
            raise ValueError("Unknown suite evidence")
        cases = list(suite.iter("testcase"))
        for attr, tag in (
            ("tests", None),
            ("failures", "failure"),
            ("errors", "error"),
        ):
            if attr in suite.attrib:
                count = sum(tag is None or c.find(tag) is not None for c in cases)
                if int(suite.get(attr)) != count:
                    raise ValueError("Inconsistent suite totals")
    for case in root.iter("testcase"):
        parts = [case.attrib[k] for k in ("classname", "name")]
        if any(not p.strip() for p in parts):
            raise ValueError("Empty identity")
        name = "::".join(parts)
        if name in seen:
            raise ValueError("Duplicate test")
        seen.add(name)
        tags = [c.tag for c in case if c.tag not in META]
        if any(t not in RETRIES | {"error", "failure", "skipped"} for t in tags):
            raise ValueError("Unknown outcome")
        normal = [t for t in tags if t not in RETRIES]
        if len(normal) > 1:
            raise ValueError("Conflicting results")
        retries = [
            "error" if t.endswith("Error") else "failure" for t in tags if t in RETRIES
        ]
        if any(t.startswith("rerun") for t in tags):
            if normal == ["skipped"]:
                raise ValueError("Ambiguous retry")
            states = normal + retries
        elif retries:
            if normal:
                raise ValueError("Ambiguous flaky result")
            states = retries + ["pass"]
        else:
            states = normal or ["pass"]
        yield name, states
    if not seen:
        raise ValueError("Empty report")
