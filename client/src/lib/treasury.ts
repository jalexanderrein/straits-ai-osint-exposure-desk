import raw from "@/data/treasury.json";
import { GTEK } from "@/lib/data";
const { D } = GTEK;

export type Lens = "POL" | "ECO" | "TEC" | "ENV";
export type Tier = "assessed" | "screened" | "open";
export type Row = { t: string; n1: string; w: number; tol: number; tier: Tier; sev: Record<Lens, [number, number]>; dir: string; n?: number; group?: boolean; cur?: string };
export type Fund = { id: string; name: string; issuer: string; asof: string; src: string; url: string | null; count: number; coverage: Record<Tier, number>; counts: Record<Tier, number>; rows: Row[]; uploaded?: boolean };

export const T = raw as any;
export const COEF: Record<Lens, number> = T.coef;
export const LENSES: Lens[] = ["TEC", "POL", "ECO", "ENV"];
export const FUNDS: Fund[] = T.funds;
export const SHARED: { t: string; name: string; funds: [string, number][]; dir: string; status: string }[] = T.shared;
export const MAX_FUNDS = 10;

/* Shocks the GTEK agent run assessed. Each maps to the PESTEL lens rows the agents scored, so toggling a shock
   zeroes those lens severities, the same method as the run's "No sanctions" sensitivity case. */
export type Shock = { id: string; label: string; short: string; lenses: Lens[]; effects: string[]; assessed: true; color: string };
export const SHOCKS: Shock[] = [
  { id: "chip", label: "Taiwan chip cutoff for 5 years, Taiwan sites lost", short: "Taiwan chip cutoff", lenses: ["TEC", "ENV"], effects: ["E-TEC-SUPPLY", "E-TEC-REBUILD", "E-ENV-ASSET"], assessed: true, color: "#7aa2f7" },
  { id: "sanc", label: "Western sanctions on China and Chinese countersanctions", short: "China sanctions", lenses: ["POL"], effects: ["E-POL-SANCTION"], assessed: true, color: "#f07167" },
  { id: "rec", label: "War-driven global recession and chip-price swings", short: "Recession, chip prices", lenses: ["ECO"], effects: ["E-ECO-DEMAND", "E-ECO-PRICE"], assessed: true, color: "#f4b860" },
];
export type Queued = { id: string; label: string; lens: string };
export const SUGGESTED: { label: string; lens: string }[] = [
  { label: "Cyberattack on a payment or clearing utility", lens: "TEC" },
  { label: "Treasury market liquidity squeeze", lens: "ECO" },
  { label: "Shipping disruption through the South China Sea", lens: "ECO" },
];

export const grade = (x: number) => (x < 15 ? "light" : x < 40 ? "moderate" : "heavy");
export type Result = { lo: number; hi: number; K: number; U: number; nav: number; by: Record<string, [number, number]>; floorFrom: Record<Tier, number> };

/* Same arithmetic as gtek_run/sensitivity.py: lens coefficient x severity / 3 x weight, with a per-row rounding allowance. */
export function rowPts(r: Row, active: Set<Lens>) {
  let lo = 0, hi = 0;
  for (const k of LENSES) if (active.has(k)) { lo += COEF[k] * r.sev[k][0]; hi += COEF[k] * r.sev[k][1]; }
  return [Math.max(r.w - r.tol, 0) * lo / 3, (r.w + r.tol) * hi / 3] as [number, number];
}
export function activeLenses(on: Record<string, boolean>) {
  const s = new Set<Lens>();
  SHOCKS.forEach((sh) => on[sh.id] && sh.lenses.forEach((l) => s.add(l)));
  return s;
}
export function calc(f: Fund, on: Record<string, boolean>): Result {
  const act = activeLenses(on);
  let lo = 0, hi = 0, K = 0, U = 0, nav = 0;
  const by: Record<string, [number, number]> = {}; SHOCKS.forEach((s) => (by[s.id] = [0, 0]));
  const floorFrom: Record<Tier, number> = { assessed: 0, screened: 0, open: 0 };
  for (const r of f.rows) {
    const [a, b] = rowPts(r, act); lo += a; hi += b; floorFrom[r.tier] += a;
    SHOCKS.forEach((s) => { if (!on[s.id]) return; const [x, y] = rowPts(r, new Set(s.lenses)); by[s.id][0] += x; by[s.id][1] += y; });
    const sev = LENSES.filter((k) => act.has(k)).map((k) => r.sev[k]);
    if (sev.some((v) => v[0] >= 2)) { K += r.n ?? 1; nav += Math.max(r.w - r.tol, 0); }
    else if (sev.some((v) => v[1] >= 2)) U += r.n ?? 1;
  }
  return { lo, hi: Math.min(hi, 100), K, U, nav, by, floorFrom };
}
export const ALL_ON = { chip: true, sanc: true, rec: true };
export const combos = SHOCKS.reduce<Record<string, boolean>[]>((acc, s) => acc.flatMap((c) => [{ ...c, [s.id]: true }, { ...c, [s.id]: false }]), [{}]);
export const comboLabel = (c: Record<string, boolean>) => SHOCKS.filter((s) => c[s.id]).map((s) => s.short).join(" + ") || "No shocks";

/* ---------- tradecraft (ICD 203 vocabulary; mapping rules are the desk's, stated in the UI) ---------- */
export function confidence(f: Fund, r: Result): { level: "high" | "moderate" | "low"; why: string } {
  const a = f.coverage.assessed, s = f.coverage.screened, unresShare = r.U / Math.max(f.count, 1);
  if (a >= 90 && unresShare < 0.25) return { level: "high", why: `${a.toFixed(0)}% of net assets agent-assessed and under a quarter of stocks unresolved.` };
  if (a >= 50) return { level: "moderate", why: `${a.toFixed(0)}% of net assets agent-assessed with dated sources, but ${(unresShare * 100).toFixed(0)}% of stocks remain unresolved.` };
  if (a + s >= 80) return { level: "moderate", why: `${(a + s).toFixed(0)}% of net assets covered, mostly by the listing-market screening rule rather than issuer-level evidence.` };
  return { level: "low", why: `Only ${(a + s).toFixed(1)}% of net assets are assessed or screened; ${f.coverage.open.toFixed(1)}% has not been assessed yet.` };
}
export function judgment(f: Fund, r: Result) {
  const mostlyScreened = r.floorFrom.screened > r.floorFrom.assessed;
  const term = mostlyScreened ? "likely" : "very likely";
  if (r.lo >= 40) return { text: `${f.id} is ${term} heavily exposed under the selected shocks.`, term, narrowed: true };
  if (r.lo >= 15) return { text: `${f.id} is ${term} at least moderately exposed under the selected shocks.`, term, narrowed: true };
  if (r.hi < 15) return { text: `${f.id} is ${term} only lightly exposed under the selected shocks.`, term, narrowed: true };
  if (r.hi < 40) return { text: `${f.id} is ${term} no more than moderately exposed under the selected shocks.`, term, narrowed: true };
  return { text: `${f.id}'s exposure cannot yet be narrowed: the evidence supports anything from light to heavy.`, term: null, narrowed: false };
}
export const ICD_SCALE = [
  ["almost no chance", "01–05%"], ["very unlikely", "05–20%"], ["unlikely", "20–45%"], ["roughly even chance", "45–55%"],
  ["likely", "55–80%"], ["very likely", "80–95%"], ["almost certain(ly)", "95–99%"],
];
export const HYP = [
  { id: "H1", label: "Light (under 15)", lo: 0, hi: 15 },
  { id: "H2", label: "Moderate (15–40)", lo: 15, hi: 40 },
  { id: "H3", label: "Heavy (40 and over)", lo: 40, hi: 101 },
];
/* ACH: each evidence item is Consistent / Inconsistent with each grade hypothesis. */
export function ach(f: Fund, r: Result, on: Record<string, boolean>) {
  const ev: { e: string; cells: ("C" | "I" | "N")[] }[] = [];
  ev.push({ e: `Floor ${r.lo.toFixed(1)} pts from confirmed severities`, cells: HYP.map((h) => (r.lo >= h.hi ? "I" : "C")) });
  ev.push({ e: `Ceiling ${r.hi.toFixed(1)} pts if every open call goes against the fund`, cells: HYP.map((h) => (r.hi < h.lo ? "I" : "C")) });
  SHOCKS.filter((s) => on[s.id]).forEach((s) => ev.push({ e: `${s.short} alone: floor ${r.by[s.id][0].toFixed(1)}`, cells: HYP.map((h) => (r.by[s.id][0] >= h.hi ? "I" : "C")) }));
  ev.push({ e: `${f.coverage.open.toFixed(1)}% of net assets not yet assessed`, cells: HYP.map(() => "N") });
  const inc = HYP.map((_, i) => ev.filter((x) => x.cells[i] === "I").length);
  const min = Math.min(...inc);
  return { ev, inc, survivors: HYP.filter((_, i) => inc[i] === min).map((h) => h.label) };
}
/* Premortem: the open holdings whose unknown calls could move the floor most. */
export function swings(funds: Fund[], on: Record<string, boolean>, n = 5) {
  const act = activeLenses(on);
  const out: { fund: string; name: string; w: number; swing: number; tier: Tier }[] = [];
  funds.forEach((f) => f.rows.forEach((r) => { if (r.group || r.tier === "assessed") return; const [a, b] = rowPts(r, act); out.push({ fund: f.id, name: r.n1, w: r.w, swing: b - a, tier: r.tier }); }));
  return out.sort((a, b) => b.swing - a.swing).slice(0, n);
}
export const assumptions = [
  ...(D.scenario.assumptions as { kind: string; text: string }[]).map((a) => ({ ...a, origin: "GTEK run" })),
  { kind: "method", origin: "Treasury desk method", text: "Each shock maps to the PESTEL lens rows the agents scored; switching a shock off sets those severities to zero without reweighting the other lenses." },
  { kind: "method", origin: "Treasury desk method", text: "Holdings that also sit in GTEK reuse GTEK's agent-assessed severities, matched by ticker." },
  { kind: "method", origin: "Treasury desk method", text: "Taiwan-listed holdings not assessed by the agents get Environmental 2–3; mainland-listed get Political 3; Hong Kong-listed get Political 2–3. All other lenses stay open at 0–3." },
  { kind: "method", origin: "Treasury desk method", text: "Exposure is in index points per fund. Fund size is not used, so the system view ranks funds, not dollars at risk." },
];

/* ---------- CSV holdings upload (parsed in the browser, never sent anywhere) ---------- */
const G: Record<string, Row> = Object.fromEntries((FUNDS[0].rows as Row[]).map((r) => [r.t, r]));
export function parseHoldings(text: string, id: string, rules = T.rules): Fund | string {
  const lines = text.split(/\r?\n/).filter((l) => l.trim());
  const split = (l: string) => (l.match(/("([^"]|"")*"|[^,\t;]+|(?<=[,\t;])(?=[,\t;]|$))/g) || []).map((c) => c.replace(/^"|"$/g, "").replace(/""/g, '"').trim());
  const hi = lines.findIndex((l) => /weight/i.test(l) && /(ticker|symbol|name)/i.test(l));
  if (hi < 0) return "Couldn't find a header row with Name or Ticker and Weight columns.";
  const h = split(lines[hi]).map((x) => x.toLowerCase());
  const ix = (re: RegExp) => h.findIndex((x) => re.test(x));
  const cN = ix(/name|issuer|security|description/), cT = ix(/ticker|symbol/), cW = ix(/weight|% ?of ?(net|fund)/), cC = ix(/currency|ccy/);
  if (cW < 0 || (cN < 0 && cT < 0)) return "Needs a Weight column and a Name or Ticker column.";
  let rows: Row[] = [];
  for (const l of lines.slice(hi + 1)) {
    const c = split(l); const w = parseFloat((c[cW] || "").replace(/[%,]/g, ""));
    if (!isFinite(w) || w <= 0) continue;
    const t = cT >= 0 ? (c[cT] || "").toUpperCase() : ""; const name = cN >= 0 ? c[cN] : t; const cur = cC >= 0 ? (c[cC] || "").toUpperCase() : "";
    if (G[t]) rows.push({ ...G[t], n1: name, w, tol: 0.005, cur });
    else if (rules[cur]) rows.push({ t, n1: name, w, tol: 0.005, tier: "screened", sev: rules[cur], dir: "downside", cur });
    else rows.push({ t, n1: name, w, tol: 0.005, tier: "open", sev: { POL: [0, 3], ECO: [0, 3], TEC: [0, 3], ENV: [0, 3] }, dir: "undetermined", cur });
  }
  if (!rows.length) return "No rows with a positive weight were found.";
  const sum = rows.reduce((a, r) => a + r.w, 0);
  if (sum <= 1.5) rows = rows.map((r) => ({ ...r, w: r.w * 100 }));
  const cov = { assessed: 0, screened: 0, open: 0 } as Record<Tier, number>; const cnt = { assessed: 0, screened: 0, open: 0 } as Record<Tier, number>;
  rows.forEach((r) => { cov[r.tier] += r.w; cnt[r.tier]++; });
  return { id, name: `${id} (uploaded holdings)`, issuer: "Uploaded by analyst", asof: "as uploaded", src: "Analyst upload, parsed in this browser", url: null, count: rows.length, coverage: cov, counts: cnt, rows, uploaded: true };
}
