# Literature review: financial analysis for scenario exposure

BLUF: Peer-reviewed work supports four kinds of check on a fund's scenario exposure. Accounting checks cover earnings quality and distress risk. Treasury checks cover liquidity runway, working capital and hedging. Market checks cover illiquidity, execution cost and tail risk. Forecasting checks cover revenue paths and forecast accuracy. The skill uses these checks only as advisory evidence. No study listed here measures how a particular PESTEL scenario affects a particular holding. The two formulas that connect the checks to the scenario, TRE-06 and FOR-06, are therefore labeled skill-defined.

## Scope and method

- **Priority journals.**
  - The search started with four journals:
    - [Financial Analysts Journal](https://rpc.cfainstitute.org/research/financial-analysts-journal)
    - [Journal of Financial Services Research](https://link.springer.com/journal/10693)
    - [Journal of Financial and Quantitative Analysis](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis)
    - [International Journal of Financial Studies](https://www.mdpi.com/journal/ijfs)
  - Where a standard formula originated in another journal, the original paper is cited and labeled "foundational".
- **Verification.**
  - Every citation was checked against its DOI record.
  - Findings are stated only where the abstract or publisher summary was read.
  - Impact-factor figures from search summaries were not verified and are not used.
- **Formulas.** Each formula appears with an ID in [financial-formulas.md](financial-formulas.md) and in `scripts/fin_formulas.py`.

## 1. Accounting analysis (Agent 6F1)

**Earnings manipulation.**
- [Beneish (1999)](https://doi.org/10.2469/faj.v55.n5.2296) profiles manipulators and gives an eight-variable model (ACC-01). He reports that it "identifies approximately half of the companies involved in earnings manipulation prior to public discovery."
- [Beneish, Lee and Nichols (2013)](https://doi.org/10.2469/faj.v69.n2.1) show that the M-score predicts lower returns in every decile sorted by size, book-to-market, momentum, accruals and short interest. They find the effect strongest among low-accrual stocks.
- [Dechow, Ge, Larson and Sloan (2011)](https://doi.org/10.1111/j.1911-3846.2010.01041.x) provide an alternative misstatement model (ACC-07).

**Accrual quality.**
- [Sloan (1996)](https://doi.org/10.2308/tar-9608042309) defines balance-sheet accruals (ACC-04).
- He shows that the accrual component of earnings is less persistent than the cash component.
- Under a scenario shock, this tells the analyst whether reported margins rest on cash.

**Distress and fundamental strength.**
- [Altman (1968)](https://doi.org/10.1111/j.1540-6261.1968.tb00843.x) gives the five-ratio Z-score (ACC-02), estimated on publicly held manufacturers.
- [Piotroski (2000)](https://doi.org/10.2307/2672906) gives the nine-signal F-score (ACC-03). Among high book-to-market firms, selecting strong firms raised mean returns by at least 7.5% a year. A long–short version earned 23% a year over 1976–1996.
- [Hsu, Kalesnik and Kose (2019)](https://doi.org/10.1080/0015198X.2019.1567194) test which "quality" dimensions carry a premium. Profitability, accounting quality, payout/dilution and investment do. Capital structure, earnings stability and profitability growth show little. This is the basis for the ACC-08 screen.

**Profitability structure and value.**
- [Nissim and Penman (2001)](https://doi.org/10.1023/A:1011338221623) separate operating from financing returns (ACC-05). They document typical ratio values for 1963–1999 for use as forecasting benchmarks.
- [Ohlson (1995)](https://doi.org/10.1111/j.1911-3846.1995.tb00461.x) links value to book value plus discounted residual income (ACC-06).

**Limits.**
- Each model is valid only for the population it was estimated on.
- The agent must note when a holding falls outside that population, for example a non-manufacturer scored with the Z-score.

## 2. Treasury analysis (Agent 6F2)

**Working capital.**
- [Richards and Laughlin (1980)](https://doi.org/10.2307/3665310) introduced the cash conversion cycle (TRE-01 to TRE-04).
- [Kukeli et al. (2025)](https://doi.org/10.3390/ijfs13020086) in the International Journal of Financial Studies study how the cycle relates to profitability during economic crises. They define it as inventory conversion plus collection minus deferral periods.

**Cash holdings.**
- [Opler, Pinkowitz, Stulz and Williamson (1999)](https://doi.org/10.1016/S0304-405X(99)00003-3) find that US firms with strong growth opportunities and riskier cash flows hold more cash, and firms with better market access hold less. Large changes in excess cash come mainly from operating losses (TRE-05).
- [Bates, Kahle and Stulz (2009)](https://doi.org/10.1111/j.1540-6261.2009.01492.x) show that the average cash-to-assets ratio of US industrial firms more than doubled from 1980 to 2006, largely because cash flows became riskier.
- [Dittmar, Mahrt-Smith and Servaes (2003)](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/abs/international-corporate-governance-and-corporate-cash-holdings/554C718EB43FAD952F57D4349C31393B) study more than 11,000 firms in 45 countries (JFQA). Firms in countries with weak shareholder protection hold up to twice as much cash.

**Credit lines.**
- [Sufi (2009)](https://doi.org/10.1093/revfin/hhm007) finds that lines of credit substitute for cash only for firms that keep high cash flow, because cash-flow covenants restrict access.
- The skill-defined runway (TRE-06) therefore removes undrawn lines when covenants are at risk.

**Hedging.**
- [Froot, Scharfstein and Stein (1993)](https://doi.org/10.1111/j.1540-6261.1993.tb05123.x) argue that hedging adds value by ensuring internal funds for investment.
- [Allayannis and Weston (2001)](https://doi.org/10.1093/rfs/14.1.243) find a foreign-currency hedging premium of about 4.87% of firm value among 720 large US firms.
- [Bartram, Brown and Conrad (2011)](https://doi.org/10.1017/S0022109011000275) match users and non-users across 47 countries (JFQA). They find that derivative use lowers total and systematic risk, and that users performed better in the 2001–2002 downturn.
- [Ghoddusi, Titman and Tompaidis (2023)](https://doi.org/10.1017/S0022109022001478) model commodity hedging (JFQA).
- Together these papers support the qualitative framework TRE-09.

**Currency exposure.**
- [Jorion (1990)](https://doi.org/10.1086/296510) finds that US multinationals' exchange-rate exposure rises with their share of foreign operations (TRE-07).

**Banks.**
- [Doerr and Drehmann (2026)](https://doi.org/10.1007/s10693-026-00473-5) review a decade of the Liquidity Coverage Ratio (TRE-08) in the Journal of Financial Services Research.
- They find that it raises banks' high-quality liquid assets but can crowd out lending.

## 3. Trading and market analysis (Agent 6F3)

**Liquidity.**
- [Amihud (2002)](https://doi.org/10.1016/S1386-4181(01)00024-6) defines ILLIQ as the daily ratio of absolute return to dollar volume, averaged over a period (TRD-01).
- [Roll (1984)](https://doi.org/10.1111/j.1540-6261.1984.tb03897.x) infers the effective spread from serial price-change covariance (TRD-02).
- [Pereira and Zhang (2010)](https://doi.org/10.1017/S0022109010000323) model liquidity as a stochastic price impact (JFQA).

**Execution cost.**
- [Li, Chow, Pickard and Garg (2019)](https://doi.org/10.1080/0015198X.2019.1567190) model market impact as proportional to the traded share of dollar volume (TRD-07).
- [Perold (1988)](https://doi.org/10.3905/jpm.1988.409150) defines implementation shortfall (TRD-08).
- [Almgren and Chriss (2001)](https://doi.org/10.21314/JOR.2001.041) derive the optimal liquidation path (TRD-09).

**Risk and its estimation error.**
- [Lo (2002)](https://doi.org/10.2469/faj.v58.n4.2453) derives the sampling distribution of the Sharpe ratio (TRD-03, TRD-04).
- [Kritzman and Li (2010)](https://doi.org/10.2469/faj.v66.n5.3) measure financial turbulence as a Mahalanobis distance (TRD-05).
- [Kritzman, Li, Page and Rigobon (2011)](https://doi.org/10.3905/jpm.2011.37.4.112) define the absorption ratio (TRD-06).
- [Artzner, Delbaen, Eber and Heath (1999)](https://doi.org/10.1111/1467-9965.00068) set out the axioms for coherent risk measures behind expected shortfall (TRD-13).

**Events and geopolitical risk.**
- [MacKinlay (1997)](https://www.jstor.org/stable/2729691) sets out the event-study method (TRD-10).
- [Caldara and Iacoviello (2022)](https://doi.org/10.1257/aer.20191823) build a news-based geopolitical risk index. Higher readings foreshadow lower investment and employment and larger downside risks (TRD-12).
- In the International Journal of Financial Studies:
  - [Enescu and Răileanu Szeles (2026)](https://doi.org/10.3390/ijfs14040085) take a quantile approach to geopolitical risk and stock markets.
  - [Benameur et al. (2026)](https://doi.org/10.3390/ijfs14110302) cluster the dynamic market responses to armed conflict.

**Supply-chain linkages.**
- [Cohen and Frazzini (2008)](https://doi.org/10.1111/j.1540-6261.2008.01379.x) show that prices do not promptly incorporate news about economically linked firms. A customer–supplier strategy earned monthly alphas above 150 basis points.
- [Shahrur, Becker and Rosenfeld (2010)](https://doi.org/10.2469/faj.v66.n3.8) extend the evidence to 22 developed markets (TRD-14).

**Options.**
- [Black and Scholes (1973)](https://doi.org/10.1086/260062) give the European option value (TRD-11).

## 4. Finance operations and forecasting (Agent 6F4)

**Forecast accuracy.**
- [Hyndman and Koehler (2006)](https://doi.org/10.1016/j.ijforecast.2006.03.001) find many common accuracy measures inadequate or degenerate. They propose the mean absolute scaled error as the standard (FOR-01).
- [Diebold and Mariano (1995)](https://doi.org/10.1080/07350015.1995.10524599) give a test of equal predictive accuracy (FOR-02).

**Mean reversion.**
- [Fama and French (2000)](https://doi.org/10.1086/209638) estimate profitability mean reversion at about 38% a year in a simple partial-adjustment model.
- They also find that reversion is faster below the mean and far from it (FOR-03).

**Model-based forecasts and bias.**
- [Hou, van Dijk and Zhang (2012)](https://doi.org/10.1016/j.jacceco.2011.12.001) show that cross-sectional earnings forecasts beat analysts' forecasts on coverage, bias and earnings response (FOR-04).
- [Kwag and Shrieves (2006)](https://doi.org/10.2469/faj.v62.n1.4060) document chronic bias in consensus forecasts.
- [Chan, Karceski and Lakonishok (2007)](https://doi.org/10.1017/S0022109000003434) link shifts in earnings surprises to analysts' investment-banking conflicts (JFQA).
- Together these papers support FOR-05.

**Disruption evidence behind FOR-06.**
- [Hendricks and Singhal (2005)](https://doi.org/10.1111/j.1937-5956.2005.tb00008.x) study 827 disruption announcements. They report average abnormal returns near −40% from one year before to two years after, and 13.5% higher equity risk.
- [Barrot and Sauvagnat (2016)](https://doi.org/10.1093/qje/qjw018) find that shocks to suppliers impose large output losses on customers, especially for specific inputs.
- [Carvalho, Nirei, Saito and Tahbaz-Salehi (2021)](https://doi.org/10.1093/qje/qjaa044) trace the 2011 Japan earthquake along supply chains. They estimate that it cut Japan's real GDP growth by 0.47 percentage point.
- FOR-06 turns these mechanisms into a per-holding revenue haircut. It is a skill-defined construction; none of these papers estimates it.

**Stress testing.**
- In the Journal of Financial Services Research:
  - [Abdymomunov, Blei and Ergashev (2015)](https://doi.org/10.1007/s10693-014-0194-6) integrate stress scenarios into risk models so that stressed estimates do not fall below historical ones.
  - [Kapinos and Mitnik (2016)](https://doi.org/10.1007/s10693-015-0228-8) give a top-down stress-testing approach.
  - [Gross and Población (2019)](https://doi.org/10.1007/s10693-017-0275-4) show that model uncertainty is a large share of stress-test uncertainty.
- Together these papers support FOR-07.

## 5. Gaps and how the skill handles them

- **No direct scenario-to-holding model.**
  - The literature measures firm characteristics and past disruptions.
  - Agents must trace the inputs to TRE-06 and FOR-06 to dated evidence or scenario stipulations.
- **Population limits.**
  - Altman, Piotroski and Beneish were estimated on specific samples.
  - Agents state when a holding falls outside them.
- **Advisory only.**
  - The exposure index, grade and counts come only from the rubric v0.1 calculator.
  - Financial findings appear in limitations, change indicators and watch metrics.
