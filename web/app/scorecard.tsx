"use client";
// Presents the report. Calculates nothing: every number comes from report.values.
import { useMemo, useState } from "react";
import type { Metric, Report, Value } from "@/lib/report";

function fmt(v: number | null, unit: Metric["unit"]) {
  if (v === null) return "—";
  if (unit === "usd") return v.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  if (unit === "ratio") return `${(v * 100).toFixed(1)}%`;
  return v.toLocaleString("en-US");
}

export default function Scorecard({ report, user }: { report: Report; user: { name: string; title: string } }) {
  const { filters, domains, metrics, values, run } = report;
  const [market, setMarket] = useState(filters.markets[0]);  // "ALL" for national roles, own state otherwise
  const [period, setPeriod] = useState(filters.periods.at(-1)!);
  const [logic, setLogic] = useState(false);
  const idx = useMemo(() => {
    const m = new Map<string, Value>();
    for (const v of values) m.set(`${v.metric_id}|${v.market}|${v.period}`, v);
    return m;
  }, [values]);
  const get = (id: string, mk = market, p = period) => idx.get(`${id}|${mk}|${p}`);
  const cols = filters.markets;  // only what this user may see

  return (
    <main>
      {run.data_kind !== "real" && (
        <div className="banner">{run.data_kind.toUpperCase()} DATA · not real member data · run {run.run_id}</div>
      )}
      <header className="top">
        <h1>{run.program} · Executive Scorecard</h1>
        <form method="post" action="/api/logout" className="who">
          <span>{user.name} · {user.title}</span><button type="submit">Sign out</button>
        </form>
      </header>

      <section className="controls">
        <label>State
          <select value={market} onChange={(e) => setMarket(e.target.value)}>
            {filters.markets.map((m) => <option key={m} value={m}>{m === "ALL" ? "National" : m}</option>)}
          </select>
        </label>
        <label>Week
          <select value={period} onChange={(e) => setPeriod(e.target.value)}>
            {filters.periods.map((p) => <option key={p}>{p}</option>)}
          </select>
        </label>
        <label className="off">Plan<select disabled><option>All</option></select></label>
        <label className="off">Group<select disabled><option>All</option></select></label>
        <label className="toggle"><input type="checkbox" checked={logic} onChange={(e) => setLogic(e.target.checked)} /> Show logic</label>
      </section>

      <section className="cards">
        {domains.map((d) => {
          const ms = metrics.filter((m) => m.domain === d.id);
          const head = ms.find((m) => m.headline) ?? ms[0];
          const v = head && get(head.id);
          return (
            <article key={d.id} className="card">
              <header><h2>{d.name}</h2><a href={`#${d.id}`}>Details</a></header>
              <p className="q">{d.question}</p>
              {head && <>
                <div className="big">{fmt(v?.value ?? null, head.unit)}</div>
                <div className="label">{head.name} <span className={`st ${head.status}`}>{head.status}</span></div>
                {v?.value === null && <div className="reason">{v.reason}</div>}
              </>}
            </article>
          );
        })}
      </section>

      {domains.map((d) => {
        const ms = metrics.filter((m) => m.domain === d.id);
        return (
          <section key={d.id} id={d.id} className="detail">
            <h2>{d.name}</h2>
            <table className="list">
              <thead><tr><th>KPI</th><th>{market === "ALL" ? "National" : market} · {period}</th><th>Status</th>{logic && <><th className="logic">How it is calculated</th><th className="logic">Source system(s)</th></>}</tr></thead>
              <tbody>
                {ms.map((m) => {
                  const v = get(m.id);
                  return (
                    <tr key={m.id}>
                      <td>{m.name}</td>
                      <td className="val">{fmt(v?.value ?? null, m.unit)}{v?.value === null && <div className="reason">{v.reason}</div>}</td>
                      <td><span className={`st ${m.status}`}>{m.status}</span></td>
                      {logic && <><td className="logic"><code>{m.formula}</code><div>{m.rule}</div></td><td className="logic">{m.systems.join(" + ")}</td></>}
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <table>
              <thead><tr><th>KPI · {period}</th>{cols.map((s) => <th key={s}>{s === "ALL" ? "National" : s}</th>)}</tr></thead>
              <tbody>
                {ms.map((m) => (
                  <tr key={m.id}>
                    <td title={m.rule}>{m.name}</td>
                    {cols.map((s) => <td key={s}>{fmt(get(m.id, s)?.value ?? null, m.unit)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
            <table>
              <thead><tr><th>KPI · {market === "ALL" ? "National" : market} · last {filters.periods.length} weeks</th>{filters.periods.map((p) => <th key={p}>{p.slice(5)}</th>)}</tr></thead>
              <tbody>
                {ms.map((m) => (
                  <tr key={m.id}>
                    <td title={m.rule}>{m.name}</td>
                    {filters.periods.map((p) => <td key={p}>{fmt(get(m.id, market, p)?.value ?? null, m.unit)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        );
      })}
      <footer>Every number traces to a source field and a written rule (turn on Show logic). “—” means not supported by data, with the reason shown.</footer>
    </main>
  );
}
