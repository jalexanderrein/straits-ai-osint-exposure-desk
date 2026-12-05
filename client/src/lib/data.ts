import raw from "@/data/gtek.json";

export type Call = { effect_id: string; applies: string; signed_direction: string; severity_or_null: number | null; confidence: string; rationale: string; source_ids: string[] };
export type Holding = { id: string; name: string; ticker: string; w: number; status: "confirmed" | "unresolved"; dir: "downside" | "mixed" | "upside" | null; sev: { low: number; high: number }; mech: string; eff: string[]; src: string[]; qual: string | null; pts: [number, number]; calls: Call[] };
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

export const D = raw as any;
export const holdings: Holding[] = (D.holdings as Holding[]).map((h) => ({ ...h, name: niceName(h.name) }));
export const sources: Record<string, Source> = D.sources;
export const metrics = D.metrics;
export const lensColor: Record<string, string> = { TEC: "#7aa2f7", POL: "#f07167", ECO: "#f4b860", ENV: "#4fd1c5", SOC: "#5b6b7c", LEG: "#5b6b7c" };
export const lensName: Record<string, string> = { TEC: "Technological", POL: "Political", ECO: "Economic", ENV: "Environmental", SOC: "Social", LEG: "Legal" };
export const effectName: Record<string, string> = {
  "E-POL-SANCTION": "Sanctions and export controls",
  "E-ECO-DEMAND": "Recession cuts demand",
  "E-ECO-PRICE": "Chip scarcity pricing",
  "E-TEC-SUPPLY": "Taiwan chip and parts supply lost",
  "E-TEC-REBUILD": "Rebuild orders elsewhere",
  "E-ENV-ASSET": "Taiwan facilities destroyed",
};
export const effectLens = (e: string) => e.split("-")[1];
export const mid = (h: Holding) => (h.pts[0] + h.pts[1]) / 2;
export const byContribution = [...holdings].sort((a, b) => mid(b) - mid(a));


export const fmt = (n: number, d = 1) => n.toFixed(d);
export const dirLabel = (d: string | null) => (d === "downside" ? "Downside" : d === "mixed" ? "Mixed" : d === "upside" ? "Upside" : "Unresolved");
