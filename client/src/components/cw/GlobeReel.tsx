import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "wouter";
import { geoOrthographic, geoPath, geoGraticule10, geoInterpolate, geoDistance } from "d3-geo";
import { feature } from "topojson-client";
import landTopo from "world-atlas/land-110m.json";
import { Play, Pause, ArrowRight } from "lucide-react";
import { FUNDS, ALL_ON, calc } from "@/lib/treasury";

type LL = [number, number];
const P: Record<string, LL> = {
  hsinchu: [120.97, 24.8], seoul: [127.0, 37.55], tokyo: [139.7, 35.68], veldhoven: [5.4, 51.42], munich: [11.58, 48.14],
  sanjose: [-121.9, 37.34], austin: [-97.74, 30.27], beijing: [116.4, 39.9], brussels: [4.35, 50.85], london: [-0.13, 51.5],
  washington: [-77.04, 38.9], ny: [-74.0, 40.71], frankfurt: [8.68, 50.11], saopaulo: [-46.63, -23.55], mumbai: [72.88, 19.08], shanghai: [121.47, 31.23], sydney: [151.2, -33.87],
};
const LABEL: Record<string, string> = { hsinchu: "Hsinchu", seoul: "Seoul", tokyo: "Tokyo", veldhoven: "Veldhoven", munich: "Munich", sanjose: "San Jose", austin: "Austin", beijing: "Beijing", brussels: "Brussels", london: "London", washington: "Washington", ny: "New York", frankfurt: "Frankfurt", saopaulo: "São Paulo", mumbai: "Mumbai", shanghai: "Shanghai", sydney: "Sydney" };

const OFF: Record<string, [number, number, "left" | "right"]> = {
  london: [-7, -6, "right"], brussels: [7, 12, "left"], frankfurt: [7, 12, "left"], veldhoven: [7, -7, "left"], munich: [7, 13, "left"],
  beijing: [-7, -5, "right"], seoul: [7, -7, "left"], tokyo: [7, 12, "left"], shanghai: [7, 12, "left"], washington: [-7, 12, "right"], ny: [7, -6, "left"],
};
/* Cities named in each scene; others show as dots only. */
const SCENE_LABELS: string[][] = [["hsinchu"], ["hsinchu", "seoul", "tokyo", "munich", "veldhoven", "sanjose", "austin"], ["beijing", "brussels", "london", "washington"], ["ny", "london", "saopaulo", "mumbai"], ["ny", "london", "mumbai", "shanghai", "tokyo", "sydney"], ["hsinchu"]];
const DUR = 40;
const SCENES = [
  { t: 0, title: "A strike on Taiwan", body: "The scenario: China strikes Taiwan and no Taiwan-made chips are available for five years.", shock: null },
  { t: 6, title: "Chip supply breaks", body: "Buyers of Taiwan chips and parts lose supply. Fabs in Korea, Japan, Europe and the US run at limited capacity.", shock: "chip" },
  { t: 14, title: "Sanctions split the market", body: "Western sanctions on China at least as broad as Russia 2022, and Chinese countersanctions.", shock: "sanc" },
  { t: 21, title: "Demand falls worldwide", body: "A war-driven recession cuts spending; chip prices swing as supply tightens.", shock: "rec" },
  { t: 27, title: "Funds reprice", body: "OSINT Exposure Desk scores every holding against each shock and adds them up without double counting.", shock: "funds" },
  { t: 35, title: "Trace it, holding by holding", body: "Every number links to dated evidence, and an independent reviewer checks it before release.", shock: "cta" },
];
const ROT: [number, number, number][] = [[0, 150, 14], [6, 121, 22], [14, 30, 34], [21, -75, 30], [27, -20, 15], [35, 110, 22], [40, 150, 14]];
type Arc = { a: string; b: string; t: number; d: number; c: string; dash?: boolean };
const ARCS: Arc[] = [
  { a: "hsinchu", b: "seoul", t: 6.6, d: 1.4, c: "#7aa2f7" }, { a: "hsinchu", b: "tokyo", t: 7.0, d: 1.4, c: "#7aa2f7" },
  { a: "hsinchu", b: "munich", t: 8.6, d: 2.4, c: "#7aa2f7" }, { a: "hsinchu", b: "veldhoven", t: 9.0, d: 2.4, c: "#7aa2f7" },
  { a: "hsinchu", b: "sanjose", t: 10.2, d: 3.2, c: "#7aa2f7" }, { a: "hsinchu", b: "austin", t: 10.6, d: 3.2, c: "#7aa2f7" },
  { a: "brussels", b: "beijing", t: 14.4, d: 2.2, c: "#f07167", dash: true }, { a: "london", b: "beijing", t: 14.8, d: 2.2, c: "#f07167", dash: true },
  { a: "beijing", b: "brussels", t: 16.2, d: 2.0, c: "#f07167" }, { a: "washington", b: "beijing", t: 16.8, d: 3.2, c: "#f07167", dash: true },
  { a: "beijing", b: "washington", t: 18.0, d: 3.0, c: "#f07167" },
];
const RIPPLES: [string, number, string][] = [
  ["hsinchu", 1.4, "#f07167"], ["hsinchu", 2.6, "#f07167"], ["hsinchu", 3.8, "#f07167"],
  ["ny", 21.4, "#f4b860"], ["washington", 21.9, "#f4b860"], ["london", 22.4, "#f4b860"], ["frankfurt", 22.8, "#f4b860"], ["saopaulo", 23.4, "#f4b860"], ["mumbai", 25.0, "#f4b860"],
  ["ny", 27.6, "#f07167"], ["london", 28.1, "#f07167"], ["frankfurt", 28.4, "#f07167"], ["mumbai", 30.0, "#f07167"], ["shanghai", 31.0, "#f07167"], ["tokyo", 31.4, "#f07167"], ["seoul", 31.7, "#f07167"], ["sydney", 32.2, "#f07167"],
];
const HITS: [string, number][] = [["seoul", 8], ["tokyo", 8.4], ["munich", 11], ["veldhoven", 11.4], ["sanjose", 13.4], ["austin", 13.8], ["beijing", 16.6], ["washington", 21]];

const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const ease = (k: number) => (k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2);
function rotAt(t: number): [number, number] {
  for (let i = 0; i < ROT.length - 1; i++) { const [t0, l0, p0] = ROT[i], [t1, l1, p1] = ROT[i + 1]; if (t >= t0 && t <= t1) { const k = ease((t - t0) / (t1 - t0)); return [lerp(l0, l1, k), lerp(p0, p1, k)]; } }
  return [ROT[0][1], ROT[0][2]];
}
const sceneAt = (t: number) => SCENES.reduce((i, s, k) => (t >= s.t ? k : i), 0);

export default function GlobeReel() {
  const wrap = useRef<HTMLDivElement>(null), cv = useRef<HTMLCanvasElement>(null);
  const [size, setSize] = useState({ w: 640, h: 520 });
  const [playing, setPlaying] = useState(true);
  const [t, setT] = useState(0);
  const tRef = useRef(0), playRef = useRef(true), visRef = useRef(false);
  const reduced = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const land = useMemo(() => feature(landTopo as any, (landTopo as any).objects.land) as any, []);
  const grat = useMemo(() => geoGraticule10(), []);
  const funds = useMemo(() => ["GTEK", "GXC", "SPEM", "XSD", "XLK", "SPY"].map((id) => { const f = FUNDS.find((x) => x.id === id)!; const r = calc(f, ALL_ON); return { id, lo: r.lo, hi: r.hi }; }), []);

  useEffect(() => { if (reduced) { tRef.current = 30; setT(30); setPlaying(false); playRef.current = false; } }, []);
  useEffect(() => { playRef.current = playing; }, [playing]);
  useEffect(() => {
    const el = wrap.current; if (!el) return;
    const ro = new ResizeObserver(([e]) => setSize({ w: Math.floor(e.contentRect.width), h: Math.floor(e.contentRect.height) }));
    ro.observe(el);
    const io = new IntersectionObserver(([e]) => { visRef.current = e.isIntersecting; }, { threshold: 0.2 });
    io.observe(el);
    return () => { ro.disconnect(); io.disconnect(); };
  }, []);

  useEffect(() => {
    const c = cv.current; if (!c) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    c.width = size.w * dpr; c.height = size.h * dpr;
    const ctx = c.getContext("2d")!; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const R = Math.min(size.w, size.h) / 2 - 14;
    const proj = geoOrthographic().scale(R).translate([size.w / 2, size.h / 2]).clipAngle(90).precision(0.6);
    const path = geoPath(proj, ctx);
    let raf = 0, last = performance.now(), uiTick = 0;
    const draw = (now: number) => {
      const dt = Math.min((now - last) / 1000, 0.1); last = now;
      if (playRef.current && visRef.current) tRef.current = (tRef.current + dt) % DUR;
      const T = tRef.current;
      const [lon, lat] = rotAt(T); proj.rotate([-lon, -lat]);
      const center: LL = [lon, lat];
      const vis = (p: LL) => geoDistance(p, center) < Math.PI / 2 - 0.02;
      ctx.clearRect(0, 0, size.w, size.h);
      const g = ctx.createRadialGradient(size.w / 2 - R * 0.3, size.h / 2 - R * 0.35, R * 0.1, size.w / 2, size.h / 2, R);
      g.addColorStop(0, "#142130"); g.addColorStop(1, "#0b1219");
      ctx.beginPath(); path({ type: "Sphere" } as any); ctx.fillStyle = g; ctx.fill(); ctx.strokeStyle = "#2a3846"; ctx.lineWidth = 1; ctx.stroke();
      ctx.beginPath(); path(grat); ctx.strokeStyle = "rgba(122,162,247,.07)"; ctx.stroke();
      ctx.beginPath(); path(land); ctx.fillStyle = "#1f2c3a"; ctx.fill(); ctx.strokeStyle = "#2f4052"; ctx.lineWidth = 0.6; ctx.stroke();
      // arcs
      for (const a of ARCS) {
        if (T < a.t) continue;
        const k = Math.min((T - a.t) / a.d, 1), ip = geoInterpolate(P[a.a], P[a.b]);
        const pts: LL[] = []; const n = 48; for (let i = 0; i <= n * k; i++) pts.push(ip(i / n) as LL);
        const fade = T > 34 ? 0.25 : T > 27 ? 0.5 : 1;
        ctx.beginPath(); path({ type: "LineString", coordinates: pts } as any);
        ctx.strokeStyle = a.c; ctx.globalAlpha = 0.85 * fade; ctx.lineWidth = 1.8; ctx.setLineDash(a.dash ? [5, 4] : []); ctx.stroke(); ctx.setLineDash([]); ctx.globalAlpha = 1;
        if (k < 1) { const head = pts[pts.length - 1]; if (head && vis(head)) { const [x, y] = proj(head)!; ctx.beginPath(); ctx.arc(x, y, 3.2, 0, Math.PI * 2); ctx.fillStyle = "#e6edf3"; ctx.fill(); } }
      }
      // ripples
      for (const [p, t0, col] of RIPPLES) {
        const age = T - t0; if (age < 0 || age > 2.4 || !vis(P[p])) continue;
        const [x, y] = proj(P[p])!; const k = age / 2.4;
        ctx.beginPath(); ctx.arc(x, y, 4 + k * R * 0.16, 0, Math.PI * 2); ctx.strokeStyle = col; ctx.globalAlpha = 1 - k; ctx.lineWidth = 2; ctx.stroke(); ctx.globalAlpha = 1;
      }
      // cities
      for (const [id, ll] of Object.entries(P)) {
        if (!vis(ll)) continue;
        const [x, y] = proj(ll)!;
        const hit = HITS.find((h) => h[0] === id && T >= h[1]) || (id === "hsinchu" && T >= 1.2);
        const hot = id === "hsinchu" && T >= 1.2;
        ctx.beginPath(); ctx.arc(x, y, hot ? 4.5 : 2.6, 0, Math.PI * 2); ctx.fillStyle = hot ? "#f07167" : hit ? "#f4b860" : "#9aa8b7"; ctx.fill();
        if (hot) { ctx.beginPath(); ctx.arc(x, y, 8 + Math.sin(T * 5) * 2, 0, Math.PI * 2); ctx.strokeStyle = "rgba(240,113,103,.6)"; ctx.lineWidth = 1.2; ctx.stroke(); }
        const named = id === "hsinchu" || SCENE_LABELS[sceneAt(T)].includes(id);
        if (named && (size.w > 420 || hot || id === "beijing" || id === "washington")) {
          const [dx, dy, al] = OFF[id] ?? [7, -6, "left"];
          ctx.font = "500 11.5px Inter, sans-serif"; ctx.textAlign = al; ctx.fillStyle = hit || hot ? "#e6edf3" : "#9aa8b7"; ctx.fillText(LABEL[id], x + dx, y + dy); ctx.textAlign = "left";
        }
      }
      if (++uiTick % 6 === 0) setT(T);
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [size, land]);

  const si = sceneAt(t), sc = SCENES[si];
  const shocksOn = { chip: t >= 6, sanc: t >= 14, rec: t >= 21 };
  const fundK = Math.max(0, Math.min((t - 27.5) / 3, 1));
  const jump = (k: number) => { tRef.current = SCENES[k].t + 0.01; setT(tRef.current); };

  return (
    <div className="panel overflow-hidden" data-testid="reel">
      <div className="grid lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <div className="relative h-[380px] min-w-0 overflow-hidden sm:h-[480px] lg:h-[560px]" ref={wrap}>
          <canvas ref={cv} className="absolute inset-0 block h-full w-full" role="img" aria-label="Animated globe showing a Taiwan strike, chip supply breaks, sanctions and recession spreading to markets" />
          <div className="pointer-events-none absolute left-4 top-4 flex flex-wrap gap-1.5">
            <span className="tag t-neutral">Simulated playback</span>
          </div>
        </div>
        <div className="flex min-w-0 flex-col border-t p-5 lg:border-l lg:border-t-0 lg:p-6">
          <div className="eyebrow">Scene {si + 1} of {SCENES.length}</div>
          <h3 className="serif mt-2 text-[30px] leading-tight" aria-live="polite" data-testid="text-reel-title">{sc.title}</h3>
          <p className="mut mt-2 min-h-[66px] text-[14.5px]">{sc.body}</p>
          <div className="mt-4 flex flex-wrap gap-1.5">
            {[["chip", "Taiwan chip cutoff", "#7aa2f7"], ["sanc", "China sanctions", "#f07167"], ["rec", "Recession, chip prices", "#f4b860"]].map(([id, l, c]) => (
              <span key={id} className="pill inline-flex items-center gap-1.5 transition-opacity" style={{ opacity: (shocksOn as any)[id] ? 1 : 0.3, borderColor: (shocksOn as any)[id] ? c : undefined, color: (shocksOn as any)[id] ? "var(--tx)" : undefined }}>
                <i className="h-2 w-2 rounded-full" style={{ background: c }} />{l}
              </span>
            ))}
          </div>
          <div className="mt-5 flex-1">
            <div className="eyebrow mb-2">Exposure index, all three shocks</div>
            {funds.map((f) => (
              <div key={f.id} className="grid grid-cols-[46px_1fr_78px] items-center gap-2.5 py-[5px] text-[12.5px]" style={{ opacity: t >= 27 ? 1 : 0.35, transition: "opacity .4s" }}>
                <span className="mono font-semibold">{f.id}</span>
                <div className="relative h-2 overflow-hidden rounded bg-[#1a232d]">
                  <i className="absolute inset-y-0 left-0 bg-[rgba(240,113,103,.32)]" style={{ width: `${f.hi * fundK}%` }} />
                  <i className="absolute inset-y-0 left-0 bg-[var(--red)]" style={{ width: `${f.lo * fundK}%` }} />
                </div>
                <span className="mono dim text-right text-[11.5px]">{t >= 27 ? `${(f.lo * fundK).toFixed(1)}–${(f.hi * fundK).toFixed(0)}` : "—"}</span>
              </div>
            ))}
            <p className="dim mt-1.5 text-[11px]">Solid: confirmed floor. Shaded: could reach. GTEK is fully agent-assessed; the others are mostly not yet assessed, so their ranges stay wide.</p>
          </div>
          {si === SCENES.length - 1 && (
            <div className="fade-in mt-4 flex flex-wrap gap-2">
              <Link href="/app/animate" className="btn btn-pri !py-2 text-[13px]" data-testid="link-reel-app">See the chain animate <ArrowRight size={14} /></Link>
              <Link href="/treasury/scenario" className="btn btn-sec !py-2 text-[13px]" data-testid="link-reel-treasury">Treasury desk</Link>
            </div>
          )}
          <div className="mt-5 flex items-center gap-3">
            <button className="pill inline-flex items-center gap-1" onClick={() => setPlaying((p) => !p)} data-testid="button-reel-play" aria-label={playing ? "Pause reel" : "Play reel"}>{playing ? <Pause size={12} /> : <Play size={12} />}{playing ? "Pause" : "Play"}</button>
            <div className="flex flex-1 gap-1" role="tablist" aria-label="Scenes">
              {SCENES.map((s, k) => {
                const end = SCENES[k + 1]?.t ?? DUR; const fill = t >= end ? 1 : t <= s.t ? 0 : (t - s.t) / (end - s.t);
                return <button key={k} onClick={() => jump(k)} className="h-5 flex-1" role="tab" aria-selected={k === si} aria-label={s.title} data-testid={`button-scene-${k}`}><span className="block h-[3px] overflow-hidden rounded bg-[#243140]"><i className="block h-full bg-[var(--acc)]" style={{ width: `${fill * 100}%` }} /></span></button>;
              })}
            </div>
          </div>
        </div>
      </div>
      <div className="dim border-t px-5 py-2.5 text-[11.5px]">The globe is illustrative: the arcs show which links each shock breaks, not shipment volumes or prices. Exposure figures come from the saved GTEK agent run and State Street holdings files dated 3 December 2026.</div>
    </div>
  );
}
