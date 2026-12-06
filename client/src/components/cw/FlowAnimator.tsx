import { useEffect, useMemo, useState } from "react";
import { sankey, sankeyLinkHorizontal } from "d3-sankey";
import { Play, Pause, SkipBack, SkipForward, RotateCcw } from "lucide-react";

export type FNode = { id: string; label: string; color: string; sub?: string };
export type FLink = { source: string; target: string; value: number; color: string; phase: number; caption: string };

/* Draws a Sankey and reveals its links one at a time in priority order (phase, then value). */
export default function FlowAnimator({ nodes, links, phases, width, height, unit = "pts" }: {
  nodes: FNode[]; links: FLink[]; phases: string[]; width: number; height: number; unit?: string;
}) {
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const reduced = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

  const order = useMemo(() => links.filter((l) => l.value > 0).sort((a, b) => a.phase - b.phase || b.value - a.value), [links]);
  const key = order.map((l) => l.source + l.target + l.value.toFixed(3)).join("|");
  useEffect(() => { setStep(0); setPlaying(false); }, [key]);

  const graph = useMemo(() => {
    const used = new Set(order.flatMap((l) => [l.source, l.target]));
    const gen = sankey<any, any>().nodeId((d: any) => d.id).nodeWidth(12).nodePadding(10).nodeSort(null as any)
      .extent([[8, 12], [Math.max(width - 190, 300), height - 12]]);
    return gen({ nodes: nodes.filter((n) => used.has(n.id)).map((n) => ({ ...n })), links: order.map((l, i) => ({ ...l, i })) });
  }, [key, width, height]);

  useEffect(() => {
    if (!playing) return;
    if (step >= order.length) { setPlaying(false); return; }
    const t = setTimeout(() => setStep((s) => s + 1), (reduced ? 700 : 1300) / speed);
    return () => clearTimeout(t);
  }, [playing, step, speed, order.length]);

  const cur = step > 0 ? order[step - 1] : null;
  const seen = new Set<string>();
  graph.links.forEach((l: any) => { if (l.i < step) { seen.add(l.source.id); seen.add(l.target.id); } });
  const total = order.length;

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
      <div className="panel min-w-0 p-3">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <button className="btn btn-pri !px-3 !py-1.5 text-[13px]" onClick={() => { if (step >= total) setStep(0); setPlaying((p) => !p); }} data-testid="button-anim-play" aria-label={playing ? "Pause" : "Play"}>
            {playing ? <Pause size={14} /> : <Play size={14} />}{playing ? "Pause" : step >= total ? "Replay" : "Play"}
          </button>
          <button className="pill inline-flex items-center gap-1" onClick={() => { setPlaying(false); setStep((s) => Math.max(0, s - 1)); }} data-testid="button-anim-prev" aria-label="Previous flow"><SkipBack size={12} />Back</button>
          <button className="pill inline-flex items-center gap-1" onClick={() => { setPlaying(false); setStep((s) => Math.min(total, s + 1)); }} data-testid="button-anim-next" aria-label="Next flow">Next<SkipForward size={12} /></button>
          <button className="pill inline-flex items-center gap-1" onClick={() => { setPlaying(false); setStep(0); }} data-testid="button-anim-reset"><RotateCcw size={12} />Reset</button>
          <button className="pill" onClick={() => { setPlaying(false); setStep(total); }} data-testid="button-anim-all">Show all</button>
          <label className="dim ml-auto flex items-center gap-2 text-xs">Speed
            <select className="rounded border bg-transparent px-1.5 py-1 text-xs" value={speed} onChange={(e) => setSpeed(+e.target.value)} data-testid="select-anim-speed">
              <option value={0.5}>0.5×</option><option value={1}>1×</option><option value={2}>2×</option>
            </select>
          </label>
        </div>
        <input type="range" min={0} max={total} value={step} onChange={(e) => { setPlaying(false); setStep(+e.target.value); }} className="w-full accent-[#4fd1c5]" aria-label="Flow step" data-testid="range-anim-step" />
        <div className="mt-2 min-h-[44px] text-[13px]" aria-live="polite" data-testid="text-anim-caption">
          {cur ? (<><span className="eyebrow mr-2">{phases[cur.phase]} · {step} of {total}</span><span>{cur.caption}</span></>) : <span className="dim">Press Play to draw each flow in order of size. Larger flows come first within each stage.</span>}
        </div>
        <div className="scroll overflow-x-auto">
          <svg width={width} height={height} role="img" aria-label="Animated flow of shocks to funds and holdings" className="sankey block">
            <g>
              {graph.links.map((l: any) => {
                const shown = l.i < step, isCur = l.i === step - 1;
                return (
                  <path key={l.i} d={sankeyLinkHorizontal()(l) || ""} fill="none" stroke={l.color} strokeWidth={Math.max(1.5, l.width)} pathLength={1}
                    strokeDasharray={1} strokeDashoffset={shown ? 0 : 1}
                    style={{ transition: reduced ? "none" : `stroke-dashoffset ${900 / speed}ms cubic-bezier(.4,0,.2,1), opacity .3s`, opacity: shown ? (isCur ? 0.85 : 0.38) : 0 }} />
                );
              })}
            </g>
            {graph.nodes.map((n: any) => {
              const on = seen.has(n.id) || step >= total, h = n.y1 - n.y0, isCurNode = cur && (cur.source === n.id || cur.target === n.id);
              const last = n.x0 > width / 2 + 40;
              return (
                <g key={n.id} style={{ opacity: on ? 1 : 0.18, transition: "opacity .4s" }} data-testid={`anim-node-${n.id}`}>
                  <rect x={n.x0} y={n.y0} width={n.x1 - n.x0} height={Math.max(2, h)} rx={3} fill={n.color} stroke={isCurNode ? "#e6edf3" : "none"} strokeWidth={1.2} />
                  {(h > 8 || !last) && (
                    <text x={n.x1 + 7} y={(n.y0 + n.y1) / 2 + 4} fontSize={12} fontWeight={isCurNode ? 650 : 500}>
                      {n.label}{last && <tspan className="mono" style={{ fill: "#9aa8b7" }} fontSize={11}> {n.value.toFixed(2)}</tspan>}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        </div>
      </div>
      <aside className="panel p-3" aria-label="Flow priority order">
        <div className="eyebrow mb-2">Priority order</div>
        <ol className="scroll max-h-[520px] text-[12.5px]">
          {order.map((l, i) => {
            const ph = i === 0 || order[i - 1].phase !== l.phase;
            return (
              <li key={i}>
                {ph && <div className="dim mb-1 mt-3 text-[11px] font-semibold uppercase tracking-wider first:mt-0">{phases[l.phase]}</div>}
                <button onClick={() => { setPlaying(false); setStep(i + 1); }} className={`grid w-full grid-cols-[22px_1fr_auto] gap-2 rounded px-1.5 py-1 text-left hover:bg-white/5 ${i === step - 1 ? "tsel" : ""} ${i < step ? "" : "dim"}`} data-testid={`button-anim-step-${i}`}>
                  <span className="mono dim">{i + 1}</span>
                  <span className="truncate"><i className="mr-1.5 inline-block h-2 w-2 rounded-full align-middle" style={{ background: l.color }} />{nodes.find((n) => n.id === l.source)?.label} → {nodes.find((n) => n.id === l.target)?.label}</span>
                  <span className="mono">{l.value.toFixed(2)}</span>
                </button>
              </li>
            );
          })}
        </ol>
        <p className="dim mt-3 text-[11.5px]">Values are index {unit}. Each fund's index runs 0 to 100.</p>
      </aside>
    </div>
  );
}
