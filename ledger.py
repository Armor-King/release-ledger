"""Evaluate complete JUnit reports and optional retry subsets."""
import argparse
import hashlib
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
import xml.etree.ElementTree as ET


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate(policy):
    if not isinstance(policy,dict) or set(policy) != {"version","required","exceptions"}:
        raise ValueError("Expected version, required and exceptions")
    required = policy["required"]
    if type(policy["version"]) is not int or policy["version"] != 1:
        raise ValueError("Unsupported policy")
    if not isinstance(required,list) or not required or not all(
            isinstance(x,str) and x.strip() for x in required) or len(set(required)) != len(required):
        raise ValueError("List unique required tests")
    if not isinstance(policy["exceptions"],list):
        raise ValueError("Expected exception list")
    rules = {}
    for rule in policy["exceptions"]:
        if not isinstance(rule,dict) or set(rule) != {"test","owner","reason","expires"} or not all(
                isinstance(v,str) and v.strip() for v in rule.values()):
            raise ValueError("Invalid exception")
        if rule["test"] in rules:
            raise ValueError("Duplicate exception")
        date.fromisoformat(rule["expires"])
        rules[rule["test"]] = rule
    return rules


def evaluate(policy, reports, today):
    rules = validate(policy)
    history = {}
    for index, data in enumerate(reports):
        root = ET.fromstring(data)
        if root.tag not in ("testsuite","testsuites"):
            raise ValueError("Expected JUnit")
        seen = set()
        for case in root.iter("testcase"):
            name = case.attrib["classname"]+"::"+case.attrib["name"]
            if name in seen or (index and name not in history):
                raise ValueError("Duplicate test or unknown retry")
            seen.add(name)
            state = next((k for k in ("error","failure","skipped") if case.find(k) is not None),"pass")
            history.setdefault(name,[]).append(state)
        if not seen:
            raise ValueError("Empty report")
    findings = []
    required = set(policy["required"])
    for name in sorted(required | history.keys()):
        states = history.get(name,[])
        rule = rules.get(name)
        if not states or (name in required and "skipped" in states):
            result = "MISSING"
        elif "error" in states:
            result = "ERROR"
        elif "failure" in states:
            if states[-1] != "pass" or not rule:
                result = "FAIL"
            elif date.fromisoformat(rule["expires"]) <= today:
                result = "EXPIRED"
            else:
                result = "WAIVED"
        else:
            continue
        findings.append(dict(test=name,attempts=states,result=result,exception=rule))
    blocked = any(f["result"] != "WAIVED" for f in findings)
    return dict(decision="BLOCK" if blocked else "ALLOW",as_of=today.isoformat(),
                policy_sha256=digest(json.dumps(policy,sort_keys=True).encode()),
                reports=[digest(r) for r in reports],tests=len(history),findings=findings)


def markdown(record):
    lines = ["# Release decision — "+record["decision"],"",
             f"{record['tests']} tests · {record['as_of']}",""]
    for finding in record["findings"]:
        lines.append("    "+json.dumps(finding,ensure_ascii=True))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("policy",type=Path)
    parser.add_argument("reports",nargs="+",type=Path)
    parser.add_argument("--as-of",type=date.fromisoformat,default=datetime.now(timezone.utc).date())
    parser.add_argument("--json",action="store_true")
    args = parser.parse_args()
    try:
        record = evaluate(json.loads(args.policy.read_bytes()),
                          [p.read_bytes() for p in args.reports],args.as_of)
    except (ValueError,KeyError,OSError,ET.ParseError,LookupError) as exc:
        parser.error(str(exc))
    print(json.dumps(record,indent=2) if args.json else markdown(record))
    return int(record["decision"]=="BLOCK")


if __name__ == "__main__":
    sys.exit(main())
