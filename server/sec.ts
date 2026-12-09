/* Fund lookup and holdings from SEC EDGAR (public, no key).
   Ticker -> series via company_tickers_mf.json; holdings from the series' latest Form NPORT-P. */
const UA = "straits.ai OSINT Exposure Desk j.alexanderrein@gmail.com";
const DAY = 24 * 3600 * 1000;

type MF = { cik: number; series: string; cls: string; symbol: string };
let mfCache: { at: number; rows: MF[] } | null = null;
const holdCache = new Map<string, { at: number; data: any }>();

async function get(url: string) {
  const r = await fetch(url, { headers: { "User-Agent": UA, Accept: "*/*" } });
  if (!r.ok) throw new Error(`SEC returned ${r.status} for ${url}`);
  return r;
}

async function mfList(): Promise<MF[]> {
  if (mfCache && Date.now() - mfCache.at < DAY) return mfCache.rows;
  const j: any = await (await get("https://www.sec.gov/files/company_tickers_mf.json")).json();
  const rows = (j.data as any[]).map((x) => ({ cik: x[0], series: x[1], cls: x[2], symbol: String(x[3]).toUpperCase() }));
  mfCache = { at: Date.now(), rows };
  return rows;
}

export async function searchFunds(q: string) {
  const s = q.trim().toUpperCase().replace(/[^A-Z0-9.]/g, "");
  if (!s) return [];
  const rows = await mfList();
  const exact = rows.filter((r) => r.symbol === s);
  const pre = rows.filter((r) => r.symbol !== s && r.symbol.startsWith(s));
  return [...exact, ...pre].slice(0, 8);
}

const tag = (s: string, t: string) => s.match(new RegExp(`<${t}>([^<]*)</${t}>`))?.[1]?.trim() ?? null;
const unesc = (s: string | null) => (s ?? "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&apos;/g, "'");

export async function fundHoldings(ticker: string) {
  const sym = ticker.trim().toUpperCase();
  const hit = holdCache.get(sym);
  if (hit && Date.now() - hit.at < DAY) return hit.data;
  const mf = (await mfList()).find((r) => r.symbol === sym);
  if (!mf) throw Object.assign(new Error(`${sym} is not in the SEC's list of fund tickers.`), { status: 404 });
  const atom = await (await get(`https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=${mf.series}&type=NPORT-P&dateb=&owner=include&count=10&output=atom`)).text();
  const acc = atom.match(/<accession-number>([^<]+)<\/accession-number>/)?.[1];
  const filed = atom.match(/<filing-date>([^<]+)<\/filing-date>/)?.[1] ?? null;
  if (!acc) throw Object.assign(new Error(`No Form N-PORT holdings filing found for ${sym}. Unit trusts such as SPY and some funds file differently; upload a holdings CSV instead.`), { status: 404 });
  const folder = `https://www.sec.gov/Archives/edgar/data/${mf.cik}/${acc.replace(/-/g, "")}`;
  const xml = await (await get(`${folder}/primary_doc.xml`)).text();
  const items = xml.match(/<invstOrSec>[\s\S]*?<\/invstOrSec>/g) ?? [];
  const holdings = items.map((s) => ({
    name: unesc(tag(s, "name")),
    ticker: s.match(/<ticker value="([^"]+)"/)?.[1] ?? "",
    cur: s.match(/curCd="([^"]+)"/)?.[1] ?? tag(s, "curCd") ?? "USD",
    ctry: tag(s, "invCountry"),
    cat: tag(s, "assetCat"),
    pct: parseFloat(tag(s, "pctVal") ?? "0"),
  })).filter((h) => isFinite(h.pct) && h.pct > 0);
  const data = {
    ticker: sym,
    series: mf.series,
    name: unesc(tag(xml, "seriesName")) || sym,
    registrant: unesc(tag(xml, "regName")),
    asof: tag(xml, "repPdDate"),
    filed,
    url: `${folder}/${acc}-index.htm`,
    holdings,
  };
  holdCache.set(sym, { at: Date.now(), data });
  return data;
}
