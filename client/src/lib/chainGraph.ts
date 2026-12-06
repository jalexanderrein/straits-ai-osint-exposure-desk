import { holdings, effectLens, lensColor, lensName } from "@/lib/data";
import type { FNode, FLink } from "@/components/cw/FlowAnimator";

/* GTEK causal chain as animator nodes/links: event -> lens -> effect -> holding. Same split rule as the Chain view. */
export const SHORT_EFFECT: Record<string, string> = { "E-TEC-SUPPLY": "Taiwan supply lost", "E-TEC-REBUILD": "Rebuild elsewhere", "E-POL-SANCTION": "Sanctions, controls", "E-ECO-DEMAND": "Recession demand", "E-ECO-PRICE": "Scarcity pricing", "E-ENV-ASSET": "Facilities destroyed" };
export function chainGraph(bound: "low" | "mid" | "high", topN: number) {
  const v = (h: (typeof holdings)[number]) => (bound === "low" ? h.pts[0] : bound === "high" ? h.pts[1] : (h.pts[0] + h.pts[1]) / 2);
  const top = [...holdings].sort((a, b) => v(b) - v(a)).slice(0, topN);
  const nodes: FNode[] = [{ id: "event", label: "Taiwan chips lost", color: "#e6edf3" }];
  ["TEC", "POL", "ECO", "ENV"].forEach((l) => nodes.push({ id: l, label: lensName[l], color: lensColor[l] }));
  Object.entries(SHORT_EFFECT).forEach(([id, label]) => nodes.push({ id, label, color: lensColor[effectLens(id)] }));
  top.forEach((h) => nodes.push({ id: h.id, label: h.name, color: h.status === "unresolved" ? "#5b6b7c" : "#c9d4df" }));
  nodes.push({ id: "others", label: `${holdings.length - top.length} other holdings`, color: "#3a4856" });
  const acc: Record<string, number> = {};
  const add = (s: string, t: string, x: number) => { const k = s + "|" + t; acc[k] = (acc[k] || 0) + x; };
  holdings.forEach((h) => { const x = v(h); if (!x || !h.eff.length) return; const tgt = top.includes(h) ? h.id : "others"; h.eff.forEach((e) => { const p = x / h.eff.length; add("event", effectLens(e), p); add(effectLens(e), e, p); add(e, tgt, p); }); });
  const nm = (id: string) => nodes.find((n) => n.id === id)?.label ?? id;
  const links: FLink[] = Object.entries(acc).map(([k, x]) => {
    const [s, t] = k.split("|");
    const ph = s === "event" ? 0 : ["TEC", "POL", "ECO", "ENV"].includes(s) ? 1 : t === "others" ? 3 : 2;
    const color = ph === 0 ? lensColor[t] : ph === 1 ? lensColor[s] : lensColor[effectLens(s)];
    const caption = ph === 0 ? `The event reaches GTEK through the ${nm(t)} lens: ${x.toFixed(2)} points.`
      : ph === 1 ? `${nm(s)} works through "${nm(t)}": ${x.toFixed(2)} points.`
      : ph === 2 ? `"${nm(s)}" lands on ${nm(t)}: ${x.toFixed(2)} points.` : `"${nm(s)}" spreads across the remaining holdings: ${x.toFixed(2)} points.`;
    return { source: s, target: t, value: x, phase: ph, color, caption };
  });
  return { nodes, links, phases: ["Lens", "Effect", "Named holding", "Remaining holdings"] };
}
