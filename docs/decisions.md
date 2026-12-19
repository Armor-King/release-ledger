# ADR 1 · Separate exceptions from release approval

A flaky UI check passed on retry. A critical settlement check did too. The raw final report looks identical. A reviewer needs to know which original failures were covered by an approved exception and which still require investigation.

```mermaid
sequenceDiagram
    participant CI
    participant API
    participant DB as PostgreSQL
    participant Owner as Reviewer
    CI->>API: Subject, ordered reports, measured latency and errors
    API->>API: Apply server policy, UTC date and latency baseline
    API->>DB: Insert original record
    API-->>CI: ALLOW, BLOCK or REVIEW
    Owner->>API: Explain approval or rejection
    API->>DB: Insert only for an unresolved REVIEW
    DB-->>API: One row or conflict
```

**Decision.** CI submits evidence. A separate reviewer identity can record one verdict for a REVIEW. The database retains the initial decision. A primary key prevents conflicting reviews. There is no route to waive a hard block. The review verdict is evidence for a separate deployment controller. It does not automatically deploy or turn a failed CI check green.

The combined gate assigns ten points for each hard violation and one for each review signal. Hard violations always win. Relative regressions use a strict greater-than comparison. Absolute p99 and error budgets are exclusive. The points are a count of policy signals, without a statistical interpretation.

### Operate the API

Use an isolated PostgreSQL database. Set DATABASE_URL, LEDGER_POLICY to an absolute path to examples/integration.json, BASELINE_MS to a positive value, and LEDGER_KEYS to a private JSON mapping from ci:runner and reviewer:alice to distinct random secrets of at least 24 characters. Pass each key as a bearer token. Use TLS outside loopback.

```sh
python -m pip install '.[api]'
python api.py
uvicorn api:app --host 127.0.0.1
```

Open /docs for the request schemas. POST /decisions with subject, reports as an array of XML strings, and metrics. A reviewer can GET /history or POST /decisions/{id}/review with approve and reason. Run bash postgres-test.sh to exercise these paths in a disposable Docker database.

### Rollout and recovery

Run in advisory mode for two cycles. Investigate mismatches and include a known regression in every rehearsal. Block deployments on missing evidence or service failure. During an outage keep the last deployed version. Restore the protected policy and evidence snapshots before replay. The database stores hashes, so archive the original XML, policy, commit reference and metrics alongside the CI artifact. Back up PostgreSQL separately. The API assumes a trusted CI producer. Hashes do not authenticate reports and the database is mutable by its administrator.

### Incident exercise

The original parser silently interpreted an unfamiliar retry element as success. Reproduce the defect with a required testcase containing only a flakyFailure. The new normalizer expands it to failure followed by pass. Without an exception that history blocks. A rerunFailure stays failed. Unknown outcomes raise a validation error. Re-run test_gate.EvidenceTests and the targeted mutation suite after extending the accepted dialects.
