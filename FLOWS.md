# Main flows

## Landing opens
- Start: #/
- Expect: straits.ai OSINT Exposure Desk landing; links into the GTEK app and the Treasury desk

## GTEK analyst app
- Start: #/app/chain
- Expect: causal chain view renders; fund switcher offers GTEK and QQQ

## Treasury tabs
- Start: #/treasury/scenario
- Steps: click Scenario, Funds, System, Animate, Tradecraft, FSOC brief
- Expect: each view renders with its heading; no console errors

## Toggle an assessed shock
- Start: Scenario tab
- Steps: click "Taiwan chip cutoff" card
- Expect: card shows Off; fund table points change; click again restores

## Queue a shock for agents
- Start: Scenario tab
- Steps: type a shock, click "Queue for agents"
- Expect: row with "Queued" tag; sidebar shows "1 queued"

## Fund selection and CSV upload
- Start: Funds tab
- Steps: untick XLK; upload a holdings CSV
- Expect: "x of 10 selected" updates; uploaded fund card appears

# Requested change: checks

## Run a typed scenario (new)
- Start: Scenario tab, "Run a new scenario"
- Steps: type "Japan earthquake halts Japanese chip-equipment makers", pick Technological + Economic, pick market Japan, severity High, click "Run scenario"
- Expect: results table for every selected fund with floor-ceiling, % of net assets in hit markets, top holdings hit; labelled "Screened by rule", not agent-assessed; run listed under "Your runs"
- Existing assessed shock cards and queued list unchanged

## Search and add a fund (new)
- Start: Funds tab, "Find a fund in SEC filings"
- Steps: type ARKF, click Search, click Add
- Expect: ARKF card appears with holdings count, report date from Form N-PORT and SEC link; selected count increases; ARKF appears in Scenario table and in new scenario runs
- Selecting beyond 10 is blocked with a message
