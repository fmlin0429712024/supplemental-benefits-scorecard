// The report contract (mirrors pipeline/contract/report.schema.json) and its loader.
import { readFile } from "node:fs/promises";
import path from "node:path";

export type Status = "confirmed" | "provisional" | "unavailable";
export type Unit = "usd" | "count" | "ratio";
export interface Domain { id: string; name: string; question: string }
export interface Metric { id: string; domain: string; name: string; unit: Unit; status: Status; rule: string; formula: string; systems: string[]; headline?: boolean }
export interface Value { metric_id: string; market: string; period: string; value: number | null; reason: string | null }
export interface Report {
  contract_version: "1";
  run: { run_id: string; program: string; data_kind: "synthetic" | "mixed" | "real"; delivery_set: string; env: string; generated_at: string };
  filters: { markets: string[]; periods: string[] };
  domains: Domain[];
  metrics: Metric[];
  values: Value[];
  audits: { check: string; level: string; passed: boolean; detail: string }[];
}

const KEY = "presentation/latest/report.json";

// DATA_ROOT: local folder (default ../data) or gs://bucket — same switch as the pipeline.
export async function loadReport(): Promise<Report> {
  const root = process.env.DATA_ROOT ?? path.join(process.cwd(), "..", "data");
  let text: string;
  if (root.startsWith("gs://")) {
    const { Storage } = await import("@google-cloud/storage");
    const [bucket, ...prefix] = root.slice(5).split("/");
    const key = [...prefix.filter(Boolean), KEY].join("/");
    const [buf] = await new Storage().bucket(bucket).file(key).download();
    text = buf.toString("utf-8");
  } else {
    text = await readFile(path.join(root, KEY), "utf-8");
  }
  const report = JSON.parse(text) as Report;
  if (report.contract_version !== "1") throw new Error(`unsupported contract ${report.contract_version}`);
  return report;
}
