import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation } from "wouter";
import { Plus, X, Upload, ExternalLink, Printer, Check, Activity, Play, Search, Loader2 } from "lucide-react";
import { apiRequest } from "@/lib/queryClient";
import FlowAnimator, { FNode, FLink } from "@/components/cw/FlowAnimator";
import { GTEK, effectLens, lensColor, lensName } from "@/lib/data";
const { D, holdings } = GTEK;
import {
  FUNDS, SHARED, SHOCKS, SUGGESTED, MAX_FUNDS, ALL_ON, Fund, Queued, Result, Tier,
  calc, grade, combos, comboLabel, confidence, judgment, ach, swings, assumptions, ICD_SCALE, HYP, parseHoldings, rowPts, activeLenses, T,
  Run, AnyLens, runCalc, fundMarkets, mktLabel, MKT_NAME, fundFromSec, SecFund,
} from "@/lib/treasury";

const TVIEWS = [
  { id: "scenario", label: "Scenario" },
  { id: "funds", label: "Funds" },
  { id: "system", label: "System" },
  { id: "animate", label: "Animate" },
  { id: "tradecraft", label: "Tradecraft" },
  { id: "brief", label: "FSOC brief" },
] as const;
type TView = (typeof TVIEWS)[number]["id"];
const DEFAULT_SEL = ["GTEK", "XLK", "XNTK", "XSD", "SPY", "SPEM", "GXC"];
const tierColor: Record<Tier, string> = { assessed: "#4fd1c5", screened: "#b392f0", open: "#2a3846" };
const tierLabel: Record<Tier, string> = { assessed: "Agent-assessed", screened: "Screened by rule", open: "Not yet assessed" };
const gradeTag = (g: string) => (g === "heavy" ? "t-down" : g === "moderate" ? "t-mix" : "t-up");
const confTag = (c: string) => (c === "high" ? "t-up" : c === "moderate" ? "t-mix" : "t-unres");
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);
const SSGA = "https://www.ssga.com/us/en/intermediary/etfs/fund-finder";

function useSize<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [w, setW] = useState(900);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => setW(Math.floor(e.contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

export default function Treasury({ params }: { params: { view?: string } }) {
  const view = ((params.view as TView) || "scenario") as TView;
  const [, nav] = useLocation();
  const [on, setOn] = useState<Record<string, boolean>>({ ...ALL_ON });
  const [queued, setQueued] = useState<Queued[]>([]);
  const [uploaded, setUploaded] = useState<Fund[]>([]);
  const [sel, setSel] = useState<string[]>(DEFAULT_SEL);
  const [requested, setRequested] = useState<Record<string, boolean>>({});
  const [runs, setRuns] = useState<Run[]>([]);

  const all = useMemo(() => [...FUNDS, ...uploaded], [uploaded]);
  const funds = useMemo(() => all.filter((f) => sel.includes(f.id)), [all, sel]);

  /* Structured analytic techniques re-run in the background on every scenario or fund change. */
  const sat = useMemo(() => {
    const t0 = performance.now();
    const res = Object.fromEntries(funds.map((f) => [f.id, calc(f, on)])) as Record<string, Result>;
    const conf = Object.fromEntries(funds.map((f) => [f.id, confidence(f, res[f.id])]));
    const judg = Object.fromEntries(funds.map((f) => [f.id, judgment(f, res[f.id])]));
    const achs = Object.fromEntries(funds.map((f) => [f.id, ach(f, res[f.id], on)]));
    const futures = combos.map((c) => ({ c, r: Object.fromEntries(funds.map((f) => [f.id, calc(f, c)])) as Record<string, Result> }));
    const pre = swings(funds, on, 6);
    const ms = performance.now() - t0;
    return { res, conf, judg, achs, futures, pre, ms, at: new Date() };
  }, [funds, on, queued]);

  const activeCount = SHOCKS.filter((s) => on[s.id]).length;
  const ctx = { on, setOn, queued, setQueued, all, funds, sel, setSel, uploaded, setUploaded, sat, requested, setRequested, nav, runs, setRuns };

  return (
    <div className="flex h-full flex-col">
      <header className="flex h-[52px] flex-none items-center gap-3 border-b px-4 md:px-5" style={{ background: "#0c1117" }}>
        <Link href="/" className="flex items-center gap-2 font-bold" data-testid="link-home"><span className="logo-mark" aria-hidden /><span className="whitespace-nowrap">straits.ai<span className="hidden font-medium sm:inline" style={{ color: "var(--mut, #9aa7b4)" }}> OSINT Exposure Desk</span></span></Link>
        <span className="dim hidden md:inline">/</span>
        <span className="hidden truncate md:inline" data-testid="text-edition">Treasury · systemic scenario desk</span>
        <nav className="ml-auto flex items-center gap-1.5 overflow-x-auto" aria-label="Treasury views">
          {TVIEWS.map((v) => (
            <button key={v.id} className={`pill ${view === v.id ? "on" : ""}`} onClick={() => nav(`/treasury/${v.id}`)} data-testid={`tab-t-${v.id}`}>{v.label}</button>
          ))}
        </nav>
      </header>
      <div className="flex min-h-0 flex-1">
        <aside className="scroll hidden w-[280px] flex-none flex-col gap-5 border-r p-4 xl:flex" style={{ background: "#0c1117" }}>
          <section>
            <div className="eyebrow mb-2">Compound scenario</div>
            {SHOCKS.map((s) => (
              <div key={s.id} className={`mb-1.5 flex items-center gap-2 text-[12.5px] ${on[s.id] ? "" : "opacity-40"}`}><i className="h-2 w-2 flex-none rounded-full" style={{ background: s.color }} />{s.short}<span className="mono dim ml-auto text-[11px]">{s.lenses.join("+")}</span></div>
            ))}
            {queued.map((q) => <div key={q.id} className="dim mb-1.5 flex items-center gap-2 text-[12.5px]"><i className="h-2 w-2 flex-none rounded-full border border-dashed border-[#6b7b8c]" />{q.label}<span className="ml-auto text-[10.5px]">queued</span></div>)}
            {runs.map((r: Run) => <div key={r.id} className="mb-1.5 flex items-center gap-2 text-[12.5px]"><i className="h-2 w-2 flex-none rounded-full bg-[#b392f0]" /><span className="truncate">{r.label}</span><span className="ml-auto whitespace-nowrap text-[10.5px] text-[#b392f0]">run</span></div>)}
            <div className="dim mt-2 text-[11.5px]">{activeCount} of {SHOCKS.length} assessed shocks on · {queued.length} queued{runs.length ? ` · ${runs.length} run by rule` : ""}</div>
          </section>
          <section>
            <div className="eyebrow mb-2">Funds · {funds.length} of {MAX_FUNDS}</div>
            {funds.map((f) => { const r = sat.res[f.id]; return (
              <div key={f.id} className="grid grid-cols-[52px_1fr_auto] items-center gap-2 py-1 text-[12.5px]"><span className="mono font-semibold">{f.id}</span><RangeBar lo={r.lo} hi={r.hi} h={6} /><span className="mono dim text-[11px]">{r.lo.toFixed(0)}–{r.hi.toFixed(0)}</span></div>
            ); })}
          </section>
          <section className="panel2 p-3" data-testid="status-sat">
            <div className="eyebrow mb-1.5 flex items-center gap-1.5"><Activity size={12} className="text-[var(--acc)]" />Techniques running</div>
            <div className="text-[12px] leading-5">Key assumptions check · Competing hypotheses · Alternative futures · Indicators · Red team · Premortem · Information quality</div>
            <div className="mono dim mt-2 text-[11px]">Re-ran {sat.at.toLocaleTimeString()} · {sat.ms.toFixed(1)} ms</div>
          </section>
          <Link href="/app/chain" className="dim text-[12px] hover:text-white" data-testid="link-gtek-app">Open the GTEK analyst app</Link>
        </aside>
        <main className="scroll min-w-0 flex-1" id="main">
          <div className="mx-auto max-w-[1280px] p-4 md:p-6">
            {view === "scenario" && <ScenarioView {...ctx} />}
            {view === "funds" && <FundsView {...ctx} />}
            {view === "system" && <SystemView {...ctx} />}
            {view === "animate" && <AnimateView {...ctx} />}
            {view === "tradecraft" && <TradecraftView {...ctx} />}
            {view === "brief" && <BriefView {...ctx} />}
          </div>
        </main>
      </div>
    </div>
  );
}
type Ctx = any;

function RangeBar({ lo, hi, h = 8 }: { lo: number; hi: number; h?: number }) {
  return (
    <div className="relative w-full overflow-hidden rounded bg-[#1a232d]" style={{ height: h }} aria-label={`Range ${lo.toFixed(1)} to ${hi.toFixed(1)}`}>
      <i className="absolute inset-y-0 bg-[rgba(240,113,103,.35)]" style={{ left: `${lo}%`, width: `${Math.max(hi - lo, 0.6)}%` }} />
      <i className="absolute inset-y-0 bg-[var(--red)]" style={{ left: 0, width: `${lo}%` }} />
      <i className="absolute inset-y-0 w-px bg-[#6b7b8c]" style={{ left: "15%" }} /><i className="absolute inset-y-0 w-px bg-[#6b7b8c]" style={{ left: "40%" }} />
    </div>
  );
}
function Title({ eyebrow, title, children }: { eyebrow: string; title: string; children?: any }) {
  return (
    <div className="mb-5">
      <div className="eyebrow mb-1">{eyebrow}</div>
      <h1 className="text-xl font-semibold">{title}</h1>
      {children && <p className="mut mt-1.5 max-w-[860px] text-[13.5px]">{children}</p>}
    </div>
  );
}

/* ---------------- scenario builder ---------------- */
function ScenarioView({ on, setOn, queued, setQueued, funds, sat, runs, setRuns }: Ctx) {
  const [txt, setTxt] = useState("");
  const [lens, setLens] = useState("ECO");
  const [draft, setDraft] = useState<{ label: string; lens: string; n: number } | null>(null);
  const runRef = useRef<HTMLDivElement>(null);
  const runNow = (label: string, l: string) => { if (!label.trim()) return; setDraft({ label: label.trim(), lens: l, n: Date.now() }); setTimeout(() => runRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 30); };
  const add = (label: string, l: string) => { if (!label.trim()) return; setQueued((q: Queued[]) => [...q, { id: "Q" + (q.length + 1) + Date.now(), label: label.trim(), lens: l }]); setTxt(""); };
  return (
    <div className="fade-in">
      <Title eyebrow="Compound scenario" title="Stack shocks and see where they land across funds">
        Each shock below was assessed by the agents in the GTEK run. Switch any combination on or off; the shocks score separate PESTEL lenses, so they add without double counting.
      </Title>
      <div className="grid gap-3 md:grid-cols-3">
        {SHOCKS.map((s) => (
          <button key={s.id} onClick={() => setOn((o: any) => ({ ...o, [s.id]: !o[s.id] }))} aria-pressed={on[s.id]} data-testid={`toggle-shock-${s.id}`}
            className={`panel p-4 text-left transition-colors ${on[s.id] ? "" : "opacity-50"}`} style={{ borderColor: on[s.id] ? s.color : undefined }}>
            <div className="flex items-center gap-2"><i className="h-2.5 w-2.5 rounded-full" style={{ background: s.color }} /><span className="font-semibold">{s.short}</span>
              <span className={`tag ml-auto ${on[s.id] ? "t-up" : "t-unres"}`}>{on[s.id] ? "On" : "Off"}</span></div>
            <div className="mut mt-2 text-[13px]">{s.label}</div>
            <div className="mt-3 flex flex-wrap gap-1.5">{s.lenses.map((l) => <span key={l} className="tag t-neutral">{lensName[l]}</span>)}<span className="tag t-up">Assessed by agents</span></div>
            <div className="dim mono mt-2 text-[11px]">{s.effects.join(" · ")}</div>
          </button>
        ))}
      </div>

      <section className="panel mt-4 p-4">
        <div className="eyebrow mb-2">Add a shock</div>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input value={txt} onChange={(e) => setTxt(e.target.value)} onKeyDown={(e) => e.key === "Enter" && add(txt, lens)} placeholder="Describe another shock, for example a cyberattack on a clearing house"
            className="min-w-0 flex-1 rounded-md border bg-[#0c1117] px-3 py-2 text-[13.5px] outline-none focus:border-[var(--acc2)]" data-testid="input-shock" />
          <select value={lens} onChange={(e) => setLens(e.target.value)} className="rounded-md border bg-[#0c1117] px-2 py-2 text-[13px]" data-testid="select-shock-lens" aria-label="Main lens">
            {["POL", "ECO", "SOC", "TEC", "ENV", "LEG"].map((l) => <option key={l} value={l}>{lensName[l]}</option>)}
          </select>
          <button className="btn btn-sec !py-2" onClick={() => add(txt, lens)} data-testid="button-add-shock"><Plus size={14} />Queue for agents</button>
          <button className="btn btn-pri !py-2" onClick={() => runNow(txt, lens)} disabled={!txt.trim()} data-testid="button-run-shock"><Play size={14} />Run now</button>
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">{SUGGESTED.map((s) => <button key={s.label} className="pill" onClick={() => add(s.label, s.lens)} data-testid={`button-suggest-${s.lens}`}>{s.label}</button>)}</div>
        {queued.length > 0 && (
          <ul className="mt-3 divide-y divide-[var(--line)]">
            {queued.map((q: Queued) => (
              <li key={q.id} className="flex items-center gap-3 py-2 text-[13px]" data-testid="row-queued">
                <span className="tag t-unres">Queued</span><span className="min-w-0 flex-1 truncate">{q.label}</span><span className="dim text-xs">{lensName[q.lens]}</span>
                <button className="dim hover:text-white" onClick={() => setQueued((x: Queued[]) => x.filter((y) => y.id !== q.id))} aria-label="Remove shock"><X size={14} /></button>
              </li>
            ))}
          </ul>
        )}
        <p className="dim mt-2 text-[12px]">New shocks are not scored here. They add no points until the specialist agents assess them against dated evidence, so nothing on this screen is estimated without a source.</p>
        <p className="dim mt-1 text-[12px]">To score a shock now, use Run now: it runs the scenario below with a stated screening rule, kept separate from the agent-assessed shocks.</p>
      </section>

      <div ref={runRef}><RunPanel funds={funds} runs={runs} setRuns={setRuns} draft={draft} queue={add} /></div>

      <section className="panel mt-4 overflow-x-auto p-4">
        <div className="mb-3 flex items-center gap-3"><div className="eyebrow">Exposure by fund · {comboLabel(on)}</div>
          <span className="dim ml-auto hidden text-[11.5px] sm:inline">Bars: solid = confirmed floor, shaded = could reach. Ticks at 15 and 40.</span></div>
        <table className="w-full min-w-[760px] text-[13px]">
          <thead><tr className="dim text-left text-[11.5px]"><th className="pb-2 font-medium">Fund</th><th className="w-[30%] pb-2 font-medium">Index 0–100</th><th className="pb-2 font-medium">Points</th><th className="pb-2 font-medium">Grade</th><th className="pb-2 font-medium">Floor by shock</th><th className="pb-2 font-medium">Confidence</th></tr></thead>
          <tbody>
            {funds.map((f: Fund) => { const r = sat.res[f.id]; const c = sat.conf[f.id]; return (
              <tr key={f.id} className="border-t border-[var(--line)]" data-testid={`row-fund-${f.id}`}>
                <td className="py-2.5 pr-3"><div className="mono font-semibold">{f.id}</div><div className="dim max-w-[220px] truncate text-[11.5px]">{f.name}</div></td>
                <td className="pr-4"><RangeBar lo={r.lo} hi={r.hi} /></td>
                <td className="mono whitespace-nowrap pr-3">{r.lo.toFixed(1)}–{r.hi.toFixed(1)}</td>
                <td className="pr-3"><span className={`tag ${gradeTag(grade(r.lo))}`}>{cap(grade(r.lo))}</span><span className="dim"> to </span><span className={`tag ${gradeTag(grade(r.hi))}`}>{cap(grade(r.hi))}</span></td>
                <td className="pr-3"><div className="flex h-2 w-[120px] overflow-hidden rounded bg-[#1a232d]">{SHOCKS.map((s) => <i key={s.id} style={{ width: `${(r.by[s.id][0] / 40) * 100}%`, background: s.color }} />)}</div>
                  <div className="mono dim mt-1 text-[10.5px]">{SHOCKS.filter((s) => on[s.id]).map((s) => `${({ chip: "Taiwan", sanc: "China", rec: "Recession" } as any)[s.id]} ${r.by[s.id][0].toFixed(1)}`).join(" · ")}</div></td>
                <td><span className={`tag ${confTag(c.level)}`}>{cap(c.level)}</span></td>
              </tr>
            ); })}
          </tbody>
        </table>
      </section>
    </div>
  );
}

/* ---------------- typed scenario runner (screening rule; added alongside the assessed shocks) ---------------- */
const RUN_LENSES: AnyLens[] = ["POL", "ECO", "SOC", "TEC", "ENV", "LEG"];
const SEV_LABEL: Record<number, string> = { 1: "Low", 2: "Medium", 3: "High" };
function RunPanel({ funds, runs, setRuns, draft, queue }: { funds: Fund[]; runs: Run[]; setRuns: any; draft: { label: string; lens: string; n: number } | null; queue: (l: string, lens: string) => void }) {
  const [label, setLabel] = useState("");
  const [lenses, setLenses] = useState<AnyLens[]>(["ECO"]);
  const [markets, setMarkets] = useState<string[]>([]);
  const [sev, setSev] = useState<1 | 2 | 3>(3);
  const [spill, setSpill] = useState<"none" | "open">("none");
  const [cur, setCur] = useState<string | null>(null);
  const [extra, setExtra] = useState("");
  useEffect(() => { if (draft) { setLabel(draft.label); setLenses([draft.lens as AnyLens]); } }, [draft?.n]);
  const mk = useMemo(() => fundMarkets(funds), [funds]);
  const shown = useMemo(() => { const top = mk.slice(0, 14).map(([m]) => m); markets.forEach((m) => !top.includes(m) && top.push(m)); return top; }, [mk, markets]);
  const share = Object.fromEntries(mk);
  const flip = <T,>(xs: T[], x: T) => (xs.includes(x) ? xs.filter((y) => y !== x) : [...xs, x]);
  const ready = label.trim() && lenses.length && markets.length;
  const run = () => { if (!ready) return; const r: Run = { id: "R" + Date.now(), label: label.trim(), lenses, markets, sev, spill, at: new Date().toLocaleString() }; setRuns((x: Run[]) => [r, ...x]); setCur(r.id); };
  const active = runs.find((r) => r.id === cur) ?? runs[0];
  const res = active ? funds.map((f) => ({ f, r: runCalc(f, active) })).sort((a, b) => b.r.lo - a.r.lo) : [];
  return (
    <section className="panel mt-4 p-4" data-testid="panel-run">
      <div className="mb-1 flex items-center gap-2"><div className="eyebrow">Run a new scenario</div><span className="tag t-neutral ml-auto" style={{ color: "#b392f0" }}>Screened by rule</span></div>
      <p className="mut mb-3 text-[13px]">Describe any event, say which lenses and markets it hits and how hard, and run it now across the selected funds. Scores come from the screening rule stated below, not from agents; queue it for agents to replace the rule with sourced calls.</p>
      <textarea value={label} onChange={(e) => setLabel(e.target.value)} rows={2} placeholder="For example: a major earthquake halts Japanese chip-equipment makers for a year"
        className="w-full rounded-md border bg-[#0c1117] px-3 py-2 text-[13.5px] outline-none focus:border-[var(--acc2)]" data-testid="input-run-label" />
      <div className="mt-3 grid gap-3 lg:grid-cols-[1fr_1fr]">
        <div><div className="dim mb-1.5 text-[11.5px]">PESTEL lenses it works through</div>
          <div className="flex flex-wrap gap-1.5">{RUN_LENSES.map((l) => <button key={l} className={`pill ${lenses.includes(l) ? "on" : ""}`} aria-pressed={lenses.includes(l)} onClick={() => setLenses((x) => flip(x, l))} data-testid={`run-lens-${l}`}>{lensName[l]}</button>)}</div></div>
        <div><div className="dim mb-1.5 text-[11.5px]">Severity in the hit markets, and elsewhere</div>
          <div className="flex flex-wrap gap-1.5">{([1, 2, 3] as const).map((n) => <button key={n} className={`pill ${sev === n ? "on" : ""}`} onClick={() => setSev(n)} data-testid={`run-sev-${n}`}>{SEV_LABEL[n]} ({n})</button>)}
            <span className="mx-1 w-px bg-[var(--line2)]" />
            <button className={`pill ${spill === "open" ? "on" : ""}`} onClick={() => setSpill("open")} data-testid="run-spill-open">Elsewhere unknown</button>
            <button className={`pill ${spill === "none" ? "on" : ""}`} onClick={() => setSpill("none")} data-testid="run-spill-none">Elsewhere unaffected</button></div></div>
      </div>
      <div className="mt-3"><div className="dim mb-1.5 text-[11.5px]">Markets it hits · average share of the selected funds' net assets</div>
        <div className="flex flex-wrap gap-1.5">{shown.map((m) => <button key={m} className={`pill ${markets.includes(m) ? "on" : ""}`} aria-pressed={markets.includes(m)} onClick={() => setMarkets((x) => flip(x, m))} data-testid={`run-mkt-${m}`}>{mktLabel(m)} <span className="mono">{share[m] != null ? share[m].toFixed(1) + "%" : "0%"}</span></button>)}
          <select value={extra} onChange={(e) => { const v = e.target.value; if (v) setMarkets((x) => (x.includes(v) ? x : [...x, v])); setExtra(""); }} className="rounded-md border bg-[#0c1117] px-2 py-1 text-[12px]" aria-label="Add another market" data-testid="select-run-mkt">
            <option value="">Other market…</option>{Object.entries(MKT_NAME).filter(([k]) => !shown.includes(k)).sort((a, b) => a[1].localeCompare(b[1])).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select></div></div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button className="btn btn-pri !py-2" onClick={run} disabled={!ready} data-testid="button-run-scenario"><Play size={14} />Run scenario</button>
        <button className="btn btn-sec !py-2" onClick={() => label.trim() && queue(label, lenses[0] ?? "ECO")} disabled={!label.trim()} data-testid="button-run-queue"><Plus size={14} />Also queue for agents</button>
        {!ready && <span className="dim text-[12px]">Needs a description, at least one lens and at least one market.</span>}
      </div>
      <p className="dim mt-2 text-[11.5px]">Rule: a holding listed in a hit market scores the chosen severity on each chosen lens. A fund's unlisted remainder is split by the listing-currency mix in its holdings file. A holding whose market is unknown, or that sits outside the hit markets when "Elsewhere unknown" is on, stays open at 0 to that severity. Lenses weigh equally. Index points = weight × severity ÷ 3, so 100 means every holding at 3. Market = listing currency when not US dollars, else the issuer country in SEC filings. The rule sees where a holding is listed, not its supply chain: a US company that depends on the hit market scores 0 here, so set Elsewhere to unknown to show that risk as an open range, and queue the scenario for agents to resolve it.</p>

      {runs.length > 0 && active && (
        <div className="mt-4 border-t border-[var(--line)] pt-4" data-testid="run-results">
          <div className="mb-2 flex flex-wrap items-center gap-1.5"><span className="dim mr-1 text-[11.5px]">Your runs</span>
            {runs.map((r) => <span key={r.id} className={`pill inline-flex items-center gap-1.5 ${r.id === active.id ? "on" : ""}`}><button onClick={() => setCur(r.id)} className="max-w-[260px] truncate" data-testid="pill-run">{r.label}</button>
              <button aria-label="Remove run" onClick={() => { setRuns((x: Run[]) => x.filter((y) => y.id !== r.id)); if (cur === r.id) setCur(null); }}><X size={12} /></button></span>)}</div>
          <div className="mb-2 text-[13px]"><b>{active.label}</b> <span className="dim">· {active.lenses.map((l) => lensName[l]).join(", ")} · {active.markets.map(mktLabel).join(", ")} at {SEV_LABEL[active.sev].toLowerCase()} · elsewhere {active.spill === "open" ? "unknown" : "unaffected"} · run {active.at}</span></div>
          <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-[13px]" data-testid="table-run">
            <thead><tr className="dim text-left text-[11.5px]"><th className="pb-2 font-medium">Fund</th><th className="w-[26%] pb-2 font-medium">Index 0–100</th><th className="pb-2 font-medium">Points</th><th className="pb-2 font-medium">Grade</th><th className="pb-2 font-medium">In hit markets</th><th className="pb-2 font-medium">Largest holdings hit</th></tr></thead>
            <tbody>{res.map(({ f, r }) => (
              <tr key={f.id} className="border-t border-[var(--line)]" data-testid={`row-run-${f.id}`}>
                <td className="py-2.5 pr-3"><div className="mono font-semibold">{f.id}</div><div className="dim max-w-[200px] truncate text-[11.5px]">{f.name}</div></td>
                <td className="pr-4"><RangeBar lo={r.lo} hi={r.hi} /></td>
                <td className="mono whitespace-nowrap pr-3">{r.lo.toFixed(1)}–{r.hi.toFixed(1)}</td>
                <td className="whitespace-nowrap pr-3"><span className={`tag ${gradeTag(grade(r.lo))}`}>{cap(grade(r.lo))}</span>{grade(r.lo) !== grade(r.hi) && <><span className="dim"> to </span><span className={`tag ${gradeTag(grade(r.hi))}`}>{cap(grade(r.hi))}</span></>}</td>
                <td className="mono pr-3">{r.hitNav.toFixed(1)}%{r.unknownNav > 0.5 && <div className="dim text-[10.5px]">{r.unknownNav.toFixed(1)}% market unknown</div>}</td>
                <td className="text-[12px]">{r.hits.slice(0, 3).map((h) => <div key={h.t + h.n1} className="truncate"><span className="mut">{h.n1}</span> <span className="mono dim">{h.w.toFixed(2)}%</span></div>)}{!r.hits.length && <span className="dim">None</span>}</td>
              </tr>))}</tbody></table></div>
          <p className="dim mt-2 text-[11.5px]">Screened by rule from each fund's holdings file; not agent-assessed and not evidence about specific companies. Holdings data dates are on the Funds tab.</p>
        </div>
      )}
    </section>
  );
}

/* ---------------- fund search in SEC filings (added beside CSV upload) ---------------- */
function SecSearch({ all, sel, setSel, setUploaded }: Ctx) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<{ symbol: string; series: string }[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const call = async (url: string) => { try { return await (await apiRequest("GET", url)).json(); } catch (e: any) { const m = String(e.message || e); const j = m.match(/\{.*\}/); throw new Error(j ? JSON.parse(j[0]).error : "The fund search service could not be reached."); } };
  const search = async () => { if (!q.trim()) return; setMsg(null); setBusy("search"); try { setHits(await call(`/api/funds/search?q=${encodeURIComponent(q.trim())}`)); } catch (e: any) { setMsg({ ok: false, text: e.message }); } setBusy(null); };
  const add = async (sym: string) => {
    if (all.some((f: Fund) => f.id === sym)) { setMsg({ ok: false, text: `${sym} is already loaded.` }); return; }
    setMsg(null); setBusy(sym);
    try {
      const d: SecFund = await call(`/api/funds/holdings?ticker=${encodeURIComponent(sym)}`);
      const f = fundFromSec(d);
      setUploaded((u: Fund[]) => [...u, f]);
      const room = sel.length < MAX_FUNDS;
      if (room) setSel((s: string[]) => [...s, f.id]);
      setMsg({ ok: true, text: `${f.id} added: ${f.count.toLocaleString()} holdings from ${f.asof}.${room ? "" : ` Not selected, because ${MAX_FUNDS} funds are already selected.`}` });
    } catch (e: any) { setMsg({ ok: false, text: e.message }); }
    setBusy(null);
  };
  return (
    <section className="panel mb-4 p-4" data-testid="panel-sec-search">
      <div className="eyebrow mb-2">Find a fund in SEC filings</div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && search()} placeholder="Ticker of a US-registered fund or ETF, for example ARKF or SOXX"
          className="min-w-0 flex-1 rounded-md border bg-[#0c1117] px-3 py-2 text-[13.5px] outline-none focus:border-[var(--acc2)]" data-testid="input-fund-search" aria-label="Fund ticker" />
        <button className="btn btn-sec !py-2" onClick={search} disabled={!!busy} data-testid="button-fund-search">{busy === "search" ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}Search</button>
      </div>
      {hits && (hits.length ? (
        <ul className="mt-3 divide-y divide-[var(--line)]">{hits.map((h) => (
          <li key={h.symbol + h.series} className="flex items-center gap-3 py-2 text-[13px]" data-testid={`row-sec-${h.symbol}`}>
            <span className="mono w-[64px] font-semibold">{h.symbol}</span><span className="dim mono text-[11.5px]">SEC series {h.series}</span>
            <button className="btn btn-sec ml-auto !py-1.5 text-[12.5px]" onClick={() => add(h.symbol)} disabled={!!busy || all.some((f: Fund) => f.id === h.symbol)} data-testid={`button-add-${h.symbol}`}>
              {busy === h.symbol ? <><Loader2 size={13} className="animate-spin" />Reading filing…</> : all.some((f: Fund) => f.id === h.symbol) ? <><Check size={13} />Loaded</> : <><Plus size={13} />Add</>}</button>
          </li>))}</ul>
      ) : <p className="dim mt-2 text-[12.5px]">No fund ticker starts with "{q.trim().toUpperCase()}" in the SEC's fund list.</p>)}
      {msg && <div className={`mt-2 text-[12.5px] ${msg.ok ? "text-[var(--acc)]" : "text-[var(--red)]"}`} role={msg.ok ? "status" : "alert"} data-testid="text-sec-msg">{msg.text}</div>}
      <p className="dim mt-2 text-[11.5px]">Holdings come from the fund's latest public Form N-PORT on <a className="ext" href="https://www.sec.gov/edgar/search/" target="_blank" rel="noreferrer">SEC EDGAR</a>, which lags the report date by up to about two months. Holdings shared with GTEK reuse the agents' calls; the rest are screened by listing market or left open, the same as CSV uploads. Unit trusts such as SPY don't file N-PORT; upload their CSV instead.</p>
    </section>
  );
}

/* ---------------- funds ---------------- */
function FundsView(ctx: Ctx) {
  const { all, sel, setSel, setUploaded, uploaded, requested, setRequested } = ctx;
  const [err, setErr] = useState<string | null>(null);
  const toggle = (id: string) => setSel((s: string[]) => (s.includes(id) ? (s.length > 1 ? s.filter((x) => x !== id) : s) : s.length < MAX_FUNDS ? [...s, id] : s));
  const onFile = async (file: File) => {
    setErr(null);
    if (all.length >= MAX_FUNDS && sel.length >= MAX_FUNDS) { setErr(`You can compare up to ${MAX_FUNDS} funds. Deselect one first.`); return; }
    const id = (file.name.replace(/\.[^.]+$/, "").replace(/[^A-Za-z0-9]/g, "").slice(0, 6) || "FUND").toUpperCase() + (uploaded.length ? uploaded.length + 1 : "");
    const res = parseHoldings(await file.text(), id);
    if (typeof res === "string") { setErr(res); return; }
    setUploaded((u: Fund[]) => [...u, res]);
    setSel((s: string[]) => (s.length < MAX_FUNDS ? [...s, res.id] : s));
  };
  return (
    <div className="fade-in">
      <Title eyebrow="Inputs" title={`Choose up to ${MAX_FUNDS} funds`}>
        Seven funds are loaded from issuers' published daily holdings files. Holdings shared with GTEK reuse the agents' sourced calls; the rest are screened by listing market or flagged as not yet assessed.
      </Title>
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <span className="pill on" data-testid="text-selected-count">{sel.length} of {MAX_FUNDS} selected</span>
        <label className="btn btn-sec cursor-pointer !py-2 text-[13px]" data-testid="button-upload">
          <Upload size={14} />Upload holdings CSV
          <input type="file" accept=".csv,.txt,text/csv" className="hidden" onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])} data-testid="input-upload" />
        </label>
        <span className="dim text-[12px]">Columns: Name or Ticker, Weight, optional Currency. Parsed in your browser only.</span>
      </div>
      {err && <div className="panel2 mb-3 p-3 text-[13px] text-[var(--red)]" role="alert">{err}</div>}
      <SecSearch {...ctx} />
      <div className="grid gap-3 md:grid-cols-2">
        {all.map((f: Fund) => { const on = sel.includes(f.id); return (
          <div key={f.id} className={`panel p-4 ${on ? "" : "opacity-60"}`} style={{ borderColor: on ? "var(--acc2)" : undefined }} data-testid={`card-fund-${f.id}`}>
            <div className="flex items-start gap-3">
              <button onClick={() => toggle(f.id)} role="checkbox" aria-checked={on} aria-label={`Select ${f.id}`} data-testid={`check-fund-${f.id}`}
                className={`mt-0.5 flex h-5 w-5 flex-none items-center justify-center rounded border ${on ? "border-[var(--acc)] bg-[var(--acc)] text-[#04201d]" : ""}`}>{on && <Check size={13} />}</button>
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline gap-2"><span className="mono font-semibold">{f.id}</span><span className="truncate text-[13px]">{f.name}</span></div>
                <div className="dim mt-0.5 text-[11.5px]">{f.issuer} · {f.count.toLocaleString()} holdings · {f.asof}</div>
              </div>
            </div>
            <div className="mt-3 flex h-2.5 overflow-hidden rounded">
              {(["assessed", "screened", "open"] as Tier[]).map((t) => <i key={t} style={{ width: `${f.coverage[t]}%`, background: tierColor[t] }} title={`${tierLabel[t]} ${f.coverage[t].toFixed(1)}%`} />)}
            </div>
            <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11.5px]">
              {(["assessed", "screened", "open"] as Tier[]).map((t) => <span key={t} className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-sm" style={{ background: tierColor[t] }} /><span className="mut">{tierLabel[t]}</span><span className="mono">{f.coverage[t].toFixed(1)}%</span></span>)}
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-3 text-[12px]">
              {f.url ? <a className="ext inline-flex items-center gap-1" href={f.url} target="_blank" rel="noreferrer">Holdings file<ExternalLink size={11} /></a> : <span className="dim">{f.src}</span>}
              {f.coverage.open > 1 && (requested[f.id]
                ? <span className="tag t-unres" data-testid={`status-requested-${f.id}`}>Agent run requested for {f.counts.open.toLocaleString()} holdings</span>
                : <button className="pill" onClick={() => setRequested((r: any) => ({ ...r, [f.id]: true }))} data-testid={`button-request-${f.id}`}>Request agent run on {f.counts.open.toLocaleString()} open holdings</button>)}
            </div>
          </div>
        ); })}
      </div>
      <section className="panel2 mt-4 p-4 text-[12.5px]">
        <div className="eyebrow mb-2">How the screening rule was set</div>
        <p className="mut">Calibrated on GTEK holdings that also appear in these funds. Taiwan-listed: {T.calibration.TWD.observed.filter((o: any) => o[2][0] === 3).length} of {T.calibration.TWD.observed.length} were scored Environmental 3–3 by the agents, so unassessed Taiwan listings get 2–3. Mainland-listed: {T.calibration.CNY.observed.length} of {T.calibration.CNY.observed.length} scored Political 3–3. Hong Kong-listed: 1 assessed name (NetEase, 3–3), so the rule is held at 2–3. Every other lens stays open at 0–3.</p>
      </section>
    </div>
  );
}

/* ---------------- system ---------------- */
function SystemView({ funds, sat }: Ctx) {
  const ids = funds.map((f: Fund) => f.id);
  const rows = SHARED.map((s) => ({ ...s, hits: s.funds.filter(([f]) => ids.includes(f)) })).filter((s) => s.hits.length >= 2).sort((a, b) => b.hits.length - a.hits.length || b.hits.reduce((x, y) => x + y[1], 0) - a.hits.reduce((x, y) => x + y[1], 0));
  const gn = (t: string) => holdings.find((h) => h.ticker === t)?.name ?? t;
  const atLeastMod = funds.filter((f: Fund) => sat.res[f.id].lo >= 15).length;
  const open = funds.filter((f: Fund) => !sat.judg[f.id].narrowed).length;
  return (
    <div className="fade-in">
      <Title eyebrow="System view" title="Where the same exposures sit in several funds">
        Assessed holdings held by two or more selected funds. Common holdings are one channel for correlated losses and crowded selling. Weights are percent of each fund's net assets.
      </Title>
      <div className="mb-4 grid gap-3 sm:grid-cols-3">
        <div className="panel p-4"><div className="eyebrow">Floor at least moderate</div><div className="mono mt-1 text-xl">{atLeastMod} of {funds.length}</div><div className="dim text-[12px]">funds with a confirmed floor of 15 or more</div></div>
        <div className="panel p-4"><div className="eyebrow">Cannot yet be narrowed</div><div className="mono mt-1 text-xl">{open} of {funds.length}</div><div className="dim text-[12px]">funds whose range spans light to heavy</div></div>
        <div className="panel p-4"><div className="eyebrow">Shared assessed holdings</div><div className="mono mt-1 text-xl">{rows.length}</div><div className="dim text-[12px]">held by two or more selected funds</div></div>
      </div>
      <section className="panel overflow-x-auto p-4">
        <table className="w-full min-w-[720px] text-[12.5px]" data-testid="table-shared">
          <thead><tr className="dim text-left text-[11.5px]"><th className="pb-2 font-medium">Holding</th><th className="pb-2 font-medium">GTEK call</th>{ids.map((id: string) => <th key={id} className="mono pb-2 text-right font-medium">{id}</th>)}<th className="pb-2 text-right font-medium">Funds</th></tr></thead>
          <tbody>
            {rows.map((s) => (
              <tr key={s.t} className="border-t border-[var(--line)]">
                <td className="py-2 pr-3">{gn(s.t)} <span className="mono dim text-[11px]">{s.t}</span></td>
                <td className="pr-3"><span className={`tag ${s.status === "unresolved" ? "t-unres" : s.dir === "downside" ? "t-down" : s.dir === "mixed" ? "t-mix" : "t-up"}`}>{s.status === "unresolved" ? "Unresolved" : cap(s.dir)}</span></td>
                {ids.map((id: string) => { const h = s.funds.find(([f]) => f === id); return <td key={id} className="mono text-right" style={{ background: h ? `rgba(240,113,103,${Math.min(h[1] / 6, 1) * 0.45})` : undefined }}>{h ? h[1].toFixed(2) : <span className="dim">·</span>}</td>; })}
                <td className="mono text-right">{s.hits.length}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {!rows.length && <p className="dim text-[13px]">Select at least two funds that share GTEK holdings.</p>}
        <p className="dim mt-3 text-[11.5px]">Fund assets under management are not loaded, so this view shows overlap, not dollars at risk. Adding fund sizes would turn the shading into dollar concentration.</p>
      </section>
    </div>
  );
}

/* ---------------- animate ---------------- */
function AnimateView({ funds, on, sat }: Ctx) {
  const [mode, setMode] = useState<"system" | "chain">("system");
  const [basis, setBasis] = useState<0 | 1>(0);
  const [ref, w] = useSize<HTMLDivElement>();
  const width = Math.max(760, w - (w >= 1024 ? 320 : 0) - 30);
  const g = useMemo(() => {
    const nodes: FNode[] = []; const links: FLink[] = [];
    if (mode === "system") {
      const act = activeLenses(on);
      SHOCKS.filter((s) => on[s.id]).forEach((s) => nodes.push({ id: "s:" + s.id, label: s.short, color: s.color }));
      const drivers: Record<string, FNode> = {};
      funds.forEach((f: Fund) => {
        nodes.push({ id: "f:" + f.id, label: f.id, color: "#c9d4df" });
        SHOCKS.filter((s) => on[s.id]).forEach((s) => { const v = sat.res[f.id].by[s.id][basis]; if (v > 0.005) links.push({ source: "s:" + s.id, target: "f:" + f.id, value: v, color: s.color, phase: 0, caption: `${s.short} adds ${v.toFixed(2)} ${basis ? "ceiling" : "floor"} points to ${f.id}.` }); });
        const pts = f.rows.map((r) => ({ r, v: rowPts(r, act)[basis] })).filter((x) => x.v > 0.005).sort((a, b) => b.v - a.v);
        const top = pts.filter((x) => !x.r.group && x.r.tier !== "open").slice(0, 3); const restV = pts.filter((x) => !top.includes(x)).reduce((a, x) => a + x.v, 0);
        top.forEach(({ r, v }) => {
          const id = "d:" + r.t; const nm = holdings.find((h) => h.ticker === r.t)?.name ?? r.n1.replace(/\b(INC|CORP|LTD|CO|HOLDINGS?|GROUP|A|H|SE|PLC)\b\.?/gi, "").replace(/\s+/g, " ").trim();
          drivers[id] = { id, label: nm.length > 22 ? nm.slice(0, 21) + "…" : nm, color: r.tier === "assessed" ? "#4fd1c5" : "#b392f0" };
          links.push({ source: "f:" + f.id, target: id, value: v, color: r.tier === "assessed" ? "#4fd1c5" : "#b392f0", phase: 1, caption: `In ${f.id}, ${nm} carries ${v.toFixed(2)} points (${tierLabel[r.tier].toLowerCase()}, ${r.w.toFixed(2)}% of net assets).` });
        });
        if (restV > 0.005) { drivers["d:rest"] = { id: "d:rest", label: "All other holdings", color: "#3a4856" }; links.push({ source: "f:" + f.id, target: "d:rest", value: restV, color: "#3a4856", phase: 2, caption: `${f.id}'s remaining holdings carry ${restV.toFixed(2)} points together${basis ? ", mostly from holdings not yet assessed" : ""}.` }); }
      });
      nodes.push(...Object.values(drivers));
      return { nodes, links, phases: ["Where each shock lands", "Which named holdings carry it", "Everything else"] };
    }
    const top = [...holdings].sort((a, b) => b.pts[basis] - a.pts[basis]).slice(0, 10);
    nodes.push({ id: "event", label: "Taiwan chips lost", color: "#e6edf3" });
    ["TEC", "POL", "ECO", "ENV"].forEach((l) => nodes.push({ id: l, label: lensName[l], color: lensColor[l] }));
    const eff: Record<string, string> = { "E-TEC-SUPPLY": "Taiwan supply lost", "E-TEC-REBUILD": "Rebuild elsewhere", "E-POL-SANCTION": "Sanctions, controls", "E-ECO-DEMAND": "Recession demand", "E-ECO-PRICE": "Scarcity pricing", "E-ENV-ASSET": "Facilities destroyed" };
    Object.entries(eff).forEach(([id, label]) => nodes.push({ id, label, color: lensColor[effectLens(id)] }));
    top.forEach((h) => nodes.push({ id: h.id, label: h.name, color: h.status === "unresolved" ? "#5b6b7c" : "#c9d4df" }));
    nodes.push({ id: "others", label: `${holdings.length - top.length} other holdings`, color: "#3a4856" });
    const acc: Record<string, number> = {};
    const add = (s: string, t: string, v: number) => { const k = s + "|" + t; acc[k] = (acc[k] || 0) + v; };
    holdings.forEach((h) => { const v = h.pts[basis]; if (!v || !h.eff.length) return; const tgt = top.includes(h) ? h.id : "others"; h.eff.forEach((e) => { const p = v / h.eff.length; add("event", effectLens(e), p); add(effectLens(e), e, p); add(e, tgt, p); }); });
    const nm = (id: string) => nodes.find((n) => n.id === id)?.label ?? id;
    Object.entries(acc).forEach(([k, v]) => { const [s, t] = k.split("|"); const ph = s === "event" ? 0 : ["TEC", "POL", "ECO", "ENV"].includes(s) ? 1 : 2;
      links.push({ source: s, target: t, value: v, phase: ph, color: ph === 0 ? lensColor[t] : ph === 1 ? lensColor[s] : lensColor[effectLens(s)], caption: ph === 0 ? `The event reaches GTEK through the ${nm(t)} lens: ${v.toFixed(2)} points.` : ph === 1 ? `${nm(s)} works through "${nm(t)}": ${v.toFixed(2)} points.` : `"${nm(s)}" lands on ${nm(t)}: ${v.toFixed(2)} points.` }); });
    return { nodes, links, phases: ["Lens", "Effect", "Holding"] };
  }, [mode, basis, funds, on, sat]);
  const height = mode === "system" ? Math.max(460, funds.length * 64) : 560;
  return (
    <div className="fade-in" ref={ref}>
      <Title eyebrow="Animation" title="Watch the impact travel, largest flows first">
        Each step draws one flow. Stages run left to right; within a stage the biggest flow goes first, so the order is the priority list for follow-up.
      </Title>
      <div className="mb-3 flex flex-wrap gap-2">
        <button className={`pill ${mode === "system" ? "on" : ""}`} onClick={() => setMode("system")} data-testid="button-mode-system">Shocks → funds → holdings</button>
        <button className={`pill ${mode === "chain" ? "on" : ""}`} onClick={() => setMode("chain")} data-testid="button-mode-chain">GTEK causal chain</button>
        <span className="mx-1 hidden w-px bg-[var(--line2)] sm:block" />
        <button className={`pill ${basis === 0 ? "on" : ""}`} onClick={() => setBasis(0)} data-testid="button-basis-floor">Confirmed floor</button>
        <button className={`pill ${basis === 1 ? "on" : ""}`} onClick={() => setBasis(1)} data-testid="button-basis-ceiling">Could reach</button>
      </div>
      {g.links.length ? <FlowAnimator nodes={g.nodes} links={g.links} phases={g.phases} width={width} height={height} /> : <div className="panel p-6 text-[13px] mut">Switch on at least one assessed shock on the Scenario tab.</div>}
    </div>
  );
}

/* ---------------- tradecraft ---------------- */
function TradecraftView({ funds, on, sat, queued }: Ctx) {
  const [fid, setFid] = useState<string>(funds[0]?.id);
  const f = funds.find((x: Fund) => x.id === fid) ?? funds[0];
  const A = sat.achs[f.id];
  const issues = D.review.issues as any[];
  const inds = (D.indicators as any[]).filter((i) => i.effect_ids.some((e: string) => SHOCKS.some((s) => on[s.id] && s.effects.includes(e))));
  return (
    <div className="fade-in">
      <Title eyebrow="Structured analytic techniques" title="The checks behind every judgment">
        These techniques re-run automatically whenever you change a shock or a fund. Wording follows ICD 203: likelihood terms for judgments, and confidence stated separately, never in the same sentence.
      </Title>
      <div className="mb-4 flex flex-wrap items-center gap-2 text-[12px]"><Activity size={13} className="text-[var(--acc)]" /><span className="mut">Last run {sat.at.toLocaleTimeString()} · {sat.ms.toFixed(1)} ms · {funds.length} funds · {SHOCKS.filter((s) => on[s.id]).length} shocks · {queued.length} queued</span></div>
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="panel p-4" data-testid="sat-kac">
          <div className="eyebrow mb-2">1 · Key assumptions check</div>
          <ul className="space-y-2 text-[12.5px]">{assumptions.map((a, i) => (
            <li key={i} className="grid grid-cols-[110px_1fr] gap-2"><span className={`tag self-start text-center ${a.kind === "user_stipulation" ? "t-neutral" : a.kind === "method" ? "t-unres" : "t-mix"}`}>{a.kind === "user_stipulation" ? "Stipulated" : a.kind === "method" ? "Method" : "Analyst"}</span><span className="mut">{a.text}</span></li>
          ))}</ul>
        </section>
        <section className="panel p-4" data-testid="sat-ach">
          <div className="mb-2 flex items-center gap-2"><div className="eyebrow">2 · Competing hypotheses</div>
            <select value={f.id} onChange={(e) => setFid(e.target.value)} className="ml-auto rounded border bg-[#0c1117] px-2 py-1 text-xs" data-testid="select-ach-fund" aria-label="Fund">{funds.map((x: Fund) => <option key={x.id}>{x.id}</option>)}</select></div>
          <table className="w-full text-[12px]"><thead><tr className="dim text-left text-[11px]"><th className="pb-1.5 font-medium">Evidence</th>{HYP.map((h) => <th key={h.id} className="pb-1.5 text-center font-medium">{h.label}</th>)}</tr></thead>
            <tbody>{A.ev.map((e: any, i: number) => <tr key={i} className="border-t border-[var(--line)]"><td className="py-1.5 pr-2 mut">{e.e}</td>{e.cells.map((c: string, j: number) => <td key={j} className="text-center"><span className={`tag ${c === "I" ? "t-down" : c === "C" ? "t-up" : "t-unres"}`}>{c}</span></td>)}</tr>)}
              <tr className="border-t border-[var(--line2)]"><td className="py-1.5 font-semibold">Inconsistencies</td>{A.inc.map((n: number, j: number) => <td key={j} className="mono text-center">{n}</td>)}</tr></tbody></table>
          <p className="mt-2 text-[12.5px]">Surviving: <b>{A.survivors.join(", ")}</b>. <span className="dim">ACH keeps the hypotheses with the fewest inconsistencies; consistency alone does not prove one.</span></p>
        </section>
        <section className="panel overflow-x-auto p-4 lg:col-span-2" data-testid="sat-futures">
          <div className="eyebrow mb-2">3 · Alternative futures: every shock combination</div>
          <table className="w-full min-w-[680px] text-[12px]"><thead><tr className="dim text-left text-[11px]"><th className="pb-1.5 font-medium">Combination</th>{funds.map((x: Fund) => <th key={x.id} className="mono pb-1.5 text-right font-medium">{x.id}</th>)}</tr></thead>
            <tbody>{sat.futures.map(({ c, r }: any, i: number) => { const cur = SHOCKS.every((s) => !!c[s.id] === !!on[s.id]); return (
              <tr key={i} className={`border-t border-[var(--line)] ${cur ? "tsel" : ""}`}><td className="py-1.5 pr-3">{comboLabel(c)}{cur && <span className="tag t-up ml-2">Current</span>}</td>
                {funds.map((x: Fund) => <td key={x.id} className="mono whitespace-nowrap text-right">{r[x.id].lo.toFixed(1)}–{r[x.id].hi.toFixed(1)}</td>)}</tr>
            ); })}</tbody></table>
        </section>
        <section className="panel p-4" data-testid="sat-indicators">
          <div className="eyebrow mb-2">4 · Indicators and signposts</div>
          <ul className="space-y-2.5 text-[12.5px]">{inds.map((i: any, k: number) => <li key={k}><div>{i.observation}</div><div className="dim">{i.why_it_matters}</div></li>)}
            {queued.map((q: Queued) => <li key={q.id} className="dim">{q.label}: indicators will be set when the agents assess this shock.</li>)}
            {!inds.length && !queued.length && <li className="dim">No indicators for the current combination.</li>}</ul>
        </section>
        <section className="panel p-4" data-testid="sat-redteam">
          <div className="eyebrow mb-2">5 · Red team: independent reviewer</div>
          <p className="mut mb-2 text-[12.5px]">Verdict {D.review.verdict}; {issues.length} minor issues, none changing the headline.</p>
          <ul className="space-y-2 text-[12px]">{issues.slice(0, 4).map((i, k) => <li key={k} className="border-l-2 border-[var(--line2)] pl-2"><div>{i.rule}</div><div className="dim">{i.correction}</div></li>)}</ul>
        </section>
        <section className="panel p-4" data-testid="sat-premortem">
          <div className="eyebrow mb-2">6 · Premortem: where we are most likely wrong</div>
          <p className="mut mb-2 text-[12.5px]">Unassessed holdings whose open calls could move a fund's floor the most if they resolve against it.</p>
          <ul className="text-[12px]">{sat.pre.map((p: any, k: number) => <li key={k} className="grid grid-cols-[48px_1fr_auto] gap-2 border-t border-[var(--line)] py-1.5"><span className="mono">{p.fund}</span><span className="truncate">{p.name} <span className="dim">· {p.w.toFixed(2)}%</span></span><span className="mono">up to +{p.swing.toFixed(2)}</span></li>)}</ul>
        </section>
        <section className="panel p-4" data-testid="sat-quality">
          <div className="eyebrow mb-2">7 · Quality of information</div>
          <ul className="text-[12px]">{funds.map((x: Fund) => { const c = sat.conf[x.id]; return <li key={x.id} className="grid grid-cols-[48px_86px_1fr] gap-2 border-t border-[var(--line)] py-1.5"><span className="mono">{x.id}</span><span className={`tag self-start text-center ${confTag(c.level)}`}>{cap(c.level)}</span><span className="mut">{c.why}</span></li>; })}</ul>
        </section>
        <section className="panel2 p-4 lg:col-span-2">
          <div className="eyebrow mb-2">Likelihood terms (ICD 203)</div>
          <div className="flex flex-wrap gap-1.5">{ICD_SCALE.map(([t, p]) => <span key={t} className="pill"><b className="font-semibold text-[var(--tx)]">{t}</b> <span className="mono">{p}</span></span>)}</div>
          <p className="dim mt-2 text-[11.5px]">The desk's rule: a floor at or above a grade threshold from agent-assessed rows reads "very likely"; from screened rows, "likely". A range spanning thresholds is reported as not yet narrowed. Confidence is high, moderate or low, based on assessed coverage and unresolved share. Terms from <a className="ext" href="https://www.dni.gov/files/documents/ICD/ICD-203.pdf" target="_blank" rel="noreferrer">ICD 203</a>.</p>
        </section>
      </div>
    </div>
  );
}

/* ---------------- FSOC brief ---------------- */
function BriefView({ funds, on, sat, queued }: Ctx) {
  const sorted = [...funds].sort((a: Fund, b: Fund) => sat.res[b.id].lo - sat.res[a.id].lo);
  const narrowed = sorted.filter((f) => sat.judg[f.id].narrowed);
  const open = sorted.filter((f) => !sat.judg[f.id].narrowed);
  const lead = narrowed[0];
  return (
    <div className="fade-in">
      <div className="mb-4 flex flex-wrap items-center gap-3"><div><div className="eyebrow mb-1">FSOC staff brief · draft</div><h1 className="text-xl font-semibold">{comboLabel(on)}: exposure across {funds.length} funds</h1></div>
        <button className="btn btn-sec ml-auto !py-2 text-[13px]" onClick={() => window.print()} data-testid="button-print"><Printer size={14} />Print</button></div>
      <article className="paper tbrief rounded-[10px] p-6 text-[14px] leading-6 md:p-8" data-testid="brief-fsoc">
        <h2 className="mb-2 text-[15px] font-semibold">Bottom line</h2>
        <p data-testid="text-bluf">{lead ? `${sat.judg[lead.id].text} ` : ""}{narrowed.length > 1 ? `${narrowed.slice(1).map((f) => f.id).join(", ")} ${narrowed.length > 2 ? "also have floors that settle" : "also has a floor that settles"} a grade. ` : ""}{open.length ? `For ${open.map((f) => f.id).join(", ")}, the evidence does not yet narrow the range, because most of their holdings have not been assessed.` : ""}</p>
        {lead && <p className="mt-2">We have {sat.conf[lead.id].level} confidence in the {lead.id} judgment. {sat.conf[lead.id].why}</p>}
        <h2 className="mb-2 mt-5 text-[15px] font-semibold">Key judgments</h2>
        <ol className="list-decimal space-y-2 pl-5">
          {sorted.map((f) => { const r = sat.res[f.id]; return (
            <li key={f.id}><b>{f.id}</b>: {sat.judg[f.id].text} Floor {r.lo.toFixed(1)}, ceiling {r.hi.toFixed(1)} index points; {r.nav.toFixed(1)}% of net assets confirmed exposed. Confidence is {sat.conf[f.id].level}.</li>
          ); })}
        </ol>
        <h2 className="mb-2 mt-5 text-[15px] font-semibold">What would change these judgments</h2>
        <ul className="list-disc space-y-1 pl-5">
          {(D.indicators as any[]).map((i, k) => <li key={k}>{i.observation}</li>)}
          {sat.pre.slice(0, 3).map((p: any, k: number) => <li key={"p" + k}>An agent assessment of {p.name} in {p.fund} ({p.w.toFixed(2)}% of net assets) could raise that fund's floor by up to {p.swing.toFixed(1)} points.</li>)}
        </ul>
        <h2 className="mb-2 mt-5 text-[15px] font-semibold">Gaps and limits</h2>
        <ul className="list-disc space-y-1 pl-5">
          <li>Fund sizes are not loaded, so funds are ranked by index points, not dollars at risk.</li>
          {queued.length > 0 && <li>{queued.length} added shock{queued.length > 1 ? "s are" : " is"} queued and not yet assessed: {queued.map((q: Queued) => q.label).join("; ")}.</li>}
          <li>Holdings outside GTEK are screened by listing market only; issuer-level evidence is needed to resolve them.</li>
          <li>The scenario is stipulated. These judgments describe exposure if it happens, not how likely it is to happen.</li>
        </ul>
        <p className="mt-5 text-[12px] opacity-70">Sources: GTEK agent run with reviewer pass; daily holdings files from <a href={SSGA} target="_blank" rel="noreferrer" className="underline">State Street Global Advisors</a> ({FUNDS[1].asof}). Likelihood terms follow <a href="https://www.dni.gov/files/documents/ICD/ICD-203.pdf" target="_blank" rel="noreferrer" className="underline">ICD 203</a>.</p>
      </article>
    </div>
  );
}
