# Metrics

The business logic. Defined here, implemented in one file: `pipeline/policy/metrics.yaml`.

## The story — one funnel

```
Eligible ──► Reach (card issued, activated) ──► Earn (rewards) ──► Use (dollars spent)
```

An executive reads left to right and sees **where members drop out**.
Three cards, three KPIs each. Every rate uses the step before it as its denominator.

## Scope (v0.3)

| Decision | Choice | Why |
|---|---|---|
| Audience | Executives only | It is an executive scorecard |
| Cards | Reach · Earn · Use | One cohesive funnel; the rest added no story |
| Sources | eligibility · card_processor · rewards | Only what the nine KPIs need |
| Filters | Week · State (incl. "National") | State is also the RBAC hook in v0.4 |
| History | 8 weeks | Enough to see a trend |
| Plan · Group | Shown greyed in the UI, not in data | Signals the next dimension; costs nothing |

Dropped: Care Gaps, Integrated, and the two original call-center sources. A small **Member service** card was added back (see below) from one new source, `contact_center`.

## The nine KPIs

| ID | Card | KPI | Formula | Source |
|---|---|---|---|---|
| REACH-01 | Reach | Eligible members | distinct members eligible on any day of the week | eligibility.members |
| REACH-02 | Reach | Cards issued | distinct eligible members with a card issued on or before week end | card_processor.card_accounts |
| REACH-03 | Reach | Activation rate | cards activated ÷ REACH-02 | card_processor.card_accounts |
| EARN-01 | Earn | Unique earners | distinct members with a reward earned in the week | rewards.rewards_earned |
| EARN-02 | Earn | Earner rate | EARN-01 ÷ REACH-01 | rewards · eligibility |
| EARN-03 | Earn | Rewards earned ($) | sum of reward amount in the week | rewards.rewards_earned |
| USE-01 | Use | Dollars spent | sum of transaction amount in the week | card_processor.transactions |
| USE-02 | Use | Utilization rate | USE-01 ÷ dollars loaded in the week | card_processor.transactions · allowance_loads |
| USE-03 | Use | Spender rate of earners | members who earned **and** spent ÷ EARN-01 | card_processor · rewards |

## Member service card (provisional)

One extra card, from the contact center's weekly call extract (`contact_center.calls`, one row per call). All three KPIs are **provisional** until the business signs off. The notes asked for counts of resolved and transferred calls; rates are shown as proposed in issue #58.

| ID | KPI | Formula | Source |
|---|---|---|---|
| SERVICE-01 | Card calls per 1,000 cardholders | card calls in the week ÷ cards issued (REACH-02) × 1,000 | contact_center · card_processor · eligibility |
| SERVICE-02 | First-call resolution rate | calls resolved ÷ card calls in the week | contact_center.calls |
| SERVICE-03 | Transfer rate | calls transferred ÷ card calls in the week | contact_center.calls |

A zero denominator shows no value and a reason. The 8-week history is available like every other card.

All KPIs are filtered by **week** and **state** (member's enrolled market).
"National" = all states.

## One KPI = one entry

```yaml
- id: USE-02
  card: use
  name: Utilization rate
  unit: ratio            # usd | count | ratio
  op: ratio              # sum | count_distinct | ratio
  numerator: USE-01
  denominator: dollars_loaded
  rule: Dollars spent / dollars loaded in the week.
  status: confirmed      # confirmed | provisional | unavailable
```

## Status

| Status | Shown | Meaning |
|---|---|---|
| confirmed | value | rule agreed, source solid |
| provisional | value + label | computed, rule not yet signed off |
| unavailable | "—" + reason | no source or rule yet — never a guess |

## Rules of the game

- Every value carries its rule text and source fields.
- Ratio with zero denominator → `null` + reason.
- Changing a rule = PR to `metrics.yaml`; tests run on it.
- A rate's denominator is always the previous step of the funnel.

Implemented in `metrics.yaml` (v2). Ratio inputs that aren't KPIs (cards activated, dollars loaded, earners who spent) are `helper: true`: computed, not shown.
