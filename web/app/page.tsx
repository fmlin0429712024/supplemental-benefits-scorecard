import { loadReport } from "@/lib/report";
import Scorecard from "./scorecard";

export const dynamic = "force-dynamic"; // read the newest report on every request

export default async function Page() {
  const report = await loadReport();
  return <Scorecard report={report} />;
}
