# Three-part report

Read this before writing `presentation.report` or delivering a completed run. `python3 scripts/pestel.py report TRACE.json --pdf OUT.pdf` renders one PDF with three parts for three audiences. Every figure, table and agent section comes from the validated trace. Without `presentation.report` the renderer drafts all prose from the released records. Author prose replaces those drafts field by field.

## Parts and their rules

**Part I: Executive Summary.** For leaders. One page, set at 11 pt. Keep it to one page by cutting words, never by shrinking type. Sections in order:
- Objective (2–3 sentences)
- Methodology (3–4 sentences)
- Constraints and assumptions (3–5 bullets)
- Results: a bold lead finding, 2–3 supporting findings, then one sentence on the decision the results support

Spell out every term and leave out acronyms. Every number in Part I must also appear in Part II. The renderer fails if Part I runs past one page or contains a number that Part II lacks.

**Part II: Management Report.** Plain language, with no prompts or formulas. Sections:
- II.1 Background and problem (with the user's clarifications)
- II.2 Objective and scope (an in/out table and success criteria)
- II.3 Constraints and assumptions, as a C/A ID table
- II.4 Data
- II.5 Steps S1–S11: what, why and what each produced, plus what did not work. Prompt pack v0.3 adds S8A, the advisory financial analysis by roles 6F1–6F4 and 6F
- II.6 Outputs O1–O14, with the lens-weight, effect, exposure-figure, contributor and direction tables. O8A lists the financial analyst's integrated findings when 6F ran; it is dropped for v0.2 traces and restricted releases
- II.7 Findings
- II.8 Limitations and confidence
- II.9 Recommendations

**Part III: Technical Report.** Sections:
- III.1 Tools and versions, with skill file fingerprints
- III.2 Data and cleaning
- III.3 Procedure by step
- III.4 Prompt log, with role prompt hashes
- III.5 Formulas and a worked example, plus the financial-analyst formula IDs actually used and their sources
- III.6 Simulation
- III.7 Statistics
- III.8 Validation and sensitivity, including how many financial metrics were recomputed from their recorded inputs
- III.9 Full outputs: the clickable workflow contents page, every agent section and the holding-by-holding table
- III.10 Reproducibility limits
- III.11 References, files and the linked evidence register

Step IDs (S), output IDs (O), constraint IDs (C) and assumption IDs (A) are shared across all three parts.

For a reviewer-restricted release (an `Approved headline: `), Part I and II.7 use only the authorized wording and qualifications. The renderer omits the calculator tables, the workflow contents page and the holding table.

## presentation.report

Add an optional object at `presentation.report` in the trace wrapper. Write it after the final 7B release, from the released 7B and Agent 8 records. Introduce no figure, finding or claim the trace does not support. Process facts are the exception: tools, user prompts, delegations, failed paths and files. Text fields take plain text. `[label](https://…)` becomes a link. Unknown fields are rejected.

```json
{
  "title": "GTEK exposure to a Chinese nuclear strike on Taiwan and a five-year loss of Taiwan-made chips",
  "prepared_by": "…", "prepared_for": "…",
  "executive_summary": {"objective": "…", "methodology": "…", "constraints": ["…"],
                        "lead_finding": "…", "supporting_findings": ["…"], "decision": "…"},
  "management": {"background": ["…"], "objective": "…", "in_scope": ["…"], "out_of_scope": ["…"],
                 "success_criteria": "…",
                 "constraints": [{"id": "C1", "item": "…", "reason": "…", "effect": "…"}],
                 "data": ["…"],
                 "steps": [{"id": "S0", "name": "Test the method", "what": "…", "why": "…", "produced": "O1"}],
                 "failed_paths": ["…"], "findings": ["…"], "limitations": ["…"], "confidence": "…",
                 "recommendations": ["…"]},
  "technical": {"model": "…", "independent_review": true,
                "tools": [{"tool": "…", "version": "…", "settings": "…", "steps": "S8"}],
                "data_sources": [{"source": "…", "obtained": "…", "locator": "…", "variables": "…"}],
                "cleaning": ["…"], "procedure": [{"step": "S2", "actions": ["…"]}],
                "prompts": [{"id": "U1", "step": "S1", "model": "…", "prompt": "exact user text", "context": "…",
                             "output": "O1", "notes": "…"}],
                "simulation": "…", "statistics": "…", "validation": ["…"],
                "sensitivity": [{"case": "…", "assumption": "A4", "index": "13.0 to 60.8", "grade": "…", "confirmed": 20}],
                "reproducibility": ["…"], "files": [{"file": "…", "description": "…"}]}
}
```

- `management.constraints` replaces the drafted C/A table. Use it when you can state each item's effect on the results.
- `management.steps` entries with an existing ID (S1–S11) override that step's text. New IDs are added after S11.
- Record the user's requests and clarifications word for word in `technical.prompts`. Record any delegation prompt to a separate reviewer or researcher there too. Without them the prompt log shows only the recorded scenario text and the role prompt hashes.
- Put sensitivity cases in `technical.sensitivity` only after rerunning the calculator or recomputing independently. Otherwise the report lists the router's sensitive assumptions.
- Non-Latin text renders through an embeddable fallback font or ReportLab's built-in Asian fonts. If the renderer reports an uncovered character, add a labelled English translation to the evidence record.
