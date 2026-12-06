"""Formula registry for the Financial Analyst module (Agents 6F and 6F1 to 6F4).

Each entry mirrors one row of references/financial-formulas.md. Entries with a
function are recomputed by the trace validator from the inputs an agent records.
Entries without a function are estimated outside the trace (regressions, series,
eigen-decompositions) or are qualitative frameworks; agents must still cite them.
"""
from math import erf, exp, isclose, log, sinh, sqrt


AREAS = {"6F1": "accounting", "6F2": "treasury", "6F3": "trading", "6F4": "forecasting"}


def _phi(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def _binary(*signals):
    if any(s not in (0, 1) for s in signals):
        raise ValueError("F-score signals must each be 0 or 1")
    return sum(signals)


def _roll(cov):
    if cov > 0:
        raise ValueError("Roll spread is undefined for a positive serial covariance")
    return 2 * sqrt(-cov)


def _bs_call(spot, strike, years, rate, vol):
    if min(spot, strike, years, vol) <= 0:
        raise ValueError("Black-Scholes inputs must be positive")
    d1 = (log(spot / strike) + (rate + vol * vol / 2) * years) / (vol * sqrt(years))
    return spot * _phi(d1) - strike * exp(-rate * years) * _phi(d1 - vol * sqrt(years))


def _ratio(a, b):
    if b == 0:
        raise ValueError("division by zero")
    return a / b


# id: (area, name, ordered input names or None, function or None, source keys)
FORMULAS = {
    # Accounting analysis (Agent 6F1)
    "ACC-01": ("accounting", "Beneish M-score (eight-variable)",
               ("DSRI", "GMI", "AQI", "SGI", "DEPI", "SGAI", "TATA", "LVGI"),
               lambda DSRI, GMI, AQI, SGI, DEPI, SGAI, TATA, LVGI: -4.84 + 0.920 * DSRI + 0.528 * GMI + 0.404 * AQI
               + 0.892 * SGI + 0.115 * DEPI - 0.172 * SGAI + 4.679 * TATA - 0.327 * LVGI, ("Beneish1999", "BLN2013")),
    "ACC-02": ("accounting", "Altman Z-score (public manufacturers)", ("X1", "X2", "X3", "X4", "X5"),
               lambda X1, X2, X3, X4, X5: 1.2 * X1 + 1.4 * X2 + 3.3 * X3 + 0.6 * X4 + 1.0 * X5, ("Altman1968",)),
    "ACC-03": ("accounting", "Piotroski F-score",
               ("ROA", "dROA", "CFO", "ACCRUAL", "dLEVER", "dLIQUID", "EQ_OFFER", "dMARGIN", "dTURN"),
               _binary, ("Piotroski2000",)),
    "ACC-04": ("accounting", "Sloan balance-sheet accruals scaled by average total assets",
               ("d_current_assets", "d_cash", "d_current_liabilities", "d_short_term_debt", "d_taxes_payable",
                "depreciation", "average_total_assets"),
               lambda d_current_assets, d_cash, d_current_liabilities, d_short_term_debt, d_taxes_payable, depreciation,
               average_total_assets: _ratio((d_current_assets - d_cash) - (d_current_liabilities - d_short_term_debt
                                             - d_taxes_payable) - depreciation, average_total_assets), ("Sloan1996",)),
    "ACC-05": ("accounting", "Return on common equity decomposition (Nissim-Penman)", ("RNOA", "FLEV", "NBC"),
               lambda RNOA, FLEV, NBC: RNOA + FLEV * (RNOA - NBC), ("NissimPenman2001",)),
    "ACC-06": ("accounting", "Residual income valuation", None, None, ("Ohlson1995",)),
    "ACC-07": ("accounting", "Misstatement prediction model (F-score of Dechow et al.)", None, None, ("Dechow2011",)),
    "ACC-08": ("accounting", "Quality characteristics screen", None, None, ("Hsu2019",)),
    # Treasury analysis (Agent 6F2)
    "TRE-01": ("treasury", "Cash conversion cycle", ("DIO", "DSO", "DPO"),
               lambda DIO, DSO, DPO: DIO + DSO - DPO, ("RichardsLaughlin1980", "Kukeli2025")),
    "TRE-02": ("treasury", "Days inventory outstanding", ("inventory", "cost_of_goods_sold", "days"),
               lambda inventory, cost_of_goods_sold, days: _ratio(inventory, cost_of_goods_sold) * days, ("RichardsLaughlin1980",)),
    "TRE-03": ("treasury", "Days sales outstanding", ("receivables", "revenue", "days"),
               lambda receivables, revenue, days: _ratio(receivables, revenue) * days, ("RichardsLaughlin1980",)),
    "TRE-04": ("treasury", "Days payables outstanding", ("payables", "cost_of_goods_sold", "days"),
               lambda payables, cost_of_goods_sold, days: _ratio(payables, cost_of_goods_sold) * days, ("RichardsLaughlin1980",)),
    "TRE-05": ("treasury", "Cash-to-assets ratio", ("cash_and_marketable_securities", "total_assets"),
               lambda cash_and_marketable_securities, total_assets: _ratio(cash_and_marketable_securities, total_assets),
               ("Opler1999", "Bates2009")),
    "TRE-06": ("treasury", "Liquidity runway under disruption (months; skill-defined)",
               ("cash_and_marketable_securities", "undrawn_committed_lines", "monthly_net_cash_outflow"),
               lambda cash_and_marketable_securities, undrawn_committed_lines, monthly_net_cash_outflow:
               _ratio(cash_and_marketable_securities + undrawn_committed_lines, monthly_net_cash_outflow),
               ("Opler1999", "Sufi2009")),
    "TRE-07": ("treasury", "Exchange-rate exposure coefficient", None, None, ("Jorion1990",)),
    "TRE-08": ("treasury", "Liquidity coverage ratio (percent)", ("HQLA", "net_cash_outflows_30d"),
               lambda HQLA, net_cash_outflows_30d: 100 * _ratio(HQLA, net_cash_outflows_30d), ("DoerrDrehmann2026",)),
    "TRE-09": ("treasury", "Hedging and liquidity policy assessment", None, None,
               ("Froot1993", "AllayannisWeston2001", "Bartram2011", "Ghoddusi2023", "Dittmar2003")),
    # Trading and market analysis (Agent 6F3)
    "TRD-01": ("trading", "Amihud illiquidity (ILLIQ)", ("sum_abs_return_over_dollar_volume", "days"),
               lambda sum_abs_return_over_dollar_volume, days: _ratio(sum_abs_return_over_dollar_volume, days), ("Amihud2002",)),
    "TRD-02": ("trading", "Roll effective spread", ("serial_price_change_covariance",), _roll, ("Roll1984",)),
    "TRD-03": ("trading", "Sharpe ratio", ("mean_return", "risk_free_rate", "return_std"),
               lambda mean_return, risk_free_rate, return_std: _ratio(mean_return - risk_free_rate, return_std), ("Lo2002",)),
    "TRD-04": ("trading", "Sharpe ratio standard error (IID returns)", ("sharpe_ratio", "observations"),
               lambda sharpe_ratio, observations: sqrt(_ratio(1 + sharpe_ratio ** 2 / 2, observations)), ("Lo2002",)),
    "TRD-05": ("trading", "Financial turbulence (Mahalanobis distance)", None, None, ("KritzmanLi2010",)),
    "TRD-06": ("trading", "Absorption ratio", None, None, ("Kritzman2011",)),
    "TRD-07": ("trading", "Market impact from relative trade size", ("impact_coefficient", "dollar_traded", "dollar_volume"),
               lambda impact_coefficient, dollar_traded, dollar_volume: impact_coefficient * _ratio(dollar_traded, dollar_volume),
               ("Li2019",)),
    "TRD-08": ("trading", "Implementation shortfall (basis points)", ("side", "decision_price", "execution_price"),
               lambda side, decision_price, execution_price: 10000 * side * _ratio(execution_price - decision_price, decision_price),
               ("Perold1988",)),
    "TRD-09": ("trading", "Almgren-Chriss optimal holdings remaining", ("total_shares", "kappa", "horizon", "elapsed"),
               lambda total_shares, kappa, horizon, elapsed: total_shares * sinh(kappa * (horizon - elapsed)) / sinh(kappa * horizon),
               ("AlmgrenChriss2001",)),
    "TRD-10": ("trading", "Event-study abnormal return (market model)", ("stock_return", "alpha", "beta", "market_return"),
               lambda stock_return, alpha, beta, market_return: stock_return - (alpha + beta * market_return), ("MacKinlay1997",)),
    "TRD-11": ("trading", "Black-Scholes European call value", ("spot", "strike", "years", "rate", "volatility"),
               lambda spot, strike, years, rate, volatility: _bs_call(spot, strike, years, rate, volatility), ("BlackScholes1973",)),
    "TRD-12": ("trading", "Geopolitical risk index reading", None, None, ("CaldaraIacoviello2022", "Enescu2026", "Benameur2026")),
    "TRD-13": ("trading", "Expected shortfall (coherent tail risk)", None, None, ("Artzner1999",)),
    "TRD-14": ("trading", "Customer-supplier return linkage", None, None, ("CohenFrazzini2008", "Shahrur2010")),
    # Finance operations and forecasting (Agent 6F4)
    "FOR-01": ("forecasting", "Mean absolute scaled error (MASE)", ("forecast_mae", "in_sample_naive_mae"),
               lambda forecast_mae, in_sample_naive_mae: _ratio(forecast_mae, in_sample_naive_mae), ("HyndmanKoehler2006",)),
    "FOR-02": ("forecasting", "Diebold-Mariano statistic", ("mean_loss_differential", "long_run_variance", "observations"),
               lambda mean_loss_differential, long_run_variance, observations:
               mean_loss_differential / sqrt(_ratio(long_run_variance, observations)), ("DieboldMariano1995",)),
    "FOR-03": ("forecasting", "Profitability partial adjustment (one year ahead)", ("current_roa", "expected_roa", "adjustment_rate"),
               lambda current_roa, expected_roa, adjustment_rate: current_roa + adjustment_rate * (expected_roa - current_roa),
               ("FamaFrench2000",)),
    "FOR-04": ("forecasting", "Cross-sectional earnings forecast model", None, None, ("HVZ2012",)),
    "FOR-05": ("forecasting", "Price-scaled forecast error", ("actual", "forecast", "price"),
               lambda actual, forecast, price: _ratio(actual - forecast, price), ("KwagShrieves2006", "Chan2007")),
    "FOR-06": ("forecasting", "Supply-disruption revenue haircut (skill-defined)",
               ("base_revenue", "dependent_share", "supply_shortfall", "substitution_rate"),
               lambda base_revenue, dependent_share, supply_shortfall, substitution_rate:
               base_revenue * (1 - dependent_share * supply_shortfall * (1 - substitution_rate)),
               ("HendricksSinghal2005", "BarrotSauvagnat2016", "Carvalho2021")),
    "FOR-07": ("forecasting", "Stress-scenario floor and model-uncertainty check", None, None,
               ("Abdymomunov2015", "KapinosMitnik2016", "GrossPoblacion2019")),
}


def check_metric(metric):
    """Recompute one 'calculated' metric. Return True when a recomputation was performed."""
    fid = metric["formula_id"]
    if fid not in FORMULAS:
        raise ValueError(f"{metric['metric_id']}: unknown formula {fid}")
    _, name, names, fn, _ = FORMULAS[fid]
    if metric["method"] != "calculated" or fn is None:
        return False
    given = {}
    for item in metric["inputs"]:
        if item["name"] in given:
            raise ValueError(f"{metric['metric_id']}: input {item['name']} repeated")
        given[item["name"]] = item["value"]
    if set(given) != set(names):
        raise ValueError(f"{metric['metric_id']}: {fid} needs inputs {list(names)}")
    expected = fn(*(given[n] for n in names))
    value = metric["value_or_null"]
    if value is None or not isclose(value, expected, rel_tol=5e-3, abs_tol=5e-3):
        raise ValueError(f"{metric['metric_id']}: {name} recomputes to {expected:.6g}, not {value}")
    return True


_D = "https://doi.org/"
SOURCES = {
    "Abdymomunov2015": ("Abdymomunov, Blei and Ergashev 2015, J. Financial Services Research", _D + "10.1007/s10693-014-0194-6"),
    "AllayannisWeston2001": ("Allayannis and Weston 2001, Review of Financial Studies", _D + "10.1093/rfs/14.1.243"),
    "AlmgrenChriss2001": ("Almgren and Chriss 2001, Journal of Risk", _D + "10.21314/JOR.2001.041"),
    "Altman1968": ("Altman 1968, Journal of Finance", _D + "10.1111/j.1540-6261.1968.tb00843.x"),
    "Amihud2002": ("Amihud 2002, Journal of Financial Markets", _D + "10.1016/S1386-4181(01)00024-6"),
    "Artzner1999": ("Artzner, Delbaen, Eber and Heath 1999, Mathematical Finance", _D + "10.1111/1467-9965.00068"),
    "BLN2013": ("Beneish, Lee and Nichols 2013, Financial Analysts Journal", _D + "10.2469/faj.v69.n2.1"),
    "BarrotSauvagnat2016": ("Barrot and Sauvagnat 2016, Quarterly Journal of Economics", _D + "10.1093/qje/qjw018"),
    "Bartram2011": ("Bartram, Brown and Conrad 2011, JFQA", _D + "10.1017/S0022109011000275"),
    "Bates2009": ("Bates, Kahle and Stulz 2009, Journal of Finance", _D + "10.1111/j.1540-6261.2009.01492.x"),
    "Benameur2026": ("Benameur et al. 2026, International Journal of Financial Studies", _D + "10.3390/ijfs14110302"),
    "Beneish1999": ("Beneish 1999, Financial Analysts Journal", _D + "10.2469/faj.v55.n5.2296"),
    "BlackScholes1973": ("Black and Scholes 1973, Journal of Political Economy", _D + "10.1086/260062"),
    "CaldaraIacoviello2022": ("Caldara and Iacoviello 2022, American Economic Review", _D + "10.1257/aer.20191823"),
    "Carvalho2021": ("Carvalho, Nirei, Saito and Tahbaz-Salehi 2021, Quarterly Journal of Economics", _D + "10.1093/qje/qjaa044"),
    "Chan2007": ("Chan, Karceski and Lakonishok 2007, JFQA", _D + "10.1017/S0022109000003434"),
    "CohenFrazzini2008": ("Cohen and Frazzini 2008, Journal of Finance", _D + "10.1111/j.1540-6261.2008.01379.x"),
    "Dechow2011": ("Dechow, Ge, Larson and Sloan 2011, Contemporary Accounting Research", _D + "10.1111/j.1911-3846.2010.01041.x"),
    "DieboldMariano1995": ("Diebold and Mariano 1995, J. Business and Economic Statistics", _D + "10.1080/07350015.1995.10524599"),
    "Dittmar2003": ("Dittmar, Mahrt-Smith and Servaes 2003, JFQA",
                    "https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/abs/"
                    "international-corporate-governance-and-corporate-cash-holdings/554C718EB43FAD952F57D4349C31393B"),
    "DoerrDrehmann2026": ("Doerr and Drehmann 2026, J. Financial Services Research", _D + "10.1007/s10693-026-00473-5"),
    "Enescu2026": ("Enescu and Raileanu Szeles 2026, International Journal of Financial Studies", _D + "10.3390/ijfs14040085"),
    "FamaFrench2000": ("Fama and French 2000, Journal of Business", _D + "10.1086/209638"),
    "Froot1993": ("Froot, Scharfstein and Stein 1993, Journal of Finance", _D + "10.1111/j.1540-6261.1993.tb05123.x"),
    "Ghoddusi2023": ("Ghoddusi, Titman and Tompaidis 2023, JFQA", _D + "10.1017/S0022109022001478"),
    "GrossPoblacion2019": ("Gross and Poblacion 2019, J. Financial Services Research", _D + "10.1007/s10693-017-0275-4"),
    "HVZ2012": ("Hou, van Dijk and Zhang 2012, Journal of Accounting and Economics", _D + "10.1016/j.jacceco.2011.12.001"),
    "HendricksSinghal2005": ("Hendricks and Singhal 2005, Production and Operations Management", _D + "10.1111/j.1937-5956.2005.tb00008.x"),
    "Hsu2019": ("Hsu, Kalesnik and Kose 2019, Financial Analysts Journal", _D + "10.1080/0015198X.2019.1567194"),
    "HyndmanKoehler2006": ("Hyndman and Koehler 2006, International Journal of Forecasting", _D + "10.1016/j.ijforecast.2006.03.001"),
    "Jorion1990": ("Jorion 1990, Journal of Business", _D + "10.1086/296510"),
    "KapinosMitnik2016": ("Kapinos and Mitnik 2016, J. Financial Services Research", _D + "10.1007/s10693-015-0228-8"),
    "Kritzman2011": ("Kritzman, Li, Page and Rigobon 2011, Journal of Portfolio Management", _D + "10.3905/jpm.2011.37.4.112"),
    "KritzmanLi2010": ("Kritzman and Li 2010, Financial Analysts Journal", _D + "10.2469/faj.v66.n5.3"),
    "Kukeli2025": ("Kukeli et al. 2025, International Journal of Financial Studies", _D + "10.3390/ijfs13020086"),
    "KwagShrieves2006": ("Kwag and Shrieves 2006, Financial Analysts Journal", _D + "10.2469/faj.v62.n1.4060"),
    "Li2019": ("Li, Chow, Pickard and Garg 2019, Financial Analysts Journal", _D + "10.1080/0015198X.2019.1567190"),
    "Lo2002": ("Lo 2002, Financial Analysts Journal", _D + "10.2469/faj.v58.n4.2453"),
    "MacKinlay1997": ("MacKinlay 1997, Journal of Economic Literature", "https://www.jstor.org/stable/2729691"),
    "NissimPenman2001": ("Nissim and Penman 2001, Review of Accounting Studies", _D + "10.1023/A:1011338221623"),
    "Ohlson1995": ("Ohlson 1995, Contemporary Accounting Research", _D + "10.1111/j.1911-3846.1995.tb00461.x"),
    "Opler1999": ("Opler, Pinkowitz, Stulz and Williamson 1999, Journal of Financial Economics", _D + "10.1016/S0304-405X(99)00003-3"),
    "Perold1988": ("Perold 1988, Journal of Portfolio Management", _D + "10.3905/jpm.1988.409150"),
    "Piotroski2000": ("Piotroski 2000, Journal of Accounting Research", _D + "10.2307/2672906"),
    "RichardsLaughlin1980": ("Richards and Laughlin 1980, Financial Management", _D + "10.2307/3665310"),
    "Roll1984": ("Roll 1984, Journal of Finance", _D + "10.1111/j.1540-6261.1984.tb03897.x"),
    "Shahrur2010": ("Shahrur, Becker and Rosenfeld 2010, Financial Analysts Journal", _D + "10.2469/faj.v66.n3.8"),
    "Sloan1996": ("Sloan 1996, The Accounting Review", _D + "10.2308/tar-9608042309"),
    "Sufi2009": ("Sufi 2009, Review of Financial Studies", _D + "10.1093/revfin/hhm007"),
}
