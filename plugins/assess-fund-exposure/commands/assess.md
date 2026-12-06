---
description: Assess a fund's exposure to a scenario and deliver the three-part PDF report
argument-hint: <fund> <scenario>
---

Use the assess-fund-exposure skill to assess this fund and scenario: $ARGUMENTS

Call the exposure-desk MCP tool start_assessment first. Run every role with its approved prompt (get_role_prompt) and dated sources, check each response, calculate the metrics, have Agent 8 challenge the draft, validate the final trace and render the three-part PDF with render_report. Use verifiable citations and no invented data. Lead the reply with a BLUF.
