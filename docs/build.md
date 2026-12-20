# Build

Raw files in, governed report out. Runs on a laptop; the cloud changes nothing here.

## The problem

| System | Knows | Can't answer alone |
|---|---|---|
| Eligibility | who, where, which plan | did eligible members use the card? |
| Card processor | cards, loads, purchases | what share of *eligible* members spent? |
| Card service desk | card-vendor calls | was the call resolved or bounced? |
| Rewards | rewards for healthy activities | did rewards drive card use? |
| Contact center | health-plan calls | is service good overall? |

Join key: **member × market × week**.

## Code · Config · Data

```mermaid
flowchart TB
  subgraph Code["CODE — how (pull request)"]
    S["src/scorecard/ stages · worker · storage"]
  end
  subgraph Config["CONFIG — what (pull request)"]
    SRC["sources/*.yaml"]
    POL["policy/metrics.yaml"]
    CON["contract/report.schema.json"]
  end
  subgraph Data["DATA — this week (never in git)"]
    RAW["raw/"] --> STG["staging/"] --> PRE["presentation/"]
  end
  Code -- reads --> Config
  Code -- reads/writes --> Data
```

| | Lives in | Change by |
|---|---|---|
| Code | `pipeline/src/` | PR |
| Source schemas | `pipeline/sources/<system>.yaml` | PR — new column = YAML edit |
| Metric rules | `pipeline/policy/metrics.yaml` | PR — new KPI = YAML edit |
| Output contract | `pipeline/contract/report.schema.json` | PR, versioned |
| Data | `data/` locally, bucket in cloud | never committed |

`DATA_ROOT=./data` or `gs://bucket` — the only switch between laptop and cloud.

## Data layers

```mermaid
flowchart LR
  subgraph raw["raw/&lt;set&gt;/"]
    direction TB
    r1["eligibility/"]
    r2["card_processor/"]
    r3["card_service_desk/"]
    r4["rewards/"]
    r5["contact_center/"]
    r6["manifest.yaml"]
  end
  subgraph staging["staging/&lt;set&gt;/"]
    direction TB
    s1["&lt;system&gt;/*.json — typed, tokenized"]
    s2["conformed/*.json — member · market · week"]
    s3["audits.json"]
  end
  subgraph presentation["presentation/&lt;set&gt;/"]
    direction TB
    p1["report.json"]
    p2["report.html"]
  end
  raw --> staging --> presentation -. copy .-> L["presentation/latest/"]
```

| Layer | What | Why |
|---|---|---|
| raw | files as delivered, 1 folder per system, a `_SUCCESS` marker each; manifest + claim written by the gate | untouched record |
| staging | JSON per table → conformed model → audits | trace any number back to a row |
| presentation | `report.json` + `report.html` | what people read |

- Same set name in all three layers (`synthetic-2026-W48`) = one line from raw to report.
- `latest/` = newest week; web reads it. Older weeks stay as history.

## Readiness gate — run once, only when every source has delivered

```mermaid
flowchart LR
  S1["source lands files"] --> M["raw/&lt;set&gt;/&lt;system&gt;/_SUCCESS"]
  M --> G{"gate: all 5 markers?"}
  G -- no --> W["wait"]
  G -- yes --> MF["write manifest.yaml<br/>from the markers"] --> C{"create _CLAIMED<br/>only if absent"}
  C -- won --> R["start pipeline"]
  C -- lost --> N["already claimed: no-op"]
```

| Rule | How |
|---|---|
| no partial runs | gate starts nothing until every expected system has a marker |
| exactly once | `_CLAIMED` is created with an atomic *create-if-absent*; duplicates and races lose |
| manifest = sum of markers | each marker lists its files and row counts; the gate assembles them |
| late sets are visible | deadline check lists every unclaimed set and its missing systems |

Locally: `make all` = synth (files + markers) → `python -m scorecard.gate --run`.
In the cloud the same `on_marker()` runs on bucket events — see [Run](run.md).

## Pipeline

```mermaid
flowchart LR
  A["1 Ingest"] --> B["2 Tokenize"] --> C{"3 Audit"}
  C -- fail --> X["stop"]
  C -- pass --> D["4 Conform"] --> E["5 Compute"] --> F["Validate"] --> G["write JSON + HTML"]
```

| # | Stage | Does | Fails when |
|---|---|---|---|
| 1 | Ingest | CSV/JSONL → typed records, per `sources/` | column missing |
| 2 | Tokenize | member ID → salted hash | — |
| 3 | Audit | row counts, unique keys, card→member joins, date window | blocking check fails → **no report** |
| 4 | Conform | every fact → member · market · week | — |
| 5 | Compute | sum / distinct count / ratio, per `policy/` | — (no source → `null` + reason) |
| — | Validate | report vs JSON Schema | contract broken |

Rules: no estimates. No data → "—" + reason. No report beats a wrong report.

## Contract: `report.json`

| Key | Holds |
|---|---|
| `run` | run ID, program, data kind, set, env |
| `filters` | markets (`ALL` = national), weeks |
| `domains`, `metrics` | names, units, status, rule text |
| `values` | metric × market × week → value or reason |
| `audits` | every check + result |

Web reads only this. **Web calculates nothing.** Hover a KPI → its rule.

## Two containers

| Container | Contents | Runs as | Access |
|---|---|---|---|
| pipeline | stages + worker + config | job: run, write, exit | read/write data |
| web | Next.js | service: always on | read only |

Worker = pipeline entrypoint: read env → pick storage → run → exit non-zero on failure.

## Tests — `make test`

| Promise | Guarded by |
|---|---|
| valid report + HTML every run | `test_end_to_end_writes_valid_report` |
| four markers wait, fifth runs; repeats and races run once | `test_gate.py` |
| no raw member IDs anywhere | `test_no_raw_member_ids_in_report`, `test_staging_…` |
| ratio = numerator ÷ denominator, else null + reason | `test_utilization_is_spent_over_issued` |
| national = Σ markets | `test_national_equals_sum_of_markets` |
| no invented numbers | `test_unavailable_metrics_are_null_with_reason` |
| bad data stops the run | `test_blocking_audit_stops_run` |
| storage switch is safe | `test_storage_*` |

## Commands

```bash
make all    # generate synthetic week + run pipeline
make test
make web    # localhost:3000
open data/presentation/latest/report.html
```
