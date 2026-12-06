import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation } from "wouter";
import { Search, X, ExternalLink, ArrowUpDown, FileText, Bell, BellOff, Play, ChevronRight, Command } from "lucide-react";
import Sankey from "@/components/cw/Sankey";
import FlowAnimator from "@/components/cw/FlowAnimator";
import AnalystView from "@/components/cw/AnalystView";
import FundAnalystView from "@/components/cw/FundAnalystView";
import { chainGraph } from "@/lib/chainGraph";
import { D, holdings, sources, metrics, byContribution, effectName, effectLens, lensColor, lensName, mid, dirLabel, statusLabel, Holding, UI, isGTEK, FUND, FUND_OPTIONS, setFund, stockCount, gradeRange } from "@/lib/data";

const VIEWS = [
  { id: "run", label: "Run" },
  { id: "chain", label: "Chain" },
  { id: "animate", label: "Animate" },
  { id: "explore", label: "Holdings" },
  { id: "whatif", label: "What-if" },
  { id: "analyst", label: "Analyst" },
  { id: "brief", label: "Brief" },
] as const;
type View = (typeof VIEWS)[number]["id"];

const dirClass = (h: Holding) => (h.status === "unresolved" ? "t-unres" : h.status === "below" ? "t-neutral" : h.dir === "downside" ? "t-down" : h.dir === "mixed" ? "t-mix" : "t-up");
const issues = D.review.issues as any[];
const issuesFor = (ids: string[]) => issues.filter((i) => i.affected_ids.some((a: string) => ids.includes(a)));

function useSize<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [size, setSize] = useState({ w: 800, h: 600 });
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => setSize({ w: Math.floor(e.contentRect.width), h: Math.floor(e.contentRect.height) }));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, size] as const;
}

export default function Workspace({ params }: { params: { view?: string } }) {
  const view = ((params.view as View) || "chain") as View;
  const [, nav] = useLocation();
  const [selected, setSelected] = useState<string | null>(UI.default_selected);
  const [effect, setEffect] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(() => typeof window !== "undefined" && window.innerWidth >= 768);
  const [palette, setPalette] = useState(false);
  const [armed, setArmed] = useState<Record<number, boolean>>({ 0: true, 1: true, 2: true });

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((p) => !p); }
      if (e.key === "Escape") setPalette(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const pick = (id: string) => { setSelected(id); setEffect(null); setDrawerOpen(true); };
  const pickEffect = (id: string) => { setEffect(id); setDrawerOpen(true); };
  const showDrawer = drawerOpen && (view === "chain" || view === "explore") && (selected || effect);

  return (
    <div className="flex h-full flex-col">
      <header className="flex h-[52px] flex-none items-center gap-3 border-b px-4 md:px-5" style={{ background: "#0c1117" }}>
        <Link href="/" className="flex items-center gap-2 font-bold" data-testid="link-home"><span className="logo-mark" aria-hidden /><span className="whitespace-nowrap">straits.ai<span className="hidden font-medium sm:inline" style={{ color: "var(--mut, #9aa7b4)" }}> OSINT Exposure Desk</span></span></Link>
        <span className="dim hidden md:inline">/</span>
        <span className="hidden min-w-0 max-w-[200px] truncate md:inline" data-testid="text-fund" title={`${D.fund.ticker} · ${D.fund.name}`}>{D.fund.ticker} · {D.fund.name}</span>
        <select className="pill hidden bg-transparent md:inline" value={FUND} onChange={(e) => setFund(e.target.value as any)} aria-label="Choose fund run" data-testid="select-fund">{FUND_OPTIONS.map((f) => <option key={f.id} value={f.id} style={{ background: "#0c1117" }}>{f.label}</option>)}</select>
        <span className="pill on hidden 2xl:inline" data-testid="status-release">Released · reviewer {D.review.verdict}</span>
        <nav className="ml-auto flex items-center gap-1.5 overflow-x-auto" aria-label="Views">
          {VIEWS.map((v) => (
            <button key={v.id} className={`pill ${view === v.id ? "on" : ""}`} onClick={() => nav(`/app/${v.id}`)} data-testid={`tab-${v.id}`}>{v.label}</button>
          ))}
          <button className="pill" style={{ borderColor: "var(--acc2)", color: "var(--acc)" }} onClick={() => nav("/treasury/scenario")} data-testid="tab-treasury">Treasury desk</button>
          <button className="pill hidden items-center gap-1 sm:flex" onClick={() => setPalette(true)} data-testid="button-palette" aria-label="Open command palette"><Command size={12} />K</button>
        </nav>
      </header>

      <div className="flex min-h-0 flex-1">
        <Rail view={view} nav={nav} />
        <main className="scroll min-w-0 flex-1" id="main">
          {view === "run" && <RunView onDone={() => nav("/app/chain")} />}
          {view === "chain" && <ChainView selected={selected} onSelect={pick} onEffect={pickEffect} />}
          {view === "animate" && <AnimateView />}
          {view === "explore" && <ExploreView selected={selected} onSelect={pick} />}
          {view === "whatif" && <WhatIfView armed={armed} setArmed={setArmed} />}
          {view === "analyst" && (isGTEK ? <AnalystView /> : <FundAnalystView />)}
          {view === "brief" && <BriefView />}
        </main>
        {showDrawer && (
          <aside className="scroll fixed inset-x-0 bottom-0 z-30 max-h-[70vh] w-full border-t p-5 md:static md:max-h-none md:w-[380px] md:flex-none md:border-l md:border-t-0" style={{ background: "#0c1117" }} data-testid="drawer">
            <button className="float-right rounded p-1 dim hover:text-white md:hidden" onClick={() => setDrawerOpen(false)} aria-label="Close details"><X size={18} /></button>
            {effect ? <EffectDetail id={effect} onSelect={pick} /> : selected && <HoldingDetail id={selected} onSelect={pick} />}
          </aside>
        )}
      </div>
      {palette && <Palette onClose={() => setPalette(false)} onHolding={(id) => { pick(id); nav("/app/explore"); setPalette(false); }} onView={(v) => { nav(`/app/${v}`); setPalette(false); }} />}
    </div>
  );
}

/* ---------------- left rail ---------------- */
function Rail({ view, nav }: { view: View; nav: (p: string) => void }) {
  const lenses = [...D.lenses].sort((a: any, b: any) => b.weight_pct - a.weight_pct);
  return (
    <aside className="scroll hidden w-[290px] flex-none flex-col gap-5 border-r p-4 xl:flex" style={{ background: "#0c1117" }}>
      <section>
        <div className="eyebrow mb-2">Scenario</div>
        <div className="panel2 p-3 text-[13px]" data-testid="text-scenario">{D.scenario.summary}
          <div className="dim mono mt-2 text-[11px]">Horizon {UI.horizon} · holdings {D.fund.asof}</div>
        </div>
      </section>
      <section>
        <div className="eyebrow mb-1">PESTEL lens weights</div>
        {lenses.map((l: any) => (
          <div key={l.code} className={`mt-2 grid grid-cols-[34px_1fr_36px] items-center gap-2 text-xs ${l.weight_pct ? "" : "opacity-40"}`} title={l.mechanism_or_zero_reason}>
            <span className="mono">{l.code}</span>
            <div className="h-[7px] overflow-hidden rounded bg-[#1a232d]"><i className="block h-full" style={{ width: `${(l.weight_pct / Math.max(...D.lenses.map((x: any) => x.weight_pct))) * 100}%`, background: lensColor[l.code] }} /></div>
            <span className="mono dim text-right">{l.weight_pct}%</span>
          </div>
        ))}
      </section>
      <section>
        <div className="eyebrow mb-1">Run</div>
        {STEPS.map((s, i) => (
          <button key={i} onClick={() => nav("/app/run")} className="flex w-full items-center gap-2.5 border-b border-dashed py-[7px] text-left text-[12.5px] hover:text-white" data-testid={`rail-step-${i}`}>
            <span className="h-2 w-2 flex-none rounded-full" style={{ background: "var(--acc)" }} />{s.title}<span className="mono dim ml-auto text-[11px]">{s.role}</span>
          </button>
        ))}
        {view !== "run" && <button className="pill mt-3 inline-flex items-center gap-1" onClick={() => nav("/app/run")} data-testid="button-replay"><Play size={11} />Replay the run</button>}
      </section>
    </aside>
  );
}

/* ---------------- run replay ---------------- */
const conf = holdings.filter((h) => h.status === "confirmed").length;
const unres = holdings.filter((h) => h.status === "unresolved").length;
const below = holdings.length - conf - unres;
const STEPS = [
  { role: "0", title: "Scenario clarified", body: `Froze the question: ${D.scenario.summary}` },
  { role: "1", title: "Fund and holdings", body: `Loaded ${holdings.length} stocks from the issuer's holdings file dated ${D.fund.asof}.` },
  { role: "2", title: "History compared", body: `Compared ${D.analogs.length} precedents: ${D.analogs.map((a: any) => a.event).join("; ")}.` },
  { role: "3", title: "PESTEL routed", body: UI.routed },
  { role: "4a–f", title: "Specialists run", body: UI.specialists },
  { role: "5", title: "Effects compiled", body: `Merged the findings into ${D.effects.length} effects without double counting.` },
  { role: "6", title: "Holdings assessed", body: `Called every effect for all ${holdings.length} stocks with dated sources: ${conf} confirmed, ${unres} unresolved${holdings.length - conf - unres ? `, ${holdings.length - conf - unres} below the materiality threshold` : ""}.` },
  { role: "calc", title: "Portfolio calculated", body: `Index ${metrics.index_bounds.low.toFixed(1)} to ${metrics.index_bounds.high.toFixed(1)} points; ${metrics.exposed_nav_pct_bounds.low.toFixed(1)}% of net assets confirmed exposed.` },
  { role: "7B", title: "Report drafted", body: "Drafted the headline, driver table, limitations and watch signals." },
  { role: "8", title: "Challenged", body: `The independent reviewer rebuilt the headline from the ${stockCount} rows and raised ${issues.length} ${issues.length === 1 ? "issue" : "issues"}${isGTEK ? "; fixes were routed back" : ""}.` },
  { role: "7B", title: "Released", body: isGTEK ? "Released with the reviewer's pass." : `Released with the reviewer's ${D.review.verdict} verdict.` },
];

function RunView({ onDone }: { onDone: () => void }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (n >= STEPS.length) return;
    const t = setTimeout(() => setN((x) => x + 1), n === 0 ? 350 : 650);
    return () => clearTimeout(t);
  }, [n]);
  return (
    <div className="mx-auto max-w-[860px] p-5 md:p-8">
      <div className="eyebrow">Run replay · recorded agent outputs</div>
      <h1 className="mt-2 text-xl font-semibold">{D.scenario.text.charAt(0).toUpperCase() + D.scenario.text.slice(1)}</h1>
      <p className="mut mt-1 text-[13px]">This replays the saved {D.fund.ticker} run step by step. Every line comes from the recorded trace.</p>
      <ol className="mt-6 flex flex-col gap-2">
        {STEPS.slice(0, n).map((s, i) => (
          <li key={i} className="panel fade-in flex gap-4 p-4" data-testid={`run-step-${i}`}>
            <span className="mono mt-0.5 w-12 flex-none text-[11px]" style={{ color: s.role === "8" ? "var(--vio)" : "var(--acc)" }}>{s.role}</span>
            <div><div className="font-semibold">{s.title}</div><div className="mut text-[13px]">{s.body}</div></div>
          </li>
        ))}
      </ol>
      {n < STEPS.length ? (
        <div className="mut mt-4 flex items-center gap-2 text-[13px]"><span className="caret" />Working… <button className="pill ml-2" onClick={() => setN(STEPS.length)} data-testid="button-skip">Skip</button></div>
      ) : (
        <div className="fade-in mt-6 flex flex-wrap gap-3">
          <button className="btn btn-pri" onClick={onDone} data-testid="button-open-chain">Open the causal chain <ChevronRight size={16} /></button>
          <button className="btn btn-sec" onClick={() => setN(0)} data-testid="button-replay-again">Replay</button>
        </div>
      )}
    </div>
  );
}

/* ---------------- KPI row ---------------- */
function Kpis({ idx, confirmed, nav, label }: { idx: [number, number]; confirmed: number; nav: number; label?: string }) {
  const db = metrics.direction_breakdown;
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <div className="panel p-3.5" data-testid="kpi-index"><div className="mut text-xs">Exposure index{label ? ` · ${label}` : ""}</div><div className="mono text-[24px] font-semibold">{idx[0].toFixed(1)}<span className="dim">–</span>{idx[1].toFixed(1)}</div><div className="text-xs" style={{ color: "var(--amb)" }}>{isGTEK ? (idx[0] < 20 ? "Light to heavy" : "Moderate to heavy") : gradeRange(idx[0], idx[1])}</div></div>
      <div className="panel p-3.5" data-testid="kpi-confirmed"><div className="mut text-xs">Confirmed stocks</div><div className="mono text-[24px] font-semibold">{confirmed}<span className="dim text-base"> / {stockCount}</span></div><div className="mut text-xs">{isGTEK ? `${56 - confirmed} unresolved` : `${unres} unresolved · ${below} below threshold`}</div></div>
      <div className="panel p-3.5" data-testid="kpi-nav"><div className="mut text-xs">Net assets confirmed exposed</div><div className="mono text-[24px] font-semibold">{nav.toFixed(1)}%</div><div className="mut text-xs">up to {metrics.exposed_nav_pct_bounds.high.toFixed(1)}%</div></div>
      <div className="panel p-3.5" data-testid="kpi-direction"><div className="mut text-xs">Direction, confirmed (base case)</div>
        <div className="mono mt-1 text-lg font-semibold"><span style={{ color: "var(--red)" }}>{db[1].count}↓</span> <span style={{ color: "var(--amb)" }}>{db[2].count}↕</span> <span style={{ color: "var(--acc)" }}>{db[0].count}↑</span>{!isGTEK && <> <span className="dim">{db[3].count}?</span></>}</div>
        <div className="mut text-xs">{isGTEK ? "downside · mixed · upside" : "down · mixed · up · undetermined"}</div></div>
    </div>
  );
}

/* ---------------- chain ---------------- */
function ChainView({ selected, onSelect, onEffect }: { selected: string | null; onSelect: (id: string) => void; onEffect: (id: string) => void }) {
  const [bound, setBound] = useState<"low" | "mid" | "high">("mid");
  const [topN, setTopN] = useState(10);
  const [ref, size] = useSize<HTMLDivElement>();
  return (
    <div className="flex flex-col gap-3.5 p-4 md:p-5">
      <Kpis idx={[metrics.index_bounds.low, metrics.index_bounds.high]} confirmed={metrics.confirmed_count} nav={metrics.exposed_nav_pct_bounds.low} />
      <section className="panel p-4">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <h2 className="eyebrow">Causal chain</h2>
          <span className="mut text-xs">Band width = index points; each holding's points are split evenly across its effects</span>
          <div className="ml-auto flex items-center gap-1.5">
            {(["low", "mid", "high"] as const).map((b) => <button key={b} className={`pill ${bound === b ? "on" : ""}`} onClick={() => setBound(b)} data-testid={`button-bound-${b}`}>{b === "mid" ? "Midpoint" : b === "low" ? "Low bound" : "High bound"}</button>)}
            <span className="mx-1 h-4 w-px bg-[var(--line2)]" />
            {[10, 20].map((n) => <button key={n} className={`pill ${topN === n ? "on" : ""}`} onClick={() => setTopN(n)} data-testid={`button-top-${n}`}>Top {n}</button>)}
          </div>
        </div>
        <div className="scroll mt-2 overflow-x-auto">
          <div ref={ref} style={{ minWidth: 700, height: topN > 10 ? 760 : 620 }}>
            <Sankey bound={bound} topN={topN} selected={selected} onSelect={onSelect} onEffect={onEffect} width={Math.max(700, size.w)} height={size.h} />
          </div>
        </div>
        <div className="dim mt-1 text-xs">Click a holding or an effect for its evidence. Grey holdings have unresolved exposure.</div>
      </section>
    </div>
  );
}

/* ---------------- animate ---------------- */
function AnimateView() {
  const [bound, setBound] = useState<"low" | "mid" | "high">("mid");
  const [topN, setTopN] = useState(10);
  const [ref, size] = useSize<HTMLDivElement>();
  const g = useMemo(() => chainGraph(bound, topN), [bound, topN]);
  const width = Math.max(760, size.w - (size.w >= 1024 ? 320 : 0) - 30);
  return (
    <div className="flex flex-col gap-3.5 p-4 md:p-5" ref={ref}>
      <div>
        <h1 className="text-xl font-semibold">Watch the impact travel, largest flows first</h1>
        <p className="mut mt-1 max-w-[820px] text-[13.5px]">Each step draws one flow of {D.fund.ticker}'s causal chain: event to lens, lens to effect, effect to holding. Within each stage the biggest flow goes first, so the order doubles as a priority list.</p>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        {(["low", "mid", "high"] as const).map((b) => <button key={b} className={`pill ${bound === b ? "on" : ""}`} onClick={() => setBound(b)} data-testid={`button-anim-bound-${b}`}>{b === "mid" ? "Midpoint" : b === "low" ? "Low bound" : "High bound"}</button>)}
        <span className="mx-1 h-4 w-px bg-[var(--line2)]" />
        {[5, 10, 15].map((n) => <button key={n} className={`pill ${topN === n ? "on" : ""}`} onClick={() => setTopN(n)} data-testid={`button-anim-top-${n}`}>Top {n}</button>)}
      </div>
      <FlowAnimator nodes={g.nodes} links={g.links} phases={g.phases} width={width} height={topN > 10 ? 660 : 560} />
    </div>
  );
}

/* ---------------- holding & effect detail ---------------- */
function SourceCard({ id }: { id: string }) {
  const s = sources[id];
  if (!s) return null;
  const url = s.locator && s.locator.startsWith("http") ? s.locator : null;
  return (
    <div className="panel p-2.5 text-xs" data-testid={`source-${id}`}>
      <div className="text-[12.5px] font-semibold">{url ? <a className="ext inline-flex items-center gap-1" href={url} target="_blank" rel="noopener noreferrer">{s.title}<ExternalLink size={11} /></a> : s.title}</div>
      <div className="dim">{s.publisher}{s.available_on ? ` · available ${s.available_on}` : ""}</div>
    </div>
  );
}

function HoldingDetail({ id, onSelect }: { id: string; onSelect: (id: string) => void }) {
  const h = holdings.find((x) => x.id === id)!;
  const rank = byContribution.findIndex((x) => x.id === id) + 1;
  const rev = issuesFor([h.id]);
  const srcIds = Array.from(new Set([...h.src, ...h.calls.flatMap((c) => c.source_ids)]));
  return (
    <div className="flex flex-col gap-3.5" data-testid="holding-detail">
      <div className="flex items-center justify-between"><span className="eyebrow">Holding</span>
        <span className="mono dim text-[11px]">#{rank} of {stockCount} by points
          <button className="pill ml-2 !px-2 !py-0.5" onClick={() => onSelect(byContribution[Math.max(0, rank - 2)].id)} aria-label="Previous holding" data-testid="button-prev">↑</button>
          <button className="pill ml-1 !px-2 !py-0.5" onClick={() => onSelect(byContribution[Math.min(stockCount - 1, rank)].id)} aria-label="Next holding" data-testid="button-next">↓</button></span></div>
      <div><div className="text-xl font-semibold" data-testid="text-holding-name">{h.name}</div><div className="mut mono text-xs">{h.ticker} · {h.w.toFixed(2)}% of NAV</div></div>
      <div className="flex flex-wrap gap-1.5">
        <span className={`tag ${dirClass(h)}`}>{statusLabel(h)}</span>
        <span className="tag t-neutral">Severity {h.sev.low === h.sev.high ? h.sev.low : `${h.sev.low}–${h.sev.high}`} / 3</span>
        <span className="tag t-neutral mono">{h.pts[0].toFixed(2)}–{h.pts[1].toFixed(2)} pts</span>
      </div>
      <p className="text-[13.5px]">{h.mech}</p>
      <div>
        <div className="mut mb-1 text-xs">Share of the fund's index range</div>
        <div className="relative h-2 rounded bg-[#1a232d]"><b className="absolute inset-y-0 left-0 rounded" style={{ width: `${Math.min(100, (h.pts[1] / metrics.index_bounds.high) * 100 * 8)}%`, background: "var(--acc)" }} /></div>
        <div className="dim mono mt-1 text-[11px]">{((mid(h) / ((metrics.index_bounds.low + metrics.index_bounds.high) / 2)) * 100).toFixed(1)}% of the midpoint index</div>
      </div>
      <div className="eyebrow">Effect calls</div>
      <div className="flex flex-col gap-2">
        {h.calls.map((c) => (
          <div key={c.effect_id} className="panel p-2.5 text-xs">
            <div className="flex items-center gap-2"><span className="h-2 w-2 rounded-full" style={{ background: lensColor[effectLens(c.effect_id)] }} /><span className="font-semibold text-[12.5px]">{effectName[c.effect_id]}</span>
              <span className={`tag ml-auto ${c.applies === "yes" ? (c.signed_direction === "downside" ? "t-down" : c.signed_direction === "upside" ? "t-up" : "t-mix") : c.applies === "no" ? "t-neutral" : "t-unres"}`}>{c.applies === "yes" ? `${c.signed_direction}${c.severity_or_null != null ? ` · ${c.severity_or_null}` : ""}` : c.applies === "no" ? "does not apply" : "unknown"}</span></div>
            <div className="mut mt-1">{c.rationale}</div>
            <div className="dim mono mt-1 text-[10.5px]">{c.confidence} confidence</div>
          </div>
        ))}
      </div>
      {h.qual && <div className="mut text-xs">{h.qual}</div>}
      <div className="eyebrow">Evidence ({srcIds.length})</div>
      <div className="flex flex-col gap-2">{srcIds.map((s) => <SourceCard key={s} id={s} />)}</div>
      <div className="eyebrow">Challenger</div>
      <div className="rounded-lg border p-3 text-[12.5px]" style={{ borderColor: "rgba(179,146,240,.35)", background: "rgba(179,146,240,.05)" }}>
        {rev.length ? rev.map((r, i) => <p key={i} className="mb-2 last:mb-0"><b style={{ color: "var(--vio)" }}>Agent 8 · {r.severity}.</b> {r.evidence.finding_or_calculation} <span className="dim">Fix: {r.correction}</span></p>)
          : <p><b style={{ color: "var(--vio)" }}>Agent 8 · pass.</b> No issue raised on this holding; it counted toward the reviewer's rebuild of the headline.</p>}
      </div>
    </div>
  );
}

function EffectDetail({ id, onSelect }: { id: string; onSelect: (id: string) => void }) {
  const e = D.effects.find((x: any) => x.effect_id === id);
  const hs = byContribution.filter((h) => h.eff.includes(id));
  return (
    <div className="flex flex-col gap-3.5" data-testid="effect-detail">
      <span className="eyebrow">Effect · {lensName[e.owner_domain]}</span>
      <div><div className="text-xl font-semibold">{effectName[id]}</div><div className="mono dim text-xs">{id}</div></div>
      <ol className="flex flex-col gap-1.5 text-[13px]">{e.chain.map((c: string, i: number) => <li key={i} className="flex gap-2"><span className="mono dim">{i + 1}</span>{c}</li>)}</ol>
      <div className="text-[13px]"><span className="mut">Applies if: </span>{e.applies_if}</div>
      <div className="text-[13px]"><span className="mut">Evidence needed: </span>{e.evidence_needed.join(", ")}</div>
      <div className="eyebrow">Holdings carrying it ({hs.length})</div>
      <div className="flex flex-col">{hs.slice(0, 12).map((h) => <button key={h.id} onClick={() => onSelect(h.id)} className="flex items-center gap-2 border-b py-1.5 text-left text-[13px] hover:text-white" data-testid={`effect-holding-${h.id}`}><span className={`tag ${dirClass(h)}`}>{h.status === "unresolved" ? "Open" : h.status === "below" ? "Minor" : dirLabel(h.dir)}</span>{h.name}<span className="mono dim ml-auto text-xs">{h.w.toFixed(2)}%</span></button>)}</div>
      <div className="eyebrow">Sources</div>
      <div className="flex flex-col gap-2">{e.source_ids.map((s: string) => <SourceCard key={s} id={s} />)}</div>
    </div>
  );
}

/* ---------------- explore ---------------- */
function ExploreView({ selected, onSelect }: { selected: string | null; onSelect: (id: string) => void }) {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<"all" | "confirmed" | "unresolved" | "below">("all");
  const [sort, setSort] = useState<{ k: string; d: 1 | -1 }>({ k: "pts", d: -1 });
  const rows = useMemo(() => {
    let r = holdings.filter((h) => (status === "all" || h.status === status) && (h.name + h.ticker).toLowerCase().includes(q.toLowerCase()));
    const key = (h: Holding): any => (sort.k === "pts" ? mid(h) : sort.k === "w" ? h.w : sort.k === "name" ? h.name : sort.k === "sev" ? h.sev.high : h.status);
    return r.sort((a, b) => (key(a) > key(b) ? 1 : -1) * sort.d);
  }, [q, status, sort]);
  const th = (k: string, label: string, right = false) => (
    <th onClick={() => setSort((s) => ({ k, d: s.k === k ? ((-s.d) as 1 | -1) : -1 }))} className={right ? "text-right" : ""} data-testid={`sort-${k}`}>
      <span className="inline-flex items-center gap-1">{label}<ArrowUpDown size={11} /></span></th>
  );
  const maxHi = Math.max(...holdings.map((h) => h.pts[1]));
  return (
    <div className="flex flex-col gap-3.5 p-4 md:p-5">
      <div className="flex flex-wrap items-center gap-2">
        <label className="panel flex min-w-[220px] flex-1 items-center gap-2 px-3 py-2 md:max-w-[340px]"><Search size={14} className="dim" /><span className="sr-only">Search holdings</span>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={`Search ${stockCount} holdings`} className="w-full bg-transparent text-[13px] outline-none" data-testid="input-search" /></label>
        {(below ? (["all", "confirmed", "unresolved", "below"] as const) : (["all", "confirmed", "unresolved"] as const)).map((s) => <button key={s} className={`pill ${status === s ? "on" : ""}`} onClick={() => setStatus(s)} data-testid={`filter-${s}`}>{s === "all" ? "All" : s === "confirmed" ? `Confirmed · ${conf}` : s === "below" ? `Below threshold · ${below}` : `Unresolved · ${isGTEK ? 56 - conf : unres}`}</button>)}
        <span className="dim ml-auto text-xs" data-testid="text-rowcount">{rows.length} shown · holdings {D.fund.asof}</span>
      </div>
      <div className="panel overflow-x-auto">
        <table className="grid-t min-w-[760px] text-[13px]">
          <thead><tr>{th("name", "Holding")}{th("w", "NAV", true)}{th("status", "Status")}{th("sev", "Severity")}{th("pts", "Index points")}<th>Effects</th></tr></thead>
          <tbody>
            {rows.map((h) => (
              <tr key={h.id} className={selected === h.id ? "sel" : ""} onClick={() => onSelect(h.id)} data-testid={`row-holding-${h.id}`}>
                <td><div className="font-medium">{h.name}</div><div className="mono dim text-[11px]">{h.ticker}</div></td>
                <td className="mono text-right">{h.w.toFixed(2)}%</td>
                <td><span className={`tag ${dirClass(h)}`}>{statusLabel(h)}</span></td>
                <td className="mono">{h.sev.low === h.sev.high ? h.sev.low : `${h.sev.low}–${h.sev.high}`}</td>
                <td><div className="flex items-center gap-2"><div className="relative h-1.5 w-28 rounded bg-[#1a232d]"><b className="absolute inset-y-0 rounded" style={{ left: `${(h.pts[0] / maxHi) * 100}%`, width: `${Math.max(2, ((h.pts[1] - h.pts[0]) / maxHi) * 100)}%`, background: h.status === "unresolved" ? "#5b6b7c" : "var(--red)" }} /></div><span className="mono whitespace-nowrap text-xs">{h.pts[0].toFixed(2)}–{h.pts[1].toFixed(2)}</span></div></td>
                <td><div className="flex gap-1">{h.eff.map((e) => <span key={e} title={effectName[e]} className="h-2.5 w-2.5 rounded-full" style={{ background: lensColor[effectLens(e)] }} />)}</div></td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={6} className="mut py-10 text-center">No holdings match “{q}”.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/* ---------------- what-if ---------------- */
const CASES = (D.sensitivity as any[]).map((c) => c.short ? c : ({ ...c, short: c.case.startsWith("Base") ? "Base weights" : c.case.startsWith("Equal") ? "Equal weights" : c.case.startsWith("Chip") ? "Chip-heavy" : "No sanctions on China", detail: c.case.replace(/^[^A-Z]*?(Base weights|Equal weights|Chip-heavy|No sanctions on China)\s*/, "").replace(/[()]/g, "") }));

function WhatIfView({ armed, setArmed }: { armed: Record<number, boolean>; setArmed: (f: (a: Record<number, boolean>) => Record<number, boolean>) => void }) {
  const [ci, setCi] = useState(0);
  const c = CASES[ci];
  const base = CASES[0];
  const delta = (a: number, b: number, d = 1) => { const x = a - b; return Math.abs(x) < 0.05 ? "no change" : `${x > 0 ? "+" : ""}${x.toFixed(d)}`; };
  return (
    <div className="grid gap-4 p-4 md:p-5 2xl:grid-cols-[1fr_440px]">
      <div className="flex min-w-0 flex-col gap-4">
        <div>
          <div className="eyebrow mb-2">Sensitivity cases · computed in the run</div>
          <div className="grid grid-cols-2 gap-2.5 lg:grid-cols-4">
            {CASES.map((x, i) => (
              <button key={i} onClick={() => setCi(i)} className={`rounded-[10px] border p-3 text-left transition-colors ${ci === i ? "border-[var(--acc)] bg-[rgba(79,209,197,.05)]" : "border-[var(--line2)] bg-[var(--panel)] hover:border-[#3a4a5b]"}`} data-testid={`case-${i}`}>
                <div className="text-[13.5px] font-semibold">{x.short}</div><div className="mono mut mt-0.5 text-[11px]">{x.detail}</div>
              </button>
            ))}
          </div>
        </div>
        <Kpis idx={[c.index_low, c.index_high]} confirmed={c.confirmed} nav={c.confirmed_nav} label={c.short} />
        {ci > 0 && <div className="mut text-[13px]" data-testid="text-delta">Against the base case: low end {delta(c.index_low, base.index_low)} pts, high end {delta(c.index_high, base.index_high)} pts, confirmed stocks {delta(c.confirmed, base.confirmed, 0)}, confirmed net assets {delta(c.confirmed_nav, base.confirmed_nav)} pp.</div>}
        <section className="panel p-4 md:p-5">
          <div className="flex items-baseline justify-between"><h2 className="eyebrow">Exposure index range by case</h2><span className="mono dim text-[11px]">0 to 100 points</span></div>
          <div className="mt-2">
            {CASES.map((x, i) => (
              <button key={i} onClick={() => setCi(i)} className="grid w-full grid-cols-[minmax(110px,190px)_1fr_100px] items-center border-b border-dashed py-4 text-left" data-testid={`range-${i}`}>
                <span className={ci === i ? "font-semibold" : "mut"}>{x.short}</span>
                <div className="relative mx-3 h-7">
                  <div className="absolute inset-x-0 top-[13px] h-px bg-[var(--line)]" />
                  <div className="absolute top-2 h-3 rounded-md transition-all" style={{ left: `${x.index_low}%`, width: `${x.index_high - x.index_low}%`, background: ci === i ? "var(--red)" : "rgba(240,113,103,.35)" }} />
                  <span className="mono absolute -top-1 text-[11px]" style={{ left: `calc(${x.index_low}% - 34px)` }}>{x.index_low.toFixed(1)}</span>
                  <span className="mono absolute -top-1 text-[11px]" style={{ left: `calc(${x.index_high}% + 6px)` }}>{x.index_high.toFixed(1)}</span>
                </div>
                <span className="mono text-right text-[13px]">{x.confirmed} · {x.confirmed_nav.toFixed(1)}%</span>
              </button>
            ))}
          </div>
          <div className="mt-5 grid gap-3 md:grid-cols-[1.3fr_1fr]">
            <div className="panel2 p-3.5"><div className="eyebrow">What moves the range</div>{UI.whatif_note ? <p className="mt-1.5 text-[13px]">{UI.whatif_note}</p> : <p className="mt-1.5 text-[13px]">Removing sanctions on China cuts confirmed stocks from <b className="mono">32</b> to <b className="mono">20</b> and confirmed net assets from <b className="mono">58.1%</b> to <b className="mono">35.2%</b>. Reweighting the lenses moves the low end by less than <b className="mono">0.6</b> points.</p>}</div>
            <div className="panel2 p-3.5"><div className="eyebrow">Why the band is wide</div><p className="mt-1.5 text-[13px]">{D.limitations[0]}</p></div>
          </div>
        </section>
        <section className="panel p-4">
          <h2 className="eyebrow">Historical precedents · Agent 2</h2>
          <div className="mt-2 grid gap-3 lg:grid-cols-3">
            {D.analogs.map((a: any) => (
              <div key={a.analog_id} className="panel2 p-3 text-[12.5px]"><div className="font-semibold">{a.event}</div><div className="dim mono text-[11px]">{a.dates}</div><p className="mut mt-1.5">{a.mechanism}</p>{a.observed_change_or_null && <p className="mt-1.5"><span className="dim">{a.observed_metric}: </span>{a.observed_change_or_null}</p>}</div>
            ))}
          </div>
        </section>
      </div>
      <aside className="flex flex-col gap-3">
        <div className="flex items-center justify-between"><h2 className="eyebrow">Tripwires · from the released report</h2><span className="pill on" data-testid="text-armed">{Object.values(armed).filter(Boolean).length} armed</span></div>
        {D.indicators.map((t: any, i: number) => (
          <div key={i} className="panel p-3.5 text-[13px]" data-testid={`tripwire-${i}`}>
            <div className="flex items-start justify-between gap-3"><b>{t.observation}</b>
              <button onClick={() => setArmed((a) => ({ ...a, [i]: !a[i] }))} className={`mono inline-flex flex-none items-center gap-1 rounded border px-1.5 py-0.5 text-[10.5px] ${armed[i] ? "border-[var(--acc2)] text-[var(--acc)]" : "border-[var(--line2)] text-[var(--dim)]"}`} data-testid={`button-arm-${i}`} aria-pressed={!!armed[i]}>{armed[i] ? <Bell size={11} /> : <BellOff size={11} />}{armed[i] ? "ARMED" : "OFF"}</button></div>
            <div className="mut mt-1.5">{t.why_it_matters}</div>
            <div className="mono dim mt-2 text-[11px]">{t.effect_ids.join(" · ")}</div>
          </div>
        ))}
        <div className="rounded-[10px] border border-dashed p-3.5 text-[12.5px]"><div className="eyebrow">When a tripwire fires</div><p className="mut mt-1.5">The matching agents rerun on the new evidence, the reviewer checks the change, and you get a redline of the headline with the sources that moved it.</p></div>
      </aside>
    </div>
  );
}

/* ---------------- brief ---------------- */
function BriefView() {
  const [aud, setAud] = useState<"board" | "pm" | "audit">("board");
  const top = byContribution.slice(0, aud === "board" ? 4 : 10);
  const [first, ...rest] = D.headline.split(/(?<=points\.)\s/);
  return (
    <div className="grid gap-5 p-4 md:p-6 xl:grid-cols-[200px_1fr_220px]">
      <div className="flex flex-col gap-2">
        <div className="eyebrow">Audience</div>
        {([["board", "Board · one page"], ["pm", "Portfolio team"], ["audit", "Auditor"]] as const).map(([k, l]) => <button key={k} onClick={() => setAud(k)} className={`rounded-lg px-3 py-2 text-left text-[13px] ${aud === k ? "panel2 text-white" : "mut hover:text-white"}`} data-testid={`aud-${k}`}>{l}</button>)}
      </div>
      <article className="paper mx-auto w-full max-w-[720px] rounded p-6 shadow-[0_30px_90px_rgba(0,0,0,.55)] md:p-12" data-testid="brief-paper">
        <div className="flex justify-between border-b-2 border-[#0f5f63] pb-2 text-[10.5px] font-bold tracking-[.08em] text-[#0f5f63]"><span>{aud === "audit" ? "PART III · TECHNICAL SUMMARY" : aud === "pm" ? "PART II · MANAGEMENT VIEW" : "PART I · EXECUTIVE SUMMARY"}</span><span>{D.fund.ticker} · HOLDINGS {D.fund.asof}</span></div>
        <h1 className="serif mt-5 text-[30px] leading-tight text-[#111] md:text-[34px]">{UI.title}</h1>
        <p className="mt-3 text-[14.5px] font-semibold text-[#111]">{first}</p>
        <p className="mt-2 text-[13px]">{rest.join(" ")}</p>
        <div className="my-5 grid grid-cols-3 gap-2.5">
          {[[`${metrics.index_bounds.low.toFixed(1)}–${metrics.index_bounds.high.toFixed(1)}`, `Exposure index, ${gradeRange(metrics.index_bounds.low, metrics.index_bounds.high).toLowerCase()}`], [`${metrics.confirmed_count} / ${stockCount}`, "Stocks with confirmed exposure"], [`${metrics.exposed_nav_pct_bounds.low.toFixed(1)}%`, "Net assets confirmed exposed"]].map(([v, l]) => (
            <div key={l} className="rounded-md border border-[#d9dcd6] p-2.5"><b className="mono block text-lg text-[#0f5f63] md:text-xl">{v}</b><span className="text-[11px] text-[#56616c]">{l}</span></div>))}
        </div>
        <h2 className="mb-1.5 mt-4 text-[10.5px] font-bold uppercase tracking-[.08em] text-[#0f5f63]">Largest drivers</h2>
        <div className="overflow-x-auto"><table className="w-full min-w-[480px] text-[12px]"><thead><tr className="text-left text-[10px] text-[#56616c]"><th className="py-1 pr-2">Holding</th><th className="pr-2">Main mechanism</th><th className="pr-2 text-right">NAV</th><th className="text-right">Points</th></tr></thead>
          <tbody>{top.map((h) => <tr key={h.id} className="border-t border-[#e3e5e0] align-top"><td className="py-1.5 pr-2 font-medium">{h.name}</td><td className="pr-2">{h.mech}</td><td className="mono pr-2 text-right">{h.w.toFixed(2)}%</td><td className="mono whitespace-nowrap text-right">{h.pts[0].toFixed(1)}–{h.pts[1].toFixed(1)}</td></tr>)}</tbody></table></div>
        <h2 className="mb-1.5 mt-4 text-[10.5px] font-bold uppercase tracking-[.08em] text-[#0f5f63]">Watch signals</h2>
        <ul className="list-disc pl-4 text-[13px]">{D.indicators.map((t: any, i: number) => <li key={i} className="my-0.5">{t.observation}</li>)}</ul>
        {aud !== "board" && (<><h2 className="mb-1.5 mt-4 text-[10.5px] font-bold uppercase tracking-[.08em] text-[#0f5f63]">Limitations</h2><ul className="list-disc pl-4 text-[12.5px]">{D.limitations.slice(0, aud === "audit" ? 6 : 3).map((l: string, i: number) => <li key={i} className="my-0.5">{l}</li>)}</ul></>)}
        {aud === "audit" && (<><h2 className="mb-1.5 mt-4 text-[10.5px] font-bold uppercase tracking-[.08em] text-[#0f5f63]">Reviewer issues ({issues.length}{issues.every((r) => r.severity === "minor") ? ", all minor" : ""})</h2><ul className="list-disc pl-4 text-[12.5px]">{issues.map((r, i) => <li key={i} className="my-0.5"><span className="mono text-[11px]">owner {r.owner}</span> · {r.rule}</li>)}</ul><p className="mt-2 text-[12px] text-[#56616c]">{Object.keys(sources).length} dated sources cited across the run.</p></>)}
        <h2 className="mb-1.5 mt-4 text-[10.5px] font-bold uppercase tracking-[.08em] text-[#0f5f63]">Confidence</h2>
        <p className="text-[13px]">{UI.confidence}</p>
      </article>
      <div className="flex flex-col gap-2.5">
        <div className="eyebrow">Deliver</div>
        <a className="btn btn-pri justify-center" href={UI.pdf} target="_blank" rel="noopener noreferrer" data-testid="link-pdf"><FileText size={15} />Open full PDF report</a>
        <div className="eyebrow mt-4">Release checks</div>
        <ul className="mut text-[12.5px] leading-7"><li>✓ Reviewer verdict: {D.review.verdict}</li><li>✓ {issues.length} {isGTEK ? "minor issues routed and fixed" : issues.length === 1 ? "issue recorded" : "issues recorded"}</li><li>✓ Index rebuilt from all {stockCount} rows</li></ul>
      </div>
    </div>
  );
}

/* ---------------- command palette ---------------- */
function Palette({ onClose, onHolding, onView }: { onClose: () => void; onHolding: (id: string) => void; onView: (v: string) => void }) {
  const [q, setQ] = useState("");
  const items = [
    ...VIEWS.map((v) => ({ k: "view", id: v.id, label: `Go to ${v.label}` })),
    ...byContribution.map((h) => ({ k: "holding", id: h.id, label: `${h.name}  ·  ${h.ticker}` })),
  ].filter((i) => i.label.toLowerCase().includes(q.toLowerCase())).slice(0, 9);
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 p-4 pt-[12vh]" onClick={onClose} data-testid="palette">
      <div className="panel w-full max-w-[560px] overflow-hidden shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 border-b px-4 py-3"><Search size={15} className="dim" />
          <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Jump to a holding or view" className="w-full bg-transparent outline-none" data-testid="input-palette"
            onKeyDown={(e) => { if (e.key === "Enter" && items[0]) (items[0].k === "view" ? onView(items[0].id) : onHolding(items[0].id)); }} />
          <span className="kbd">esc</span></div>
        <ul>{items.map((i) => <li key={i.k + i.id}><button className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-[13px] hover:bg-white/5" onClick={() => (i.k === "view" ? onView(i.id) : onHolding(i.id))} data-testid={`palette-${i.id}`}><span className="mono dim w-14 text-[10.5px] uppercase">{i.k}</span>{i.label}</button></li>)}</ul>
      </div>
    </div>
  );
}
