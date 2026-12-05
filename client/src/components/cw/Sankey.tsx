import { useMemo, useState } from "react";
import { sankey, sankeyLinkHorizontal } from "d3-sankey";
import { holdings, byContribution, effectLens, effectName, lensColor, lensName, Holding } from "@/lib/data";

type Bound = "low" | "mid" | "high";
const val = (h: Holding, b: Bound) => (b === "low" ? h.pts[0] : b === "high" ? h.pts[1] : (h.pts[0] + h.pts[1]) / 2);
const LENSES = ["TEC", "POL", "ECO", "ENV"];
const EFFECTS = ["E-TEC-SUPPLY", "E-TEC-REBUILD", "E-POL-SANCTION", "E-ECO-DEMAND", "E-ECO-PRICE", "E-ENV-ASSET"];

export default function Sankey({ bound, topN, selected, onSelect, onEffect, width, height }: {
  bound: Bound; topN: number; selected: string | null; onSelect: (id: string) => void; onEffect: (id: string) => void; width: number; height: number;
}) {
  const [hover, setHover] = useState<string | null>(null);
  const graph = useMemo(() => {
    const ranked = [...byContribution].sort((a, b) => val(b, bound) - val(a, bound));
    const top = ranked.slice(0, topN);
    const rest = ranked.slice(topN);
    const nodes: any[] = [{ id: "event", kind: "event" }];
    LENSES.forEach((l) => nodes.push({ id: l, kind: "lens" }));
    EFFECTS.forEach((e) => nodes.push({ id: e, kind: "effect" }));
    top.forEach((h) => nodes.push({ id: h.id, kind: "holding", h }));
    if (rest.length) nodes.push({ id: "others", kind: "others", n: rest.length });
    const acc: Record<string, number> = {};
    const add = (s: string, t: string, v: number) => { if (v <= 0) return; const k = s + "|" + t; acc[k] = (acc[k] || 0) + v; };
    holdings.forEach((h) => {
      const v = val(h, bound);
      if (!v || !h.eff.length) return;
      const target = top.includes(h) ? h.id : "others";
      h.eff.forEach((e) => { const part = v / h.eff.length; add(e, target, part); add(effectLens(e), e, part); add("event", effectLens(e), part); });
    });
    const links = Object.entries(acc).map(([k, value]) => { const [source, target] = k.split("|"); return { source, target, value }; });
    const used = new Set(links.flatMap((l) => [l.source, l.target]));
    const gen = sankey<any, any>().nodeId((d: any) => d.id).nodeWidth(12).nodePadding(topN > 14 ? 6 : 12).nodeSort(null as any)
      .extent([[8, 10], [width - 200, height - 10]]);
    return gen({ nodes: nodes.filter((n) => used.has(n.id)).map((d) => ({ ...d })), links: links.map((d) => ({ ...d })) });
  }, [bound, topN, width, height]);

  const focus = hover ?? selected;
  const SHORT: Record<string, string> = { "E-TEC-SUPPLY": "Taiwan supply lost", "E-TEC-REBUILD": "Rebuild elsewhere", "E-POL-SANCTION": "Sanctions, controls", "E-ECO-DEMAND": "Recession demand", "E-ECO-PRICE": "Scarcity pricing", "E-ENV-ASSET": "Facilities destroyed" };
  const linkOn = (l: any) => {
    if (!focus) return true;
    const s = l.source.id, t = l.target.id;
    if (s === focus || t === focus) return true;
    const h = holdings.find((x) => x.id === focus);
    if (h) return (h.eff.includes(s) && t === h.id) || (h.eff.includes(t) && s === effectLens(t)) || (s === "event" && h.eff.some((e) => effectLens(e) === t));
    if (EFFECTS.includes(focus)) return (t === focus) || (s === "event" && t === effectLens(focus));
    if (LENSES.includes(focus)) return s === focus || effectLens(s) === focus || t === focus;
    return false;
  };
  const color = (l: any) => {
    const s = l.source, t = l.target;
    if (s.kind === "event") return lensColor[t.id];
    if (s.kind === "lens") return lensColor[s.id];
    return lensColor[effectLens(s.id)];
  };
  const label = (n: any) => n.kind === "event" ? "Taiwan chips lost" : n.kind === "lens" ? lensName[n.id] : n.kind === "effect" ? SHORT[n.id] : n.kind === "others" ? `${n.n} other holdings` : n.h.name;

  return (
    <svg className="sankey" width={width} height={height} role="img" aria-label="Causal chain from the scenario to holdings">
      <g>
        {graph.links.map((l: any, i: number) => (
          <path key={i} d={sankeyLinkHorizontal()(l) || ""} fill="none" stroke={color(l)} strokeWidth={Math.max(1, l.width)}
            opacity={linkOn(l) ? (focus ? 0.72 : 0.34) : 0.07} />
        ))}
      </g>
      {graph.nodes.map((n: any) => {
        const h = n.y1 - n.y0, isSel = n.id === selected;
        const fill = n.kind === "event" ? "#e6edf3" : n.kind === "lens" ? lensColor[n.id] : n.kind === "effect" ? lensColor[effectLens(n.id)] : n.kind === "others" ? "#3a4856" : n.h.status === "unresolved" ? "#5b6b7c" : "#c9d4df";
        const right = n.kind === "holding" || n.kind === "others";
        const tx = right ? n.x1 + 8 : n.x1 + 8;
        const pts = n.value;
        return (
          <g key={n.id} className="node" data-testid={`node-${n.id}`}
            onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)}
            onClick={() => (n.kind === "holding" ? onSelect(n.id) : n.kind === "effect" ? onEffect(n.id) : null)}>
            {isSel && <rect x={n.x0 - 4} y={n.y0 - 3} width={186} height={h + 6} rx={6} fill="none" stroke="#4fd1c5" strokeWidth={1.5} />}
            <rect x={n.x0} y={n.y0} width={n.x1 - n.x0} height={Math.max(1, h)} rx={3} fill={fill} />
            {(h > 9 || n.kind !== "holding") && (
              <>
                <text x={tx} y={(n.y0 + n.y1) / 2 + (n.kind === "effect" && h > 26 ? -2 : 4)} fontSize={12.5} fontWeight={isSel || n.kind === "lens" || n.kind === "event" ? 650 : 500}>{label(n)}</text>
                {n.kind === "effect" && h > 26 && <text x={tx} y={(n.y0 + n.y1) / 2 + 13} fontSize={10.5} style={{ fill: "#6b7b8c" }} className="mono">{n.id} · {pts.toFixed(1)} pts</text>}
                {right && <text x={n.x1 + 176} y={(n.y0 + n.y1) / 2 + 4} fontSize={11.5} textAnchor="end" className="mono" style={{ fill: "#9aa8b7" }}>{pts.toFixed(2)}</text>}
                {n.kind === "event" && <text x={tx} y={(n.y0 + n.y1) / 2 + 20} fontSize={11.5} style={{ fill: "#9aa8b7" }}>for 5 years · {pts.toFixed(1)} pts</text>}
              </>
            )}
          </g>
        );
      })}
    </svg>
  );
}
