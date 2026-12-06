import { holdings, UI, D, statusLabel } from "@/lib/data";

/* Financial Analyst (6F) view for runs other than GTEK. Reads the released 6F record from the
   dataset's ui.fa block. Advisory only: nothing here changes the exposure index, grade or counts. */
const DOI: Record<string, string> = {
  "ACC-02": "https://doi.org/10.1111/j.1540-6261.1968.tb00843.x",
  "TRE-01": "https://doi.org/10.2307/3665310",
  "TRE-05": "https://doi.org/10.1016/S0304-405X(99)00003-3",
  "TRD-01": "https://doi.org/10.1016/S1386-4181(01)00024-6",
};
const FORMULAS = [
  { id: "ACC-02", name: "Altman Z-score", f: "Z = 1.2·WC/TA + 1.4·RE/TA + 3.3·EBIT/TA + 0.6·MVE/TL + 1.0·Sales/TA", read: "Below 1.81 distress, 1.81 to 2.99 grey, above 2.99 safe.", cite: "Altman 1968" },
  { id: "TRE-01", name: "Cash conversion cycle", f: "CCC = DIO + DSO − DPO", read: "Days of working capital the firm must finance.", cite: "Richards and Laughlin 1980" },
  { id: "TRE-05", name: "Cash to assets", f: "(cash + short-term investments) / total assets", read: "Compare with peers, not a fixed level.", cite: "Opler et al. 1999" },
  { id: "TRD-01", name: "Amihud illiquidity", f: "ILLIQ = (1/D) Σ |R_d| / dollar volume_d", read: "Absolute daily return per $1 billion traded.", cite: "Amihud 2002" },
  { id: "FOR-06", name: "Supply-shock revenue bridge", f: "R = base × (1 − dependent share × shortfall × (1 − substitution))", read: "Skill-defined scenario bridge; inputs from filings and stated assumptions.", cite: "Skill formula" },
];
const zoneColor = (z: string | null) => (z === "safe" ? "var(--acc)" : z === "grey" ? "var(--amb)" : z === "distress" ? "var(--red)" : "var(--dim, #5b6b7c)");

export default function FundAnalystView() {
  const fa = UI.fa;
  if (!fa) return <div className="p-6 mut">No financial analysis was recorded for this run.</div>;
  const name = (id: string) => holdings.find((h) => h.id === id)?.name ?? id;
  return (
    <div className="mx-auto flex max-w-[1180px] flex-col gap-4 p-4 md:p-6" data-testid="analyst-view">
      <div>
        <div className="eyebrow">Agent 6F · Financial analyst · {D.fund.ticker}</div>
        <h1 className="mt-1 text-xl font-semibold">Nvidia absorbs the hit; the neoclouds have the thinnest cushion</h1>
        <p className="mut mt-1 max-w-[860px] text-[13.5px]">{fa.summary}</p>
      </div>
      <div className="panel2 flex flex-wrap items-center gap-2 border-[var(--vio)] p-3 text-[12.5px]" data-testid="banner-advisory">
        <span className="pill" style={{ borderColor: "var(--vio)", color: "var(--vio)" }}>Advisory</span>
        These checks add context to the limitations and watch list. They never change the exposure index, the grade or the counts.
      </div>
      <section className="grid gap-3 md:grid-cols-3" aria-label="Integrated findings">
        {fa.findings.map((f: any) => (
          <div key={f.finding_id} className="panel p-3.5 text-[13px]" data-testid={`card-fa-${f.finding_id}`}>
            <div className="flex items-center gap-2"><span className="mono text-[11px]" style={{ color: "var(--acc)" }}>{f.finding_id}</span>
              <span className="dim text-xs">{f.holding_ids.map(name).join(", ")}</span><span className="mono dim ml-auto text-[11px]">{f.confidence}</span></div>
            <p className="mt-2">{f.statement}</p>
            <div className="mono dim mt-2 text-[10.5px]">from {f.from_finding_ids.join(", ")}</div>
          </div>
        ))}
      </section>
      <section className="panel p-4">
        <div className="flex flex-wrap items-baseline gap-x-3">
          <h2 className="eyebrow">Per-holding checks · ban-exposed sellers and neoclouds</h2>
          <span className="dim text-xs">Trailing twelve months and latest quarterly balance sheet · quotes and prices to 2026-12-04</span>
        </div>
        <div className="scroll mt-3 overflow-x-auto">
          <table className="w-full min-w-[860px] text-[13px]" data-testid="table-fa">
            <thead><tr className="dim text-left text-[11px] uppercase tracking-wide">
              <th className="py-2 pr-3">Holding</th><th className="py-2 pr-3">{D.fund.ticker} call</th>
              <th className="py-2 pr-3 text-right">Altman Z <span className="mono normal-case">ACC-02</span></th>
              <th className="py-2 pr-3 text-right">Inventory days</th>
              <th className="py-2 pr-3 text-right">CCC days <span className="mono normal-case">TRE-01</span></th>
              <th className="py-2 pr-3 text-right">Cash/TA <span className="mono normal-case">TRE-05</span></th>
              <th className="py-2 pr-3 text-right">Amihud <span className="mono normal-case">TRD-01</span></th>
              <th className="py-2 pr-3 text-right">60-day ADV</th>
            </tr></thead>
            <tbody>
              {fa.rows.map((r: any) => {
                const h = holdings.find((x) => x.id === r.id);
                return (
                  <tr key={r.t} className="border-t align-top" data-testid={`row-fa-${r.t}`}>
                    <td className="py-2 pr-3"><div className="font-semibold">{r.name}</div><div className="mono dim text-[11px]">{r.t} · {r.period}</div>{r.note && <div className="dim mt-0.5 max-w-[260px] text-[11px]">{r.note}</div>}</td>
                    <td className="py-2 pr-3 text-xs">{h ? <span style={{ color: h.status === "unresolved" ? "var(--dim, #5b6b7c)" : h.dir === "downside" ? "var(--red)" : "var(--acc)" }}>{statusLabel(h)}</span> : "n/a"}</td>
                    <td className="mono py-2 pr-3 text-right">{r.z != null ? <><span style={{ color: zoneColor(r.zone) }}>{r.z.toFixed(2)}</span> <span className="dim text-[11px]">{r.zone}</span></> : "–"}</td>
                    <td className="mono py-2 pr-3 text-right">{r.dio != null ? r.dio.toFixed(0) : "–"}</td>
                    <td className="mono py-2 pr-3 text-right font-semibold">{r.ccc != null ? r.ccc.toFixed(0) : "–"}</td>
                    <td className="mono py-2 pr-3 text-right">{r.cta.toFixed(1)}%</td>
                    <td className="mono py-2 pr-3 text-right">{r.illiq.toFixed(4)}</td>
                    <td className="mono py-2 pr-3 text-right">${r.adv_bn.toFixed(1)}B</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      <section className="grid gap-3 md:grid-cols-2">
        <div className="panel p-4">
          <h2 className="eyebrow">Nvidia revenue bridge · FOR-06</h2>
          {fa.forecast.map((m: any) => (
            <div key={m.id} className="mt-3 text-[13px]" data-testid={`forecast-${m.id}`}>
              <div className="mono text-lg font-semibold">${(m.value / 1000).toFixed(0)}B <span className="dim text-xs">from ${(m.inputs[0].value / 1000).toFixed(0)}B</span></div>
              <div className="mut">{m.note}</div>
            </div>
          ))}
        </div>
        <div className="panel p-4">
          <h2 className="eyebrow">Watch metrics</h2>
          <ul className="mt-2 flex flex-col gap-2 text-[13px]">{fa.watch.map((w: any, i: number) => <li key={i}><b>{w.holding_ids.map(name).join(", ")}: {w.trigger}.</b> <span className="mut">{w.interpretation}</span> <span className="mono dim text-[11px]">{w.formula_id}</span></li>)}</ul>
          <h2 className="eyebrow mt-4">Limitations</h2>
          <ul className="mut mt-2 list-disc pl-5 text-[12.5px]">{fa.limitations.map((l: string, i: number) => <li key={i}>{l}</li>)}</ul>
        </div>
      </section>
      <section className="panel p-4">
        <h2 className="eyebrow">Formulas used in this view</h2>
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          {FORMULAS.map((f) => (
            <div key={f.id} className="panel2 p-3 text-[12.5px]">
              <div className="flex items-baseline gap-2"><span className="mono" style={{ color: "var(--acc)" }}>{f.id}</span><span className="font-semibold">{f.name}</span></div>
              <div className="mono mt-1 text-[12px]">{f.f}</div><div className="mut mt-1">{f.read}</div>
              {DOI[f.id] ? <a className="ext mt-1 inline-block text-xs" href={DOI[f.id]} target="_blank" rel="noreferrer">{f.cite}</a> : <span className="dim mt-1 inline-block text-xs">{f.cite}</span>}
            </div>
          ))}
        </div>
        <p className="dim mt-3 text-xs">Data: statements, quotes and daily prices from the finance data service. Analysis aid, not investment advice.</p>
      </section>
    </div>
  );
}
