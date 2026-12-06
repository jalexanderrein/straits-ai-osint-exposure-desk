# straits.ai OSINT Exposure Desk

Analyst department in your pocket: see how a world event reaches every holding in a fund.

Live demo: https://straits-ai-financialdisruptionanalysis-osint.pplx.app

Type a scenario and agents trace it through each holding, citing the filing or dataset behind every step. A reviewer challenges the result, and the app keeps confirmed effects separate from possible ones. Anything the agents could not confirm stays marked as unresolved.

The demo replays a saved run on Goldman Sachs' Future Tech Leaders Equity ETF (GTEK), using the scenario "China strikes Taiwan; no Taiwan-made chips for five years".

## Views

- **Run, Chain, Animate:** the agent run, a causal-chain Sankey from event to holdings, and an animated globe replay.
- **Holdings, What-if, Brief:** holding detail with effect calls and confidence, scenario toggles, and the three-part report.
- **Analyst:** a Financial Analyst agent with accounting, treasury, trading and forecasting subagents (Altman Z, cash conversion cycle, Amihud illiquidity), with formula sources. Advisory only.
- **Treasury desk** (`#/treasury/scenario`): stack several shocks in one scenario across up to 10 funds, with structured analytic techniques and confidence language.

## Run locally

```bash
npm ci
npm run dev        # development server
npm run build      # static site in dist/public
```

`dist/public` is a static site with hash routing and can go on any static host. See [PUBLISHING.md](PUBLISHING.md) for the web, installable mobile web app and iOS (Capacitor) paths. The iOS project is in `ios/`, and `.github/workflows/ios-testflight.yml` builds it on a GitHub-hosted Mac.

## Data and disclaimer

The bundled data is a saved analysis from public filings, fund holdings and market data, with sources linked in the app. It is a research demonstration, not investment advice. Holdings and prices are as of the dates shown in the app.

## License

MIT. See [LICENSE](LICENSE).
