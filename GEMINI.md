# straits.ai OSINT Exposure Desk

This extension traces how a world event reaches each holding in a fund and produces a three-part PDF report (Executive Summary, Management Report, Technical Report).

- Start with the `exposure-desk` MCP tool `start_assessment`, or run `/assess <fund> <scenario>`.
- Follow the `assess-fund-exposure` skill for the full 20-role workflow.
- Use the fund the user names and dated, verifiable sources. Never invent holdings, weights or figures.
- Run `self_test` to confirm the calculator and validator work.

The MCP server runs locally over stdio with Python 3.9+. It makes no network requests and sends no data. PDF rendering needs `reportlab` and `pypdf` (`pip install straits-osint-exposure-desk` installs both).
