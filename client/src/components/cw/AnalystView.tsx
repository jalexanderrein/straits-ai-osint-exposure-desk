import { Fragment, useState } from "react";
import { GTEK } from "@/lib/data";
const { holdings } = GTEK;
import fa from "@/data/fa.json";

/* Financial Analyst agent (6F) view. Advisory only: every value below is computed from the
   holding's FY2025 annual filing and a daily price series pulled through the finance data
   service, using the formula IDs in the Financial Analyst literature review. Nothing here
   feeds the exposure index, the grade or the counts. */

type Row = (typeof fa)[number];
const DOI: Record<string, string> = {
  "Altman 1968": "https://doi.org/10.1111/j.1540-6261.1968.tb00843.x",
  "Richards and Laughlin 1980": "https://doi.org/10.2307/3665310",
  "Opler et al. 1999": "https://doi.org/10.1016/S0304-405X(99)00003-3",
  "Bates, Kahle and Stulz 2009": "https://doi.org/10.1111/j.1540-6261.2009.01492.x",
  "Amihud 2002": "https://doi.org/10.1016/S1386-4181(01)00024-6",
  "Hyndman and Koehler 2006": "https://doi.org/10.1016/j.ijforecast.2006.03.001",
};

const SUBS = [
  { id: "6F1", name: "Accounting analysis", state: "run", ids: "ACC-02", note: "Altman Z-score on FY2025 annual statements. Beneish M and Piotroski F need two fiscal years of line items; not run in this pass." },
  { id: "6F2", name: "Treasury analysis", state: "run", ids: "TRE-01 to TRE-05", note: "Cash conversion cycle and cash to assets. A five-year loss of Taiwan-made chips lengthens inventory days first, so the cycle shows how much working capital each firm must fund." },
  { id: "6F3", name: "Trading and market analysis", state: "run", ids: "TRD-01", note: "Amihud illiquidity over one year of daily closes and volume. Shows how far the price moves per unit traded if holders sell into the shock." },
  { id: "6F4", name: "Finance ops and forecasting", state: "skipped", ids: "FOR-01, FOR-02", note: "Skipped: forecast accuracy tests need a record of past forecasts and outcomes, which this run does not have. Running them on invented forecasts would break the no-invented-data rule." },
];

const FORMULAS = [
  { id: "ACC-02", name: "Altman Z-score", f: "Z = 1.2·WC/TA + 1.4·RE/TA + 3.3·EBIT/TA + 0.6·MVE/TL + 1.0·Sales/TA", read: "Below 1.81 distress, 1.81 to 2.99 grey, above 2.99 safe. Estimated on 66 US manufacturers.", cite: "Altman 1968" },
  { id: "TRE-01", name: "Cash conversion cycle", f: "CCC = DIO + DSO − DPO", read: "Days of working capital the firm must finance.", cite: "Richards and Laughlin 1980" },
  { id: "TRE-02/03/04", name: "Inventory, receivable and payable days", f: "DIO = Inv/COGS·365 · DSO = AR/Rev·365 · DPO = AP/COGS·365", read: "365 days for annual data.", cite: "Richards and Laughlin 1980" },
  { id: "TRE-05", name: "Cash to assets", f: "(cash + short-term investments) / total assets", read: "Compare with peers, not a fixed level.", cite: "Opler et al. 1999" },
  { id: "TRD-01", name: "Amihud illiquidity", f: "ILLIQ = (1/D) Σ |R_d| / (close_d · volume_d)", read: "Shown as % price move per 1 billion units of local currency traded.", cite: "Amihud 2002" },
];

const zoneColor = (z: string) => (z === "safe" ? "var(--acc)" : z === "grey" ? "var(--amb)" : "var(--red)");
const caveat = (r: Row) =>
  r.typ === "holding" ? "Holding company: Z-score sample did not include investment holding firms." :
  r.typ === "software" ? "Software firm: outside the manufacturer sample; payables not reported, so no cycle." :
  r.typ === "fabless" ? "Fabless designer: closest to the manufacturer sample but asset-light." :
  r.cur !== "USD" ? "Non-US manufacturer: the model was estimated on US firms." : "US manufacturer: inside the model's sample type.";

export default function AnalystView() {
  const [open, setOpen] = useState<string | null>(null);
  const rows = fa as Row[];
  const longest = [...rows].filter((r) => r.ccc != null).sort((a, b) => (b.ccc as number) - (a.ccc as number))[0];
  return (
    <div className="mx-auto flex max-w-[1180px] flex-col gap-4 p-4 md:p-6" data-testid="analyst-view">
      <div>
        <div className="eyebrow">Agent 6F · Financial analyst</div>
        <h1 className="mt-1 text-xl font-semibold">Balance sheets are not the binding constraint; the chip supply is</h1>
        <p className="mut mt-1 max-w-[860px] text-[13.5px]">
          All eight of GTEK's largest confirmed contributors score in Altman's safe zone on their FY2025 annual filings, so insolvency is unlikely to be the first channel. The treasury check points to working capital instead: {longest.name}'s cash conversion cycle is the longest at {longest.ccc?.toFixed(0)} days, the amount of time a supply shock would stretch first.
        </p>
      </div>

      <div className="panel2 flex flex-wrap items-center gap-2 border-[var(--vio)] p-3 text-[12.5px]" data-testid="banner-advisory">
        <span className="pill" style={{ borderColor: "var(--vio)", color: "var(--vio)" }}>Advisory</span>
        These checks add context to the limitations and watch list. They never change the exposure index, the grade or the counts.
      </div>

      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="Subagents">
        {SUBS.map((s) => (
          <div key={s.id} className="panel p-3.5" data-testid={`card-sub-${s.id}`}>
            <div className="flex items-center gap-2">
              <span className="mono text-[11px]" style={{ color: "var(--acc)" }}>{s.id}</span>
              <span className="font-semibold">{s.name}</span>
            </div>
            <div className="mt-1 flex items-center gap-2 text-xs">
              <span className="h-2 w-2 rounded-full" style={{ background: s.state === "run" ? "var(--acc)" : "var(--dim, #5b6b7c)" }} />
              <span className={s.state === "run" ? "" : "dim"}>{s.state === "run" ? "Ran" : "Skipped"}</span>
              <span className="mono dim ml-auto">{s.ids}</span>
            </div>
            <p className="mut mt-2 text-[12.5px]">{s.note}</p>
          </div>
        ))}
      </section>

      <section className="panel p-4">
        <div className="flex flex-wrap items-baseline gap-x-3">
          <h2 className="eyebrow">Per-holding checks · top 8 confirmed contributors</h2>
          <span className="dim text-xs">FY2025 annual statements · market cap as of {rows[0].mcap_asof} · prices {rows[0].px_from} to {rows[0].px_to}</span>
        </div>
        <div className="scroll mt-3 overflow-x-auto">
          <table className="w-full min-w-[860px] text-[13px]" data-testid="table-fa">
            <thead>
              <tr className="dim text-left text-[11px] uppercase tracking-wide">
                <th className="py-2 pr-3">Holding</th>
                <th className="py-2 pr-3">GTEK call</th>
                <th className="py-2 pr-3 text-right">Altman Z <span className="mono normal-case">ACC-02</span></th>
                <th className="py-2 pr-3 text-right">DIO</th>
                <th className="py-2 pr-3 text-right">DSO</th>
                <th className="py-2 pr-3 text-right">DPO</th>
                <th className="py-2 pr-3 text-right">CCC days <span className="mono normal-case">TRE-01</span></th>
                <th className="py-2 pr-3 text-right">Cash/TA <span className="mono normal-case">TRE-05</span></th>
                <th className="py-2 pr-3 text-right">Amihud <span className="mono normal-case">TRD-01</span></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const h = holdings.find((x) => x.id === r.id);
                const isOpen = open === r.t;
                return (
                  <Fragment key={r.t}>
                    <tr className="cursor-pointer border-t hover:bg-[#121a23]" onClick={() => setOpen(isOpen ? null : r.t)} data-testid={`row-fa-${r.t}`}>
                      <td className="py-2 pr-3"><div className="font-semibold">{r.name}</div><div className="mono dim text-[11px]">{r.t} · {r.cur}</div></td>
                      <td className="py-2 pr-3 text-xs">{h ? <span style={{ color: h.dir === "downside" ? "var(--red)" : h.dir === "mixed" ? "var(--amb)" : "var(--acc)" }}>{h.dir}</span> : <span className="dim">n/a</span>}</td>
                      <td className="mono py-2 pr-3 text-right"><span style={{ color: zoneColor(r.zone) }}>{r.z.toFixed(1)}</span> <span className="dim text-[11px]">{r.zone}</span></td>
                      <td className="mono py-2 pr-3 text-right">{r.dio ?? "–"}</td>
                      <td className="mono py-2 pr-3 text-right">{r.dso}</td>
                      <td className="mono py-2 pr-3 text-right">{r.dpo ?? "–"}</td>
                      <td className="mono py-2 pr-3 text-right font-semibold">{r.ccc != null ? r.ccc.toFixed(0) : "–"}</td>
                      <td className="mono py-2 pr-3 text-right">{r.cta.toFixed(1)}%</td>
                      <td className="mono py-2 pr-3 text-right">{r.illiq.toFixed(3)}</td>
                    </tr>
                    {isOpen && (
                      <tr className="border-t border-dashed">
                        <td colSpan={9} className="pb-3 pt-2 text-[12.5px]" data-testid={`detail-fa-${r.t}`}>
                          <div className="grid gap-2 md:grid-cols-2">
                            <div><span className="dim">Z inputs: </span><span className="mono">X1 {r.X[0]} · X2 {r.X[1]} · X3 {r.X[2]} · X4 {r.X[3]} · X5 {r.X[4]}</span></div>
                            <div><span className="dim">Population note: </span>{caveat(r)}</div>
                            <div><span className="dim">Statements: </span>{r.fy}, period end {r.date}</div>
                            <div><span className="dim">Amihud window: </span>{r.days} trading days, {r.cur}</div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
        <ul className="dim mt-3 list-disc space-y-1 pl-5 text-xs">
          <li>Click a row for the Z-score inputs and the population note. X4 uses current market value against FY2025 liabilities, which lifts Z for firms whose shares rose this year (Jentech most of all).</li>
          <li>Amihud figures are in each listing's local currency, so compare within a market (TWD, KRW or USD), not across them.</li>
          <li>Cadence reports no separate payables line in this data, so its cycle is not computed.</li>
          <li>Data: annual statements, quotes and daily prices from the finance data service. GTEK's holding of ASE is the Taiwan line (3711.TW), not the US ADR.</li>
        </ul>
      </section>

      <section className="panel p-4">
        <h2 className="eyebrow">Formula library used in this view</h2>
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          {FORMULAS.map((f) => (
            <div key={f.id} className="panel2 p-3 text-[12.5px]" data-testid={`formula-${f.id}`}>
              <div className="flex items-baseline gap-2"><span className="mono" style={{ color: "var(--acc)" }}>{f.id}</span><span className="font-semibold">{f.name}</span></div>
              <div className="mono mt-1 text-[12px]">{f.f}</div>
              <div className="mut mt-1">{f.read}</div>
              <a className="ext mt-1 inline-block text-xs" href={DOI[f.cite]} target="_blank" rel="noreferrer">{f.cite}</a>
            </div>
          ))}
        </div>
        <p className="dim mt-3 text-xs">
          Forecast checks (FOR-01, FOR-02) follow <a className="ext" href={DOI["Hyndman and Koehler 2006"]} target="_blank" rel="noreferrer">Hyndman and Koehler 2006</a> when a forecast record exists. Analysis aid, not investment advice.
        </p>
      </section>
    </div>
  );
}
