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


def test_report_shows_four_cards_twelve_kpis_eight_weeks(store):
    r = build_report(store, "test-set")
    assert [d["id"] for d in r["domains"]] == ["reach", "earn", "use", "service"]
    assert len(r["metrics"]) == 12 and all(not m.get("helper") for m in r["metrics"])
    assert len([m for m in r["metrics"] if m["domain"] != "service"]) == 9   # the original nine are unchanged
    assert len(r["filters"]["periods"]) == 8
    assert all(v["value"] is not None for v in r["values"] if v["market"] == "ALL")


def test_rates_divide_by_the_previous_funnel_step(store):
    r = build_report(store, "test-set")
    for el, earners, rate in zip(_v(r, "REACH-01"), _v(r, "EARN-01"), _v(r, "EARN-02")):
        assert rate["value"] == round(earners["value"] / el["value"], 4)


def test_funnel_never_widens(store):
    r = build_report(store, "test-set")
    for el, issued in zip(_v(r, "REACH-01"), _v(r, "REACH-02")):
        assert issued["value"] <= el["value"]
    for x in _v(r, "REACH-03") + _v(r, "USE-02") + _v(r, "USE-03"):
        assert 0 <= x["value"] <= 1


def test_national_equals_sum_of_markets(store):
    r = build_report(store, "test-set")
    for mid in ("REACH-01", "EARN-03", "USE-01"):
        for p in r["filters"]["periods"]:
            nat = next(x["value"] for x in _v(r, mid) if x["period"] == p)
            parts = sum(x["value"] for x in r["values"]
                        if x["metric_id"] == mid and x["period"] == p and x["market"] != "ALL")
            assert nat == pytest.approx(parts)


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


def test_every_kpi_explains_its_logic(store):
    r = build_report(store, "test-set")
    m = {x["id"]: x for x in r["metrics"]}
    assert all(x["formula"] and x["rule"] for x in r["metrics"])
    assert m["EARN-02"]["formula"] == "Unique earners ÷ Eligible members"
    assert m["USE-01"]["formula"] == "sum of transactions.amount"


def test_every_kpi_names_its_source_systems(store):
    m = {x["id"]: x for x in build_report(store, "test-set")["metrics"]}
    assert m["EARN-01"]["systems"] == ["Rewards"]
    assert m["EARN-02"]["systems"] == ["Rewards", "Eligibility"]     # ratio inherits both inputs
    assert m["USE-02"]["systems"] == ["Card processor"]               # no duplicates
    assert all(x["systems"] for x in m.values())


def _drop_states(store, states):
    """A card vendor delivery that silently leaves out some states."""
    import csv, io
    base = "raw/test-set"
    members = list(csv.DictReader(io.StringIO(store.read_text(f"{base}/eligibility/members.csv"))))
    gone = {r["member_id"] for r in members if r["market"] in states}
    def rewrite(key, keep):
        rows = list(csv.DictReader(io.StringIO(store.read_text(key))))
        buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=list(rows[0])); w.writeheader()
        w.writerows([r for r in rows if keep(r)]); store.write_text(key, buf.getvalue())
        return sum(1 for r in rows if keep(r))
    cards = {r["card_id"] for r in csv.DictReader(io.StringIO(store.read_text(f"{base}/card_processor/card_accounts.csv")))
             if r["member_id"] in gone}
    counts = {"card_accounts.csv": rewrite(f"{base}/card_processor/card_accounts.csv", lambda r: r["member_id"] not in gone),
              "allowance_loads.csv": rewrite(f"{base}/card_processor/allowance_loads.csv", lambda r: r["card_id"] not in cards),
              "transactions.csv": rewrite(f"{base}/card_processor/transactions.csv", lambda r: r["card_id"] not in cards)}
    return counts


def test_contract_blocks_delivery_missing_states(store):
    # The Hello World of data quality: "we cover 5 states, why did only 3 arrive?"
    import yaml
    counts = _drop_states(store, {"IL", "TX"})
    m = yaml.safe_load(store.read_text("raw/test-set/manifest.yaml"))   # keep row counts honest
    for f, n in counts.items():
        m["files"][f"card_processor/{f}"]["rows"] = n
    store.write_text("raw/test-set/manifest.yaml", yaml.safe_dump(m))
    with pytest.raises(AuditFailed, match=r"Card processor: no card accounts for IL, TX \(expected 5 states, received 3\)"):
        build_report(store, "test-set")


def test_every_contract_promise_is_reported(store):
    r = build_report(store, "test-set")
    promises = [a for a in r["audits"] if a["check"].startswith("contract:")]
    assert len(promises) == 10 and all(a["passed"] and a["promise"] for a in promises)


def test_blocked_delivery_still_records_why(store):
    # Operations needs the evidence even when a run is blocked: audits.json is written before stopping.
    import json, yaml
    counts = _drop_states(store, {"IL", "TX"})
    m = yaml.safe_load(store.read_text("raw/test-set/manifest.yaml"))
    for f, n in counts.items():
        m["files"][f"card_processor/{f}"]["rows"] = n
    store.write_text("raw/test-set/manifest.yaml", yaml.safe_dump(m))
    with pytest.raises(AuditFailed):
        build_report(store, "test-set")
    audits = json.loads(store.read_text("staging/test-set/audits.json"))
    broken = [a for a in audits if not a["passed"]]
    assert [a["check"] for a in broken] == ["contract:card_processor:all-states"]
    assert not store.exists("presentation/test-set/report.json")


def test_contract_blocks_partial_latest_week(tmp_path):
    # UAT Q5: a delivery cut off mid-week must be blocked, not shown as a collapse in activity.
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "qa"))
    import faults
    s = LocalStorage(tmp_path)
    faults.inject(s, "cut-set", ["partial-week"])
    on_marker(s, "raw/cut-set/eligibility/_SUCCESS")
    with pytest.raises(AuditFailed, match="latest week is incomplete"):
        build_report(s, "cut-set")


def test_contract_blocks_rewards_resent_under_new_ids(store):
    # Q6: the vendor re-sent a file; same rewards, new IDs. Blocked at the door, not silently cleaned.
    import csv, io, yaml
    key = "raw/test-set/rewards/rewards_earned.csv"
    rows = list(csv.DictReader(io.StringIO(store.read_text(key))))
    resent = [{**r, "reward_id": "D" + r["reward_id"][1:]} for r in rows[:5]]
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows + resent)
    store.write_text(key, buf.getvalue())
    m = yaml.safe_load(store.read_text("raw/test-set/manifest.yaml"))
    m["files"]["rewards/rewards_earned.csv"]["rows"] = len(rows) + 5
    store.write_text("raw/test-set/manifest.yaml", yaml.safe_dump(m))
    with pytest.raises(AuditFailed, match=r"Rewards: 5 rewards earned repeat earlier ones under new IDs"):
        build_report(store, "test-set")


def test_member_service_card_is_provisional_and_explained(store):
    r = build_report(store, "test-set")
    ms = {m["id"]: m for m in r["metrics"] if m["domain"] == "service"}
    assert set(ms) == {"SERVICE-01", "SERVICE-02", "SERVICE-03"}
    assert all(m["status"] == "provisional" and m["rule"] and "Contact center" in m["systems"] for m in ms.values())
    assert ms["SERVICE-01"]["systems"] == ["Contact center", "Card processor", "Eligibility"]
    for a, b in zip(_v(r, "SERVICE-02"), _v(r, "SERVICE-03")):
        assert a["value"] + b["value"] == pytest.approx(1, abs=0.0002)


def test_member_service_illinois_example():
    # UAT scenario: IL has 2,000 cards and 50 calls (40 resolved, 10 transferred) -> 25 per 1,000, 80%, 20%.
    from scorecard.stages.compute import compute
    import yaml
    from scorecard.pipeline import POLICY
    row = lambda i, **k: {"period": "2026-W48", "market": "IL", "member_token": f"t{i}", **k}
    calls = [row(i, call_id=f"K{i}", outcome="resolved" if i < 40 else "transferred") for i in range(50)]
    facts = {k: [] for k in ("eligibility", "cards", "activated_cards", "loads", "transactions", "rewards", "earner_spenders")}
    facts.update(cards=[row(i) for i in range(2000)], calls=calls,
                 resolved_calls=calls[:40], transferred_calls=calls[40:])
    values = compute(yaml.safe_load(POLICY.read_text()), {"facts": facts, "markets": ["IL"], "periods": ["2026-W48"]})
    got = {(v["metric_id"], v["market"]): v for v in values}
    assert [got[(m, "IL")]["value"] for m in ("SERVICE-01", "SERVICE-02", "SERVICE-03")] == [25.0, 0.8, 0.2]
    assert got[("SERVICE-01", "ALL")]["value"] == 25.0


def test_service_rate_with_no_calls_shows_no_value_and_a_reason():
    # A zero denominator is never guessed: no value, plus the reason.
    from scorecard.stages.compute import compute
    import yaml as y
    from scorecard.pipeline import POLICY
    facts = {k: [] for k in ("eligibility", "cards", "activated_cards", "loads", "transactions", "rewards",
                             "earner_spenders", "calls", "resolved_calls", "transferred_calls")}
    values = compute(y.safe_load(POLICY.read_text()), {"facts": facts, "markets": ["IL"], "periods": ["2026-W48"]})
    v = next(x for x in values if x["metric_id"] == "SERVICE-02" and x["market"] == "IL")
    assert v["value"] is None and v["reason"]


def _qa_faults():
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "qa"))
    import faults
    return faults


def test_contract_blocks_calls_missing_for_some_states(tmp_path):
    s = LocalStorage(tmp_path)
    _qa_faults().inject(s, "cc-set", ["calls-missing-states"])
    on_marker(s, "raw/cc-set/eligibility/_SUCCESS")
    with pytest.raises(AuditFailed, match=r"Contact center: no calls for IL, TX \(expected 5 states, received 3\)"):
        build_report(s, "cc-set")


def test_contract_blocks_repeated_call_id(tmp_path):
    s = LocalStorage(tmp_path)
    _qa_faults().inject(s, "cc-set", ["repeated-call-id"])
    on_marker(s, "raw/cc-set/eligibility/_SUCCESS")
    with pytest.raises(AuditFailed, match=r"Contact center: 5 calls sent more than once"):
        build_report(s, "cc-set")


def test_contract_blocks_unagreed_reason_or_outcome(store):
    key = "raw/test-set/contact_center/calls.csv"
    store.write_text(key, store.read_text(key).replace(",resolved", ",solved", 1))
    with pytest.raises(AuditFailed, match="outcome 'solved'"):
        build_report(store, "test-set")
