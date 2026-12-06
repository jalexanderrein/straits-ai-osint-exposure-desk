import GlobeReel from "@/components/cw/GlobeReel";
import AnalystReel from "@/components/cw/AnalystReel";
import { useEffect, useState } from "react";
import { Link, useLocation } from "wouter";
import { ArrowRight, Command } from "lucide-react";
import { GTEK, lensColor } from "@/lib/data";
const { D, metrics, holdings, sources } = GTEK;
const byContribution = [...holdings].sort((a, b) => (b.pts[0] + b.pts[1]) - (a.pts[0] + a.pts[1]));

const PROMPT = "China strikes Taiwan; no Taiwan-made chips for five years";

function Typer() {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (n >= PROMPT.length) return;
    const t = setTimeout(() => setN(n + 1), 28);
    return () => clearTimeout(t);
  }, [n]);
  return <span>{PROMPT.slice(0, n)}</span>;
}

function Preview() {
  const top = byContribution.slice(0, 4);
  const med = holdings.find((h) => h.id === "H-2454")!;
  const lanes = [
    { k: "TEC", t: "Taiwan supply lost", x: 196, y: 40 },
    { k: "POL", t: "Sanctions, export controls", x: 196, y: 108 },
    { k: "ECO", t: "Recession and pricing", x: 196, y: 176 },
    { k: "ENV", t: "Facilities destroyed", x: 196, y: 244 },
  ];
  return (
    <div className="panel relative overflow-hidden" data-testid="preview">
      <div className="flex items-center gap-2 border-b px-4 py-2.5 text-xs"><span className="h-2.5 w-2.5 rounded-full bg-[#2a3846]" /><span className="h-2.5 w-2.5 rounded-full bg-[#2a3846]" /><span className="h-2.5 w-2.5 rounded-full bg-[#2a3846]" /><span className="mono dim ml-3">GTEK · causal chain</span></div>
      <div className="grid grid-cols-3 gap-2 border-b p-3">
        {[[`${metrics.index_bounds.low.toFixed(1)}–${metrics.index_bounds.high.toFixed(1)}`, "Exposure index"], [`${metrics.confirmed_count} / 56`, "Confirmed stocks"], [`${metrics.exposed_nav_pct_bounds.low.toFixed(1)}%`, "NAV confirmed exposed"]].map(([v, l]) => (
          <div key={l} className="panel2 px-3 py-2"><div className="mono text-[17px] font-semibold">{v}</div><div className="dim text-[11px]">{l}</div></div>
        ))}
      </div>
      <div className="relative">
        <svg viewBox="0 0 600 290" className="block w-full" role="img" aria-label="Event flows through four PESTEL lenses to the largest GTEK holdings">
          <rect x="14" y="118" width="120" height="46" rx="8" fill="#141b24" stroke="#2a3846" />
          <text x="74" y="138" textAnchor="middle" fill="#e6edf3" fontSize="12" fontWeight="600">Strike on Taiwan</text>
          <text x="74" y="154" textAnchor="middle" fill="#6b7b8c" fontSize="10">5-year chip loss</text>
          {lanes.map((l, i) => (
            <g key={l.k}>
              <path d={`M134 141 C 165 141, 165 ${l.y + 14}, ${l.x} ${l.y + 14}`} stroke={lensColor[l.k]} strokeOpacity=".75" strokeWidth={6 - i * 1.1} fill="none" />
              <rect x={l.x} y={l.y} width="150" height="28" rx="6" fill="#141b24" stroke={lensColor[l.k]} strokeOpacity=".6" />
              <text x={l.x + 10} y={l.y + 18} fill="#e6edf3" fontSize="11">{l.t}</text>
            </g>
          ))}
          {top.map((h, i) => {
            const y = 44 + i * 62;
            return (
              <g key={h.id}>
                {lanes.slice(0, i === 3 ? 2 : 3).map((l, j) => <path key={j} d={`M346 ${l.y + 14} C 380 ${l.y + 14}, 380 ${y + 8}, 420 ${y + 8}`} stroke={lensColor[l.k]} strokeOpacity=".35" strokeWidth="2.2" fill="none" />)}
                <rect x="420" y={y - 8} width="166" height="32" rx="6" fill={h.id === "H-2454" ? "rgba(79,209,197,.08)" : "#141b24"} stroke={h.id === "H-2454" ? "#4fd1c5" : "#2a3846"} />
                <text x="432" y={y + 12} fill="#e6edf3" fontSize="11.5" fontWeight="600">{h.name}</text>
                <text x="576" y={y + 12} textAnchor="end" fill="#9aa8b7" fontSize="10.5" fontFamily="JetBrains Mono">{h.w.toFixed(1)}%</text>
              </g>
            );
          })}
        </svg>
        <div className="mx-3 mb-3 rounded-lg border border-[rgba(79,209,197,.4)] bg-[#0f1a1c] p-3 text-[12.5px]" data-testid="preview-why">
          <div className="flex items-center gap-2"><span className="tag t-down">Downside</span><b>Why {med.name}</b><span className="mono dim ml-auto text-[11px]">{med.pts[0].toFixed(2)}–{med.pts[1].toFixed(2)} pts</span></div>
          <p className="mut mt-1.5">{med.mech}</p>
        </div>
      </div>
    </div>
  );
}

export default function Landing() {
  const [, nav] = useLocation();
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); nav("/app/run"); } };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [nav]);
  const nSrc = Object.keys(sources).length;
  const flow = [
    ["Ask", "Describe the event in a sentence. The scenario agent freezes the question and lists what you stipulated versus what it assumed."],
    ["Route", "History and PESTEL routing decide which lenses matter and by how much. Here: technology 35%, political 25%, economic 25%, environment 15%."],
    ["Trace", `Specialists turn each lens into effects; every holding gets a yes, no or unknown call on every effect, with a dated source. ${holdings.length} holdings, ${D.effects.length} effects, ${nSrc} sources.`],
    ["Challenge", `An independent reviewer rebuilds the headline from the rows and sends issues back. This run: ${D.review.issues.length} minor issues, then a pass.`],
    ["Brief", "One page for the board, a management report, and a technical record with every formula and ID."],
  ];
  return (
    <div className="scroll h-full">
      <header className="mx-auto flex max-w-[1240px] items-center gap-6 px-5 py-5 md:px-8">
        <Link href="/" className="flex items-center gap-2 font-bold" data-testid="link-logo"><span className="logo-mark" aria-hidden /><span className="whitespace-nowrap">straits.ai<span className="hidden font-medium sm:inline" style={{ color: "var(--mut, #9aa7b4)" }}> OSINT Exposure Desk</span></span></Link>
        <nav className="mut ml-auto hidden gap-6 text-[13.5px] md:flex"><a href="#how" className="hover:text-white">How it works</a><a href="#evidence" className="hover:text-white">Evidence standard</a><Link href="/app/brief" className="hover:text-white">Sample brief</Link><Link href="/treasury/scenario" className="hover:text-white" data-testid="link-treasury">Treasury edition</Link></nav>
        <Link href="/treasury/scenario" className="btn btn-pri ml-auto !px-3 !py-2 text-[13px] md:ml-0" data-testid="link-treasury-header">Treasury desk</Link>
        <Link href="/app/chain" className="btn btn-sec !py-2 text-[13px]" data-testid="link-open-app"><span className="hidden sm:inline">Open the app</span><span className="sm:hidden">App</span></Link>
      </header>

      <section className="mx-auto grid max-w-[1240px] items-center gap-10 px-5 pb-16 pt-8 md:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)] lg:pt-14">
        <div className="min-w-0">
          <div className="eyebrow">Analyst department in your pocket · scenario exposure for funds</div>
          <h1 className="serif mt-4 text-[44px] leading-[1.04] md:text-[64px]">See how a world event reaches your portfolio.</h1>
          <p className="mut mt-5 max-w-[520px] text-[17px]">Type an event. Agents trace it through every holding, cite the evidence for each step, and a reviewer challenges the result before you see it.</p>
          <button onClick={() => nav("/app/run")} className="panel mt-7 flex w-full max-w-[540px] items-center gap-3 px-4 py-3.5 text-left hover:border-[var(--acc2)]" data-testid="button-scenario-input">
            <span className="mono dim text-xs">GTEK</span><span className="flex-1 truncate text-[14.5px]"><Typer /><span className="caret" /></span>
            <span className="kbd hidden items-center gap-0.5 sm:inline-flex"><Command size={11} />K</span>
          </button>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button onClick={() => nav("/app/run")} className="btn btn-pri" data-testid="button-run">Run this scenario <ArrowRight size={16} /></button>
            <Link href="/app/brief" className="btn btn-sec" data-testid="link-brief">Read the brief</Link>
          </div>
          <p className="dim mt-3 text-xs">The demo replays a saved run on Goldman Sachs' GTEK ETF, holdings as of {D.fund.asof}.</p>
        </div>
        <Preview />
      </section>

      <section id="reel" className="mx-auto max-w-[1240px] px-5 pb-16 md:px-8">
        <div className="eyebrow">In 40 seconds</div>
        <h2 className="serif mt-3 max-w-[760px] text-[34px] leading-tight md:text-[42px]">Watch one event become three shocks, and three shocks reach your funds.</h2>
        <div className="mt-8"><GlobeReel /></div>
      </section>

      <section id="analyst" className="mx-auto max-w-[1240px] px-5 pb-16 md:px-8">
        <div className="eyebrow">An analyst in your pocket</div>
        <h2 className="serif mt-3 max-w-[820px] text-[34px] leading-tight md:text-[42px]">A quant, a financial analyst and a policy analyst, working one question together.</h2>
        <p className="mut mt-3 max-w-[680px] text-[15.5px]">Six PESTEL specialists read the politics. Four financial subagents run the published formulas. A reviewer checks the arithmetic before you see it.</p>
        <div className="mt-8"><AnalystReel /></div>
      </section>

      <section id="how" className="border-y" style={{ background: "#0c1117" }}>
        <div className="mx-auto max-w-[1240px] px-5 py-16 md:px-8">
          <div className="eyebrow">How it works</div>
          <h2 className="serif mt-3 max-w-[720px] text-[34px] leading-tight md:text-[42px]">From one sentence to a reviewed answer, in five steps you can audit.</h2>
          <ol className="mt-10 grid gap-0 lg:grid-cols-5">
            {flow.map(([t, b], i) => (
              <li key={t} className="relative border-l border-[var(--line2)] py-2 pl-5 pr-4 pb-8 lg:border-l-0 lg:border-t lg:pl-0 lg:pt-6">
                <span className="absolute -left-[5px] top-3 h-[9px] w-[9px] rounded-full lg:-top-[5px] lg:left-0" style={{ background: i === 3 ? "var(--vio)" : "var(--acc)" }} />
                <div className="mono dim text-[11px]">0{i + 1}</div>
                <div className="mt-1 text-[17px] font-semibold">{t}</div>
                <p className="mut mt-1.5 text-[13.5px]">{b}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section id="evidence" className="mx-auto grid max-w-[1240px] gap-10 px-5 py-16 md:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div>
          <div className="eyebrow">Evidence standard</div>
          <h2 className="serif mt-3 text-[34px] leading-tight md:text-[42px]">Unknown stays unknown.</h2>
          <p className="mut mt-4 max-w-[520px] text-[15.5px]">When a filing does not show the exposure, the holding is marked unresolved and widens the range instead of being guessed. That is why GTEK reads {metrics.index_bounds.low.toFixed(1)} to {metrics.index_bounds.high.toFixed(1)}, not a single falsely precise number.</p>
        </div>
        <div className="grid grid-cols-2 gap-3">
          {[[`${holdings.length}`, "holdings called on every effect"], [`${nSrc}`, "dated sources with locators"], [`${metrics.unresolved_count}`, "holdings left unresolved, on purpose"], ["4", "sensitivity cases recomputed"]].map(([v, l]) => (
            <div key={l} className="panel p-5"><div className="mono text-[30px] font-semibold">{v}</div><div className="mut mt-1 text-[13px]">{l}</div></div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-[1240px] px-5 pb-16 md:px-8">
        <div className="panel flex flex-col items-start gap-5 p-8 md:flex-row md:items-center md:p-10">
          <div><h2 className="serif text-[30px] leading-tight md:text-[36px]">Walk the GTEK case end to end.</h2><p className="mut mt-2">Replay the run, follow the chain, test the weights and read the brief.</p></div>
          <button onClick={() => nav("/app/run")} className="btn btn-pri md:ml-auto" data-testid="button-cta">Start the replay <ArrowRight size={16} /></button>
        </div>
      </section>

      <footer className="border-t">
        <div className="dim mx-auto flex max-w-[1240px] flex-wrap gap-x-6 gap-y-2 px-5 py-6 text-xs md:px-8">
          <span>straits.ai OSINT Exposure Desk · Analyst department in your pocket</span><span>Analysis aid, not investment advice.</span><span>Fund data: {D.fund.issuer}, {D.fund.asof}.</span><Link href="/treasury/scenario" className="hover:text-white md:hidden" data-testid="link-treasury-footer">Treasury edition</Link>
        </div>
      </footer>
    </div>
  );
}
