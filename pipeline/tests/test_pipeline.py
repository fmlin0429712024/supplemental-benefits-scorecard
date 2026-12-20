import json

import pytest

from scorecard.gate.core import on_marker
from scorecard.pipeline import build_report, run, validate
from scorecard.stages.audit import AuditFailed
from scorecard.synth import generate
from scorecard.worker.storage import LocalStorage, from_env


@pytest.fixture
def store(tmp_path):
    s = LocalStorage(tmp_path)
    generate(s, "test-set", members_per_market=50)
    on_marker(s, "raw/test-set/eligibility/_SUCCESS")  # all five landed -> gate writes manifest
    return s


def _v(report, mid, market="ALL"):
    return [r for r in report["values"] if r["metric_id"] == mid and r["market"] == market]


def test_end_to_end_writes_valid_report(store):
    key = run(store, "latest")
    report = json.loads(store.read_text(key))
    validate(report)
    assert report["run"]["data_kind"] == "synthetic"
    assert json.loads(store.read_text("presentation/latest/report.json")) == report
    html = store.read_text("presentation/test-set/report.html")
    assert '<script id="report"' in html and "__REPORT_JSON__" not in html


def test_staging_keeps_traceable_json_without_raw_ids(store):
    build_report(store, "test-set")
    keys = store.list("staging/test-set")
    assert "staging/test-set/card_processor/transactions.json" in keys
    assert "staging/test-set/conformed/transactions.json" in keys
    assert all("MAZ0" not in store.read_text(k) for k in keys)


def test_no_raw_member_ids_in_report(store):
    body = json.dumps(build_report(store, "test-set"))
    assert '"member_id"' not in body and "MAZ0" not in body


def test_utilization_is_spent_over_issued(store):
    r = build_report(store, "test-set")
    for issued, spent, util in zip(_v(r, "USE-01"), _v(r, "USE-02"), _v(r, "USE-03")):
        if issued["value"]:
            assert util["value"] == round(spent["value"] / issued["value"], 4)
        else:
            assert util["value"] is None and util["reason"]


def test_national_equals_sum_of_markets(store):
    r = build_report(store, "test-set")
    assert len(r["filters"]["periods"]) == 1
    for p in r["filters"]["periods"]:
        nat = next(x["value"] for x in _v(r, "USE-02") if x["period"] == p)
        parts = sum(x["value"] for x in r["values"]
                    if x["metric_id"] == "USE-02" and x["period"] == p and x["market"] != "ALL")
        assert nat == pytest.approx(parts)


def test_unavailable_metrics_are_null_with_reason(store):
    r = build_report(store, "test-set")
    for x in _v(r, "EARN-01"):
        assert x["value"] is None and x["reason"]


def test_blocking_audit_stops_run(store):
    txt = store.read_text("raw/test-set/card_processor/transactions.csv")
    store.write_text("raw/test-set/card_processor/transactions.csv", txt + txt.splitlines()[1] + "\n")
    with pytest.raises(AuditFailed):
        build_report(store, "test-set")


def test_storage_switches_on_data_root(tmp_path):
    assert isinstance(from_env(str(tmp_path)), LocalStorage)


def test_storage_blocks_path_escape(tmp_path):
    with pytest.raises(ValueError):
        LocalStorage(tmp_path).write_text("../x", "no")
