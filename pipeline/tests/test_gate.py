"""The readiness gate: run once, only when every source has delivered."""
import threading

import pytest
import yaml

from scorecard.gate.core import on_marker, overdue, parse_marker_key
from scorecard.sources import SOURCES
from scorecard.synth import generate
from scorecard.worker.storage import LocalStorage

SYSTEMS = sorted(SOURCES)
SET = "w01"


def marker(system):
    return f"raw/{SET}/{system}/_SUCCESS"


@pytest.fixture
def store(tmp_path):
    s = LocalStorage(tmp_path)
    generate(s, SET, members_per_market=10, systems=[])  # files land, nobody has signalled yet
    return s


def signal(store, system):
    store.write_text(marker(system), yaml.safe_dump({
        "system": system, "data_kind": "synthetic", "period_start": "2026-11-23",
        "period_end": "2026-11-29", "files": {"x.csv": {"rows": 0}}}))
    return on_marker(store, marker(system))


def test_partial_markers_wait_last_one_runs(store):
    for s in SYSTEMS[:-1]:
        d = signal(store, s)
        assert d.action == "wait" and d.missing
    d = signal(store, SYSTEMS[-1])
    assert d.action == "run" and not d.missing
    assert store.exists(f"raw/{SET}/manifest.yaml")


def test_repeated_marker_does_not_run_twice(store):
    for s in SYSTEMS:
        signal(store, s)
    assert on_marker(store, marker(SYSTEMS[0])).action == "already-claimed"


def test_concurrent_events_claim_exactly_once(store):
    for s in SYSTEMS:
        store.write_text(marker(s), yaml.safe_dump({"data_kind": "synthetic", "period_start": "2026-11-23",
                                                    "period_end": "2026-11-29", "files": {}}))
    results = []
    threads = [threading.Thread(target=lambda s=s: results.append(on_marker(store, marker(s)).action))
               for s in SYSTEMS * 4]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert results.count("run") == 1


def test_non_marker_objects_are_ignored(store):
    assert on_marker(store, f"raw/{SET}/rewards/rewards_earned.csv").action == "ignored"
    assert parse_marker_key("presentation/latest/report.json") is None


def test_manifest_built_from_markers(store):
    for s in SYSTEMS:
        signal(store, s)
    m = yaml.safe_load(store.read_text(f"raw/{SET}/manifest.yaml"))
    assert m["data_kind"] == "synthetic" and len(m["files"]) == len(SYSTEMS)


def test_overdue_names_missing_sources(store):
    signal(store, SYSTEMS[0])
    assert overdue(store) == {SET: SYSTEMS[1:]}
    for s in SYSTEMS[1:]:
        signal(store, s)
    assert overdue(store) == {}


def test_gate_names_the_claimed_set_for_the_job():
    # Bug #11: the job ran "latest" (alphabetical last), not the set the gate claimed.
    from scorecard.gate.server import run_request
    env = run_request("smoke-20261220")["overrides"]["containerOverrides"][0]["env"]
    assert {"name": "DELIVERY_SET", "value": "smoke-20261220"} in env
