"""Run explicitly with pytest and hypothesis installed."""

from hypothesis import given
from hypothesis import strategies as st

from gate import check
from ledger import evaluate
from test_gate import CLEAN, CONFIG, METRICS, POLICY, TODAY, report


@given(st.integers(1, 1000), st.integers(0, 10000))
def test_error_budget_blocks(errors, latency):
    evidence = dict(METRICS, errors=errors, accepted=1000 - errors, p99_ms=latency)
    assert check(CONFIG, [CLEAN], evidence, TODAY)["decision"] == "BLOCK"


@given(
    st.lists(
        st.sampled_from(
            ["failure", "error", "skipped", "flakyFailure", "rerunFailure"]
        ),
        min_size=1,
        max_size=8,
    )
)
def test_clean_retry_cannot_erase_history(outcomes):
    attempts = [report(f"<{tag}/>") for tag in outcomes]
    assert evaluate(POLICY, attempts + [report("")], TODAY)["decision"] == "BLOCK"
