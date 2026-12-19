# Release Ledger

[![Tests](https://github.com/Armor-King/release-ledger/actions/workflows/tests.yml/badge.svg)](https://github.com/Armor-King/release-ledger/actions/workflows/tests.yml) · [MIT](LICENSE) · [Changes](CHANGELOG.md)

**Should a passing retry erase a failed payment test?** Release Ledger preserves the first failure, evaluates a versioned policy and writes a Markdown decision or JSON audit record. A passing retry can clear a failure only under a named, unexpired exception.

## Combined release gate

Combine JUnit from [ShardPlan](https://github.com/Armor-King/shardplan) with measured HTTP outcomes from [Capacity Lab](https://github.com/Armor-King/capacity-lab). The integrated policy blocks on missing required tests, an insufficient sample, error budget or p99 violations. A relative regression or an approved test waiver routes to human review. Only ALLOW exits zero.

```sh
python gate.py examples/integration.json metrics.json suite.xml --baseline-ms 40
```

Generate the two inputs with Capacity Lab's pipeline.sh. [Approval API and failure analysis](docs/decisions.md) · [Checks adapter](docs/ci.md) · [Ten targeted mutations](results/mutations.json)

Run `python -m pip install '.[api]' -r dev.txt` then `make check`, `python -m pytest properties.py`, `python mutation.py` and `bash postgres-test.sh`. The final test requires Docker. Mutation results cover ten hand-picked changes to gate logic. They are not a repository-wide mutation score.

## Try four release decisions

Python 3.12+ with no external dependencies. Run from the repository root. The third and fourth commands deliberately return exit code 1.

```sh
python3 ledger.py examples/policy.json examples/clean.xml
python3 ledger.py examples/policy.json examples/flaky.xml examples/clean.xml --as-of 2026-12-01 --json
python3 ledger.py examples/policy.json examples/regression.xml examples/clean.xml
python3 ledger.py examples/policy.json examples/flaky.xml examples/clean.xml --as-of 2027-01-01
```

| Evidence | Decision | Reason |
|---|---|---|
| Clean report | ALLOW | Required checks passed |
| Receipt failed then passed before expiry | ALLOW | WAIVED with owner, reason and both attempts |
| Settlement failed then passed | BLOCK | No approved exception |
| Receipt retry on the expiry date | BLOCK | Exception is already invalid |

## Architecture

```mermaid
flowchart LR
  A[Full JUnit report] --> C[Ordered attempt history]
  B[Retry subsets] --> C
  D[Reviewed JSON policy] --> E[Decision engine]
  C --> E
  F[UTC date] --> E
  E --> G[Exit code for CI]
  E --> H[Markdown summary]
  E --> I[JSON evidence and input hashes]
```

## Enforcement contract

Use one full report followed by chronological retry reports. Each test needs a unique `classname::name` per file. Retry reports may contain only existing IDs. Missing or skipped required cases, errors and persistent failures block release. Skipped optional cases alone do not block. Exceptions require one exact test ID, owner, reason and exclusive expiry date. See the [policy](examples/policy.json).

Exit codes are 0 for allow, 1 for block and 2 for recognized invalid inputs. Treat every nonzero exit as a failed gate. Use the UTC default in CI. Reserve `--as-of` for historical replay. JSON includes hashes of the normalized policy and ordered report bytes for later comparison.

[Example workflow](.github/workflows/tests.yml) runs the gate on a fixture. For deployment, make the job required, use a protected policy revision, restrict policy edits to reviewers, and retain the JSON record with the build. The CLI cannot authenticate the report producer or enforce reviewer identity. Use trusted, unnamespaced JUnit XML with standard failure, error and skipped child elements. Export retries separately. The normalizer recognizes Surefire flakyFailure, flakyError, rerunFailure and rerunError. Unknown outcome tags and inconsistent test, failure or error totals invalidate the input.

## Benchmark

One hundred timed evaluations at each size on macOS 26.5.1, arm64, Python 3.12.13. Each size covers five labeled scenarios with 20 repetitions after one warmup per scenario.

| Cases | Median ms | p95 ms | False blocks | Missed blocks |
|---:|---:|---:|---:|---:|
| 100 | 0.207 | 0.224 | 0 | 0 |
| 1000 | 2.052 | 3.152 | 0 | 0 |
| 10000 | 20.897 | 22.358 | 0 | 0 |

[Raw observations](results/runs.csv) · [Scenario generator](benchmark.py) · [Decision tests](test_ledger.py)

The timer covers in-memory XML parsing, policy evaluation, evidence hashes and JSON serialization. It excludes report generation, disk access and interpreter startup. Zero discrepancies apply to these fixtures only. Repetitions measure timing variability and reuse the same five decision patterns.

```sh
python3 -m unittest -v
python3 benchmark.py
python3 report.py
```

The benchmark replaces the local CSV. To reproduce an incident, save the original policy and reports, replay at the release date and compare the JSON hashes. In the settlement example, a final-report-only check would have approved the release. Keeping the first report exposes the regression and gives the payments team a reproducible failure to investigate.
