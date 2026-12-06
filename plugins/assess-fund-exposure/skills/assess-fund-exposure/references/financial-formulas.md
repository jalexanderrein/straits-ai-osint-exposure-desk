# Financial formula library (Agents 6F and 6F1 to 6F4)

Agents cite these IDs in `formula_id` and `framework_id`. `scripts/fin_formulas.py` holds the same IDs. When an entry has a computable form, the validator recomputes every `calculated` metric from the inputs recorded in the trace. It uses the exact input names listed here, with a tolerance of 0.5% relative or 0.005 absolute. Entries marked "estimated outside the trace" need series, regressions or eigen-decompositions. Report them as `estimated` or `reported`, with a method note and evidence. The library also marks two skill-defined bridge formulas. They are constructions for this skill, not published models.

Sources are listed in [financial-analyst-literature.md](financial-analyst-literature.md). Every result is advisory. It never changes severity, materiality, weights, the exposure index, the grade or the counts.

## Accounting analysis (Agent 6F1)

| ID | Name | Formula and inputs | Interpretation and limits | Source |
|---|---|---|---|---|
| ACC-01 | Beneish M-score | \(M = -4.84 + 0.920\,DSRI + 0.528\,GMI + 0.404\,AQI + 0.892\,SGI + 0.115\,DEPI - 0.172\,SGAI + 4.679\,TATA - 0.327\,LVGI\). Inputs: `DSRI, GMI, AQI, SGI, DEPI, SGAI, TATA, LVGI`. DSRI = (AR/Sales)ₜ ÷ (AR/Sales)ₜ₋₁; GMI = GMₜ₋₁ ÷ GMₜ; AQI = [1 − (CA + PPE + securities)/TA]ₜ ÷ same ratio ₜ₋₁; SGI = Salesₜ ÷ Salesₜ₋₁ | M above −1.78 flags possible earnings manipulation. Beneish reports that the model identifies about half of manipulators before public discovery, so it also misses many. A flag is a reason to look more closely, not a finding of fraud | Beneish 1999; Beneish, Lee and Nichols 2013 |
| ACC-02 | Altman Z-score | \(Z = 1.2X_1 + 1.4X_2 + 3.3X_3 + 0.6X_4 + 1.0X_5\). Inputs: `X1` WC/TA, `X2` RE/TA, `X3` EBIT/TA, `X4` market value of equity ÷ book total liabilities, `X5` sales/TA | Below 1.81 is the distress zone, 1.81–2.99 the grey zone and above 2.99 the safe zone. The model was estimated on a sample of 66 publicly held manufacturers, half of them bankrupt. Note it when the holding is a non-manufacturer or a non-US firm | Altman 1968 |
| ACC-03 | Piotroski F-score | \(F = \sum\) of nine 0/1 signals. Inputs: `ROA, dROA, CFO, ACCRUAL, dLEVER, dLIQUID, EQ_OFFER, dMARGIN, dTURN` | 8–9 indicates strong fundamentals and 0–1 weak ones. The score was built for high book-to-market firms. Each input must be exactly 0 or 1 | Piotroski 2000 |
| ACC-04 | Sloan accruals | \(\text{Accruals} = [(\Delta CA - \Delta Cash) - (\Delta CL - \Delta STD - \Delta TP) - Dep] / \overline{TA}\). Inputs: `d_current_assets, d_cash, d_current_liabilities, d_short_term_debt, d_taxes_payable, depreciation, average_total_assets` | High accruals mean earnings are less persistent than cash flows. Use it to judge whether reported margins will hold under the shock | Sloan 1996 |
| ACC-05 | ROCE decomposition | \(ROCE = RNOA + FLEV \times (RNOA - NBC)\). Inputs: `RNOA, FLEV, NBC` | Separates operating return from leverage. A scenario that cuts RNOA below NBC makes leverage harmful | Nissim and Penman 2001 |
| ACC-06 | Residual income valuation | \(V_0 = B_0 + \sum_t E[(ROE_t - r)B_{t-1}]/(1+r)^t\). Estimated outside the trace | An anchor for how much of the value depends on future abnormal earnings that the scenario could remove | Ohlson 1995 |
| ACC-07 | Misstatement prediction model | Logistic model on accrual quality, performance, non-financial and market variables. Estimated outside the trace | An alternative to ACC-01 built from SEC enforcement cases. Report the published score with its source | Dechow, Ge, Larson and Sloan 2011 |
| ACC-08 | Quality characteristics screen | Qualitative framework | Hsu, Kalesnik and Kose found a premium for profitability, accounting quality, payout/dilution and investment, and little for capital structure, earnings stability or profitability growth. Judge each holding on the dimensions that carry the premium | Hsu, Kalesnik and Kose 2019 |

## Treasury analysis (Agent 6F2)

| ID | Name | Formula and inputs | Interpretation and limits | Source |
|---|---|---|---|---|
| TRE-01 | Cash conversion cycle | \(CCC = DIO + DSO - DPO\). Inputs: `DIO, DSO, DPO` | Days of working capital the firm must finance. A supply shock that lengthens inventory days raises the funding need | Richards and Laughlin 1980; Kukeli et al. 2025 |
| TRE-02 | Days inventory outstanding | \(DIO = \text{inventory}/\text{COGS} \times \text{days}\). Inputs: `inventory, cost_of_goods_sold, days` | Use 365 for annual data and 90 or 91 for quarterly data | Richards and Laughlin 1980 |
| TRE-03 | Days sales outstanding | \(DSO = \text{receivables}/\text{revenue} \times \text{days}\). Inputs: `receivables, revenue, days` | As above | Richards and Laughlin 1980 |
| TRE-04 | Days payables outstanding | \(DPO = \text{payables}/\text{COGS} \times \text{days}\). Inputs: `payables, cost_of_goods_sold, days` | As above | Richards and Laughlin 1980 |
| TRE-05 | Cash to assets | \(\text{cash and marketable securities}/TA\). Inputs: `cash_and_marketable_securities, total_assets` | Firms with riskier cash flows and strong growth opportunities hold more cash. Compare with peers, not with a fixed level | Opler et al. 1999; Bates, Kahle and Stulz 2009 |
| TRE-06 | Liquidity runway (skill-defined) | \((\text{cash} + \text{undrawn committed lines}) / \text{stressed monthly net outflow}\). Inputs: `cash_and_marketable_securities, undrawn_committed_lines, monthly_net_cash_outflow` | Months the firm can fund itself without new financing. This is a skill-defined bridge, not a published model. Sufi shows that credit lines substitute for cash only when cash flow stays high, so remove lines when covenants are at risk | Constructed; motivated by Opler et al. 1999 and Sufi 2009 |
| TRE-07 | FX exposure coefficient | \(R_{i,t} = \alpha_i + \beta_i\,\Delta FX_t + \gamma_i R_{m,t} + \varepsilon_{i,t}\). Estimated outside the trace | Jorion found that exposure rises with the share of foreign operations | Jorion 1990 |
| TRE-08 | Liquidity coverage ratio | \(LCR = 100 \times HQLA / \text{30-day stressed net outflows}\). Inputs: `HQLA, net_cash_outflows_30d` | Apply to bank holdings only. The LCR is a central pillar of Basel III; check the minimum in the holding's own regulatory filing | Doerr and Drehmann 2026 |
| TRE-09 | Hedging and liquidity policy | Qualitative framework | Hedging adds value when it protects funds for investment (Froot, Scharfstein and Stein). Foreign-currency hedgers show a premium of about 4.87% of firm value (Allayannis and Weston). Derivative users have lower total and systematic risk (Bartram, Brown and Conrad). Commodity hedging depends on the firm's financing constraints (Ghoddusi, Titman and Tompaidis). Where shareholder protection is weak, cash holdings reflect agency problems (Dittmar, Mahrt-Smith and Servaes) | See the Source column of each finding |

## Trading and market analysis (Agent 6F3)

| ID | Name | Formula and inputs | Interpretation and limits | Source |
|---|---|---|---|---|
| TRD-01 | Amihud illiquidity | \(ILLIQ = \frac{1}{D}\sum_d \lvert R_d\rvert / VOLD_d\). Inputs: `sum_abs_return_over_dollar_volume, days` | Price response per dollar traded. State the volume unit in `unit` | Amihud 2002 |
| TRD-02 | Roll spread | \(s = 2\sqrt{-\operatorname{cov}(\Delta P_t, \Delta P_{t-1})}\). Inputs: `serial_price_change_covariance` | Undefined when the covariance is positive. The validator rejects that case | Roll 1984 |
| TRD-03 | Sharpe ratio | \((\bar R - R_f)/\sigma\). Inputs: `mean_return, risk_free_rate, return_std` | Use the same frequency for all three inputs | Lo 2002 |
| TRD-04 | Sharpe ratio standard error (IID) | \(SE = \sqrt{(1 + SR^2/2)/T}\). Inputs: `sharpe_ratio, observations` | Holds for IID returns only. Serial correlation changes it (Lo 2002) | Lo 2002 |
| TRD-05 | Financial turbulence | \(d_t = (y_t - \mu)\Sigma^{-1}(y_t - \mu)'\). Estimated outside the trace | High readings mark unusual cross-asset moves | Kritzman and Li 2010 |
| TRD-06 | Absorption ratio | \(AR = \sum_{i=1}^{n}\sigma^2_{E_i} / \sum_{j=1}^{N}\sigma^2_{A_j}\). Estimated outside the trace | Higher values mean tighter market coupling and more fragility | Kritzman, Li, Page and Rigobon 2011 |
| TRD-07 | Market impact | \(\text{impact} = k \times \text{dollar traded}/\text{dollar volume}\). Inputs: `impact_coefficient, dollar_traded, dollar_volume` | Linear form of Li et al. Estimate or cite \(k\) | Li, Chow, Pickard and Garg 2019 |
| TRD-08 | Implementation shortfall | \(10^4 \times \text{side} \times (P_{exec} - P_{decision})/P_{decision}\) bps. Inputs: `side` (+1 buy, −1 sell), `decision_price, execution_price` | Cost against the decision price | Perold 1988 |
| TRD-09 | Almgren–Chriss holdings | \(x(t) = X\,\sinh(\kappa(T-t))/\sinh(\kappa T)\). Inputs: `total_shares, kappa, horizon, elapsed` | Optimal remaining position for an orderly exit. \(\kappa\) rises with risk aversion and volatility | Almgren and Chriss 2001 |
| TRD-10 | Abnormal return | \(AR_t = R_t - (\hat\alpha + \hat\beta R_{m,t})\). Inputs: `stock_return, alpha, beta, market_return` | Sum over the window for CAR. Use it for historical analogs | MacKinlay 1997 |
| TRD-11 | Black–Scholes call | \(C = S N(d_1) - K e^{-rT} N(d_2)\). Inputs: `spot, strike, years, rate, volatility` | Use it when a holding's exposure runs through options | Black and Scholes 1973 |
| TRD-12 | Geopolitical risk reading | GPR index level or change. Estimated outside the trace | Higher GPR foreshadows lower investment and higher downside risk. The conflict-response studies use quantile and clustering methods | Caldara and Iacoviello 2022; Enescu and Răileanu Szeles 2026; Benameur et al. 2026 |
| TRD-13 | Expected shortfall | \(ES_\alpha = E[L \mid L \ge VaR_\alpha]\). Estimated outside the trace | A coherent risk measure, unlike VaR | Artzner, Delbaen, Eber and Heath 1999 |
| TRD-14 | Customer–supplier return linkage | Qualitative framework | Prices react with a delay to news about linked firms, so watch a holding's customers and suppliers | Cohen and Frazzini 2008; Shahrur, Becker and Rosenfeld 2010 |

## Finance operations and forecasting (Agent 6F4)

| ID | Name | Formula and inputs | Interpretation and limits | Source |
|---|---|---|---|---|
| FOR-01 | MASE | \(\text{MAE}_{forecast} / \text{MAE}_{naive,\,in\text{-}sample}\). Inputs: `forecast_mae, in_sample_naive_mae` | Below 1 beats the naive forecast | Hyndman and Koehler 2006 |
| FOR-02 | Diebold–Mariano | \(DM = \bar d / \sqrt{\widehat{LRV}/T}\). Inputs: `mean_loss_differential, long_run_variance, observations` | Approximately standard normal under the null of equal accuracy | Diebold and Mariano 1995 |
| FOR-03 | Profitability partial adjustment | \(ROA_{t+1} = ROA_t + \lambda(\overline{ROA} - ROA_t)\). Inputs: `current_roa, expected_roa, adjustment_rate` | Fama and French estimate \(\lambda\) at about 0.38 a year. Adjustment is faster below the mean and far from it, so state the \(\lambda\) used | Fama and French 2000 |
| FOR-04 | Cross-sectional earnings model | Pooled regression of future earnings on firm characteristics. Estimated outside the trace | It beats analysts on coverage and bias | Hou, van Dijk and Zhang 2012 |
| FOR-05 | Price-scaled forecast error | \((\text{actual} - \text{forecast})/\text{price}\). Inputs: `actual, forecast, price` | Use past errors to correct chronic consensus bias | Kwag and Shrieves 2006; Chan, Karceski and Lakonishok 2007 |
| FOR-06 | Supply-disruption revenue haircut (skill-defined) | \(\text{base} \times [1 - \text{dependent share} \times \text{shortfall} \times (1 - \text{substitution})]\). Inputs: `base_revenue, dependent_share, supply_shortfall, substitution_rate` | A skill-defined bridge, not a published model. Trace every input to dated evidence or a scenario stipulation | Constructed; motivated by Hendricks and Singhal 2005, Barrot and Sauvagnat 2016 and Carvalho et al. 2021 |
| FOR-07 | Stress floor and model uncertainty | Qualitative rule | A stressed loss estimate must not fall below the historical-only estimate. Report the spread across models as model uncertainty | Abdymomunov, Blei and Ergashev 2015; Kapinos and Mitnik 2016; Gross and Población 2019 |
