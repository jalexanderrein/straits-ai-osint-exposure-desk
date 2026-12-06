import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "wouter";
import { Play, Pause, ArrowRight } from "lucide-react";
import { GTEK, lensColor, lensName } from "@/lib/data";
const { D } = GTEK;
import { FUNDS, ALL_ON, calc, judgment, confidence } from "@/lib/treasury";

/* "Analyst in your pocket" reel. Every figure shown comes from the saved GTEK run,
   the Financial Analyst literature review (formula IDs), or the treasury calculator. */
const DUR = 49;
const Q = "What happens to my funds if China launches a nuclear strike on Taiwan and no Taiwan-made chips ship for five years?";
const SCENES = [
  { t: 0, title: "Ask in plain words", body: "Type the event the way you would brief a colleague. The scenario agent freezes the question and separates what you stipulated from what it had to assume." },
  { t: 7, title: "Six policy specialists fan out", body: "Political, economic, social, technological, environmental and legal specialists each trace the event. Lens weights come from routing against historical analogs, not a fixed template." },
  { t: 14, title: "A financial analyst behind them", body: "The Financial Analyst agent runs four subagents on the holdings the specialists flag: accounting, treasury, trading and forecasting. Each check uses a published formula." },
  { t: 21, title: "Formulas you can audit", body: "There is no black-box model. The headline is plain arithmetic over cited severities, and every financial check traces to a named paper, so anyone can recompute it." },
  { t: 28, title: "Judgment in tradecraft language", body: "Findings use the probability terms of ICD 203, with confidence stated in a separate sentence. Seven structured analytic techniques run in the background." },
  { t: 35, title: "Challenged before you see it", body: "An independent reviewer rebuilds the headline from the rows and sends issues back to the agents. Nothing is released until it passes." },
  { t: 42, title: "In your pocket", body: "Install it on your phone from the browser, or ship it to iPhone through TestFlight and the App Store. The same desk, the same audit trail." },
];
const SUBS = [
  { id: "6F1", name: "Accounting", f: ["Altman Z-score (ACC-02)", "Piotroski F-score (ACC-03)", "Beneish M-score (ACC-01)"] },
  { id: "6F2", name: "Treasury", f: ["Cash conversion cycle (TRE-01)", "Liquidity runway (TRE-06)", "Hedging framework (TRE-09)"] },
  { id: "6F3", name: "Trading", f: ["Amihud illiquidity (TRD-01)", "Turbulence index (TRD-05)", "Expected shortfall (TRD-13)"] },
  { id: "6F4", name: "Forecasting", f: ["Mean absolute scaled error (FOR-01)", "Profit mean reversion (FOR-03)", "Supply-shock haircut (FOR-06)"] },
];
const FORMULAS = [
  { k: "Exposure index", e: "I = Σₕ wₕ · Σₖ cₖ · sₕₖ / 3", n: "Weight × lens coefficient × severity (0–3). Coefficients: TEC .35, POL .25, ECO .25, ENV .15." },
  { k: "Altman Z (1968)", e: "Z = 1.2X₁ + 1.4X₂ + 3.3X₃ + 0.6X₄ + 1.0X₅", n: "Distress check on holdings the scenario hits hardest." },
  { k: "Cash conversion cycle", e: "CCC = DIO + DSO − DPO", n: "Richards and Laughlin (1980): how long cash is tied up if supply stops." },
  { k: "Amihud ILLIQ (2002)", e: "ILLIQ = (1/D) · Σ |r| / $vol", n: "Average daily |return| per dollar of volume: exit cost under stress." },
];
const SATS = ["Key assumptions check", "Competing hypotheses", "Alternative futures", "Indicators and signposts", "Red team", "Premortem", "Information quality"];

const sceneAt = (t: number) => SCENES.reduce((i, s, k) => (t >= s.t ? k : i), 0);

function Phone({ si, local }: { si: number; local: number }) {
  const lenses = (D.lenses as { code: string; weight_pct: number }[]).slice().sort((a, b) => b.weight_pct - a.weight_pct);
  const gtek = FUNDS.find((f) => f.id === "GTEK")!;
  const r = useMemo(() => calc(gtek, ALL_ON), []);
  const jd = judgment(gtek, r), cf = confidence(gtek, r);
  const issues = D.review.issues.length;
  const chars = Math.min(Q.length, Math.floor(local * 22));
  return (
    <div className="mx-auto w-[min(300px,100%)]" data-testid="analyst-phone">
      <div className="rounded-[34px] border border-[var(--line2)] bg-[#0a0f14] p-2.5 shadow-[0_30px_80px_-30px_rgba(0,0,0,.8)]">
        <div className="relative h-[540px] overflow-hidden rounded-[26px] border border-[#1c2631] bg-[#0d131a]">
          <div className="mx-auto mt-2 h-[18px] w-[86px] rounded-full bg-[#05080b]" aria-hidden />
          <div className="flex items-center justify-between border-b border-[#1c2631] px-4 pb-2 pt-2 text-[11px]">
            <span className="flex items-center gap-1.5 font-semibold"><span className="logo-mark" aria-hidden />straits.ai</span>
            <span className="mono dim">GTEK</span>
          </div>
          <div key={si} className="fade-in space-y-2 px-3.5 py-3 text-[12px]">
            {si === 0 && (
              <>
                <div className="dim text-[10.5px]">New scenario</div>
                <div className="ml-auto max-w-[88%] rounded-2xl rounded-br-sm bg-[rgba(79,209,197,.14)] px-3 py-2 leading-snug">{Q.slice(0, chars)}{chars < Q.length && <span className="caret" />}</div>
                {chars >= Q.length && (
                  <div className="fade-in panel2 p-2.5 leading-snug">
                    <div className="eyebrow !text-[10px]">Frozen question</div>
                    <div className="mt-1">Stipulated: China nuclear-bombs Taiwan; no Taiwan-made chips for five years.</div>
                    <div className="dim mt-1">Assumed: Western sanctions on China at least as broad as Russia 2022.</div>
                  </div>
                )}
              </>
            )}
            {si === 1 && (
              <>
                <div className="eyebrow !text-[10px]">PESTEL routing</div>
                {lenses.map((l, i) => (
                  <div key={l.code} className="panel2 px-2.5 py-2" style={{ opacity: local > i * 0.5 ? 1 : 0.2, transition: "opacity .35s" }}>
                    <div className="flex items-center gap-2"><i className="h-2 w-2 rounded-full" style={{ background: lensColor[l.code] }} /><span className="font-semibold">{lensName[l.code]}</span><span className="mono dim ml-auto">{l.weight_pct}%</span></div>
                    <div className="mt-1.5 h-1.5 overflow-hidden rounded bg-[#1a232d]"><i className="block h-full" style={{ width: `${local > i * 0.5 ? l.weight_pct * 2 : 0}%`, background: lensColor[l.code], transition: "width .6s" }} /></div>
                  </div>
                ))}
                <div className="dim text-[10.5px] leading-snug">Analogs: Chi-Chi 1999, Tohoku 2011, Russia sanctions 2022. Social and legal routed to zero, with reasons.</div>
              </>
            )}
            {si === 2 && (
              <>
                <div className="panel2 border-[var(--vio)] px-2.5 py-2"><div className="font-semibold">Financial Analyst agent</div><div className="dim text-[10.5px]">Advisory: feeds limitations and watch metrics, never the score</div></div>
                {SUBS.map((s, i) => (
                  <div key={s.id} className="panel2 px-2.5 py-2" style={{ opacity: local > 0.4 + i * 0.7 ? 1 : 0.15, transition: "opacity .35s" }}>
                    <div className="flex items-center gap-2"><span className="mono dim text-[10px]">{s.id}</span><span className="font-semibold">{s.name}</span></div>
                    <div className="mut mt-0.5 text-[10.5px] leading-snug">{s.f.join(" · ")}</div>
                  </div>
                ))}
              </>
            )}
            {si === 3 && FORMULAS.map((f, i) => (
              <div key={f.k} className="panel2 px-2.5 py-2" style={{ opacity: local > i * 1.1 ? 1 : 0.15, transition: "opacity .35s" }}>
                <div className="dim text-[10px]">{f.k}</div>
                <div className="mono mt-0.5 text-[11.5px] text-[var(--acc)]">{f.e}</div>
                <div className="mut mt-0.5 text-[10.5px] leading-snug">{f.n}</div>
              </div>
            ))}
            {si === 4 && (
              <>
                <div className="panel2 px-2.5 py-2.5">
                  <div className="eyebrow !text-[10px]">Key judgment</div>
                  <div className="mt-1 text-[13px] font-semibold leading-snug" data-testid="text-reel-judgment">{jd.text}</div>
                  <div className="mut mt-1.5 text-[11px] leading-snug">We have {cf.level} confidence in this judgment. {cf.why}</div>
                </div>
                <div className="flex flex-wrap gap-1">
                  {SATS.map((s, i) => <span key={s} className="pill !px-2 !py-0.5 !text-[10.5px]" style={{ opacity: local > 1 + i * 0.6 ? 1 : 0.2, borderColor: local > 1 + i * 0.6 ? "var(--acc)" : undefined, transition: "all .3s" }}>{s}</span>)}
                </div>
              </>
            )}
            {si === 5 && (
              <>
                <div className="panel2 px-2.5 py-2.5">
                  <div className="eyebrow !text-[10px]">Independent reviewer</div>
                  <div className="mt-1 leading-snug">Rebuilt the index from {D.holdings.length} holding rows and {Object.keys(D.sources).length} sources.</div>
                </div>
                {(D.review.issues as { rule: string }[]).slice(0, 3).map((x, i) => (
                  <div key={i} className="panel2 px-2.5 py-1.5 text-[11px] leading-snug" style={{ opacity: local > 0.8 + i * 0.8 ? 1 : 0.15, transition: "opacity .35s" }}><span className="tag t-neutral mr-1.5 !text-[9.5px]">minor</span>{x.rule}</div>
                ))}
                {local > 3.6 && <div className="fade-in rounded-lg border border-[rgba(79,209,197,.5)] bg-[#0f1a1c] px-2.5 py-2 font-semibold">Verdict: {D.review.verdict} after {issues} minor issues were fixed</div>}
              </>
            )}
            {si === 6 && (
              <div className="flex h-[440px] flex-col items-center justify-center text-center">
                <span className="logo-mark !h-10 !w-10" aria-hidden />
                <div className="serif mt-3 text-[22px] leading-tight">A quant, a financial analyst and a policy analyst.</div>
                <div className="mut mt-2 text-[12px]">One question. Cited answer. Reviewed before release.</div>
                <div className="mt-4 grid w-full grid-cols-2 gap-2 text-[11px]"><div className="panel2 px-2 py-2">Web app<br /><span className="dim">Add to Home Screen</span></div><div className="panel2 px-2 py-2">iPhone<br /><span className="dim">TestFlight, App Store</span></div></div>
              </div>
            )}
          </div>
          <span className="tag t-neutral absolute bottom-3 left-1/2 -translate-x-1/2 !text-[10px]">Simulated playback</span>
        </div>
      </div>
    </div>
  );
}

export default function AnalystReel() {
  const [playing, setPlaying] = useState(true);
  const [t, setT] = useState(0);
  const wrap = useRef<HTMLDivElement>(null), vis = useRef(false), tRef = useRef(0);
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) { tRef.current = SCENES[4].t + 6; setT(tRef.current); setPlaying(false); }
    const el = wrap.current; if (!el) return;
    const io = new IntersectionObserver(([e]) => { vis.current = e.isIntersecting; }, { threshold: 0.2 });
    io.observe(el); return () => io.disconnect();
  }, []);
  useEffect(() => {
    if (!playing) return;
    let raf = 0, last = performance.now();
    const step = (now: number) => { const dt = Math.min((now - last) / 1000, 0.1); last = now; if (vis.current) { tRef.current = (tRef.current + dt) % DUR; setT(tRef.current); } raf = requestAnimationFrame(step); };
    raf = requestAnimationFrame(step); return () => cancelAnimationFrame(raf);
  }, [playing]);
  const si = sceneAt(t), sc = SCENES[si];
  const jump = (k: number) => { tRef.current = SCENES[k].t + 0.01; setT(tRef.current); };
  return (
    <div className="panel overflow-hidden" data-testid="analyst-reel" ref={wrap}>
      <div className="grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <div className="min-w-0 border-b p-5 lg:border-b-0 lg:border-r lg:p-8" style={{ background: "#0c1117" }}><Phone si={si} local={t - sc.t} /></div>
        <div className="flex min-w-0 flex-col p-5 lg:p-8">
          <div className="eyebrow">Scene {si + 1} of {SCENES.length}</div>
          <h3 className="serif mt-2 text-[30px] leading-tight" aria-live="polite" data-testid="text-analyst-title">{sc.title}</h3>
          <p className="mut mt-2 min-h-[88px] text-[14.5px]">{sc.body}</p>
          <div className="mt-4 grid gap-2 sm:grid-cols-3">
            {[["Quant", "Exposure index, sensitivity cases, formula IDs", si >= 3], ["Financial analyst", "Accounting, treasury, trading, forecasting", si >= 2], ["Policy analyst", "PESTEL specialists, ICD 203, seven techniques", si >= 1]].map(([h, b, on]) => (
              <div key={h as string} className="panel2 px-3 py-2.5 transition-opacity" style={{ opacity: on ? 1 : 0.35 }}><div className="text-[13px] font-semibold">{h}</div><div className="dim mt-0.5 text-[11.5px] leading-snug">{b}</div></div>
            ))}
          </div>
          <div className="mt-auto pt-5">
            {si === SCENES.length - 1 && (
              <div className="fade-in mb-4 flex flex-wrap gap-2">
                <Link href="/app/run" className="btn btn-pri !py-2 text-[13px]" data-testid="link-analyst-app">Ask the GTEK question <ArrowRight size={14} /></Link>
                <Link href="/treasury/tradecraft" className="btn btn-sec !py-2 text-[13px]" data-testid="link-analyst-tradecraft">See the tradecraft</Link>
                <Link href="/app/analyst" className="btn btn-sec !py-2 text-[13px]" data-testid="link-analyst-fa">See the financial analyst</Link>
              </div>
            )}
            <div className="flex items-center gap-3">
              <button className="pill inline-flex items-center gap-1" onClick={() => setPlaying((p) => !p)} data-testid="button-analyst-play" aria-label={playing ? "Pause reel" : "Play reel"}>{playing ? <Pause size={12} /> : <Play size={12} />}{playing ? "Pause" : "Play"}</button>
              <div className="flex flex-1 gap-1" role="tablist" aria-label="Scenes">
                {SCENES.map((s, k) => {
                  const end = SCENES[k + 1]?.t ?? DUR; const fill = t >= end ? 1 : t <= s.t ? 0 : (t - s.t) / (end - s.t);
                  return <button key={k} onClick={() => jump(k)} className="h-5 flex-1" role="tab" aria-selected={k === si} aria-label={s.title} data-testid={`button-analyst-scene-${k}`}><span className="block h-[3px] overflow-hidden rounded bg-[#243140]"><i className="block h-full bg-[var(--acc)]" style={{ width: `${fill * 100}%` }} /></span></button>;
                })}
              </div>
            </div>
          </div>
        </div>
      </div>
      <div className="dim border-t px-5 py-2.5 text-[11.5px] leading-relaxed">
        How it works under the hood: language-model agents apply published formulas and a fixed scoring rubric; there is no trained machine-learning model, so every number can be recomputed by hand. Formula IDs refer to the Financial Analyst literature review (Altman 1968, Richards and Laughlin 1980, Amihud 2002 and others). The app is not a FINRA-registered representative and holds no Series license. Analysis aid, not investment advice. Judgment terms follow <a className="ext" href="https://www.dni.gov/files/documents/ICD/ICD-203.pdf" target="_blank" rel="noreferrer">ICD 203</a>.
      </div>
    </div>
  );
}
