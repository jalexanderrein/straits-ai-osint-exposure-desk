import gtekRaw from "@/data/gtek.json";
import qqqRaw from "@/data/qqq.json";

export type Call = { effect_id: string; applies: string; signed_direction: string; severity_or_null: number | null; confidence: string; rationale: string; source_ids: string[] };
export type Holding = { id: string; name: string; ticker: string; w: number; status: "confirmed" | "unresolved" | "below"; dir: "downside" | "mixed" | "upside" | null; sev: { low: number; high: number }; mech: string; eff: string[]; src: string[]; qual: string | null; pts: [number, number]; calls: Call[] };
export type Source = { title: string; publisher: string; locator: string | null; available_on: string | null; passage_locator: string | null };

const NAMES: Record<string, string> = {
  "ACCTON TECHNOLOGY CORP": "Accton Technology", "AIXTRON SE": "Aixtron", "ASE TECHNOLOGY HOLDING CO LTD": "ASE Technology",
  "BIZLINK HOLDING INC.": "BizLink", "CHROMA ATE INC.": "Chroma ATE", "DELTA ELECTRONICS, INC.": "Delta Electronics",
  "ELITE MATERIAL CO., LTD.": "Elite Material", "JENTECH PRECISION INDUSTRIAL CO., LTD.": "Jentech Precision",
  "MEDIATEK INC.": "MediaTek", "UNIMICRON TECHNOLOGY CORP": "Unimicron", "Amphenol Corp": "Amphenol",
  "Cadence Design Systems": "Cadence Design", "Hubei Dinglong Co Ltd": "Hubei Dinglong", "Daifuku Co Ltd": "Daifuku",
  "Monolithic Power Systems": "Monolithic Power", "Eternal Limited (formerly Zomato)": "Eternal (Zomato)", "ON Semiconductor (onsemi)": "onsemi",
  "Coforge Limited": "Coforge", "Ciena Corporation": "Ciena", "Ebara Corporation": "Ebara", "Rocket Lab Corporation": "Rocket Lab",
};
function niceName(n: string) { return NAMES[n] ?? n; }

/* Fund datasets. GTEK (the saved Taiwan run) is the default and is unchanged; QQQ is the
   second released run. The choice comes from ?fund= or the saved preference, and switching
   reloads the page so every view reads one dataset. */
export const FUND_OPTIONS = [
  { id: "GTEK", label: "GTEK · Taiwan chip loss" },
  { id: "QQQ", label: "QQQ · AI-chip export ban" },
] as const;
export type FundId = (typeof FUND_OPTIONS)[number]["id"];
function chooseFund(): FundId {
  try {
    const q = new URLSearchParams(window.location.search).get("fund")?.toUpperCase();
    if (q === "GTEK" || q === "QQQ") { localStorage.setItem("cw-fund", q); return q; }
    if (localStorage.getItem("cw-fund") === "QQQ") return "QQQ";
  } catch { /* storage unavailable: default */ }
  return "GTEK";
}
export const FUND: FundId = chooseFund();
export const isGTEK = FUND === "GTEK";
export function setFund(id: FundId) {
  try { localStorage.setItem("cw-fund", id); } catch { /* ignore */ }
  const u = new URL(window.location.href);
  u.searchParams.delete("fund");
  if (id !== "GTEK") u.searchParams.set("fund", id);
  window.location.replace(u.toString());
  setTimeout(() => window.location.reload(), 50);
}

const GTEK_EFFECTS: Record<string, string> = {
  "E-POL-SANCTION": "Sanctions and export controls",
  "E-ECO-DEMAND": "Recession cuts demand",
  "E-ECO-PRICE": "Chip scarcity pricing",
  "E-TEC-SUPPLY": "Taiwan chip and parts supply lost",
  "E-TEC-REBUILD": "Rebuild orders elsewhere",
  "E-ENV-ASSET": "Taiwan facilities destroyed",
};
const GTEK_SHORT: Record<string, string> = { "E-TEC-SUPPLY": "Taiwan supply lost", "E-TEC-REBUILD": "Rebuild elsewhere", "E-POL-SANCTION": "Sanctions, controls", "E-ECO-DEMAND": "Recession demand", "E-ECO-PRICE": "Scarcity pricing", "E-ENV-ASSET": "Facilities destroyed" };
const GTEK_UI = {
  title: "GTEK exposure to a five-year loss of Taiwan-made chips",
  event_label: "Taiwan chips lost",
  horizon: "5y",
  default_selected: "H-3711",
  pdf: "./GTEK_Three-Part-Report.pdf",
  effect_names: GTEK_EFFECTS,
  short_effects: GTEK_SHORT,
  routed: "Technological 35%, Political 25%, Economic 25%, Environmental 15%. Social and Legal set to zero.",
  specialists: "Political, Economic, Technological and Environmental specialists ran; Social and Legal were skipped.",
  whatif_note: "",
  confidence: "Reviewed and released by the independent challenger. The range is wide because no filing quantifies revenue sensitivity to a war-driven recession.",
  fa: null as any,
};

/* Static GTEK dataset for views that only describe the GTEK run (landing, treasury desk, reels). */
export const GTEK = {
  D: gtekRaw as any,
  holdings: ((gtekRaw as any).holdings as Holding[]).map((h) => ({ ...h, name: niceName(h.name) })),
  sources: (gtekRaw as any).sources as Record<string, Source>,
  metrics: (gtekRaw as any).metrics,
};

const RAW: any = isGTEK ? gtekRaw : qqqRaw;
export const D = RAW;
export const UI: typeof GTEK_UI = isGTEK ? GTEK_UI : { ...GTEK_UI, ...RAW.ui };
export const holdings: Holding[] = isGTEK ? GTEK.holdings : (RAW.holdings as Holding[]);
export const sources: Record<string, Source> = D.sources;
export const metrics = D.metrics;
export const stockCount: number = metrics.total_stock_count;
export const lensColor: Record<string, string> = { TEC: "#7aa2f7", POL: "#f07167", ECO: "#f4b860", ENV: "#4fd1c5", SOC: "#5b6b7c", LEG: "#5b6b7c" };
export const lensName: Record<string, string> = { TEC: "Technological", POL: "Political", ECO: "Economic", ENV: "Environmental", SOC: "Social", LEG: "Legal" };
export const effectName: Record<string, string> = UI.effect_names;
export const SHORT_EFFECT: Record<string, string> = UI.short_effects;
export const ACTIVE_LENSES: string[] = (D.lenses as any[]).filter((l) => l.weight_pct > 0).sort((a, b) => b.weight_pct - a.weight_pct).map((l) => l.code);
export const effectLens = (e: string) => e.split("-")[1];
export const mid = (h: Holding) => (h.pts[0] + h.pts[1]) / 2;
export const byContribution = [...holdings].sort((a, b) => mid(b) - mid(a));
export const gradeOf = (x: number) => (x < 15 ? "light" : x < 40 ? "moderate" : "heavy");
export const gradeRange = (lo: number, hi: number) => { const a = gradeOf(lo), b = gradeOf(hi); const c = (s: string) => s[0].toUpperCase() + s.slice(1); return a === b ? c(a) : `${c(a)} to ${b}`; };

export const fmt = (n: number, d = 1) => n.toFixed(d);
export const dirLabel = (d: string | null) => (d === "downside" ? "Downside" : d === "mixed" ? "Mixed" : d === "upside" ? "Upside" : "Unresolved");
export const statusLabel = (h: Holding) => (h.status === "unresolved" ? "Unresolved" : h.status === "below" ? "Below threshold" : dirLabel(h.dir));
