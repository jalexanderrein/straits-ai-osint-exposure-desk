# straits.ai OSINT Exposure Desk

<!-- mcp-name: io.github.jalexanderrein/straits-osint-exposure-desk -->

See how a world event reaches every holding in a fund. Give it a fund and a scenario, such as an export ban, a war, a sanctions package or a natural disaster. It traces the scenario through each holding with a 20-role PESTEL agent workflow (political, economic, social, technological, environmental and legal). An advisory Financial Analyst covers accounting, treasury, trading and forecasting. An independent challenger reviews the result before release, and the output is a three-part PDF report: a one-page Executive Summary, a Management Report and a Technical Report with linked sources.

Confirmed, possible and unresolved effects stay separate, and every issuer-specific call has to cite a dated filing, holdings file or publication. This is research output, not investment advice.

Live demo: [straits-ai-financialdisruptionanalysis-osint.pplx.app](https://straits-ai-financialdisruptionanalysis-osint.pplx.app) · Source: [github.com/jalexanderrein/straits-ai-osint-exposure-desk](https://github.com/jalexanderrein/straits-ai-osint-exposure-desk)

## What's included

- **Skill** `assess-fund-exposure`: the live-run procedure, the approved prompt pack v0.3, JSON contracts, the scoring rubric v0.1, the financial formula library and the report guide.
- **Command** `/assess-fund-exposure:assess <fund> <scenario>`: runs the whole workflow.
- **MCP server** `exposure-desk`: nine tools any MCP client can call.

| Tool | What it does |
|---|---|
| `start_assessment(fund, scenario)` | Returns the run context and the ordered 20-role workflow |
| `get_role_prompt(role)` | Returns the approved instructions for one role |
| `check_response` | Checks one role response against its JSON contract |
| `validate_trace(final)` | Audits a whole run: handoffs, routing, recomputed formulas and review state |
| `calculate_metrics` | Returns the exposure index and grade, breadth, exposed NAV, direction and ranked drivers |
| `render_report(output_pdf)` | Writes the three-part PDF report |
| `list_examples` | Lists the reviewed GTEK and QQQ example runs, when they're available |
| `get_fixture`, `self_test` | Synthetic replays and known-answer checks |

The calling model does the research and the role calls. The server supplies the prompts and contracts and runs the deterministic calculator, validator and report renderer.

## Install

Claude Code:

```
/plugin marketplace add jalexanderrein/straits-ai-osint-exposure-desk
/plugin install assess-fund-exposure@straits-ai
```

Any MCP client (Claude Desktop, Cursor and others), from PyPI:

```json
{
  "mcpServers": {
    "exposure-desk": {
      "command": "uvx",
      "args": ["straits-osint-exposure-desk==0.3.0"]
    }
  }
}
```

Or `pip install straits-osint-exposure-desk`, then run `straits-osint-exposure-desk` (stdio) or `straits-osint-exposure-desk --self-check`.

## Requirements

Python 3.9 or later. The MCP server and calculator use only the standard library. PDF reports use ReportLab and pypdf; the PyPI package installs them, and plugin users can run `pip install reportlab pypdf`.

## What it runs, sends and fetches

- The MCP server runs locally over stdio. It starts the bundled `scripts/pestel.py` engine as a local Python subprocess.
- It makes no network requests and sends no data anywhere. It reads only the trace files you pass it, and writes only the PDF path you choose.
- Research during a live run, such as looking up holdings and filings, is done by the host model with its own tools, under your control.
- It needs no credentials, collects no telemetry and stores nothing outside the paths you choose.

## License

MIT. Copyright (c) 2026 Joseph Alexander Rein.
