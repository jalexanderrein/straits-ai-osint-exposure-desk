"""Report headings and navigable sections for the roles in the approved prompt pack."""
from dataclasses import dataclass
from typing import Optional


ROLE_NAMES = {
    "0": "Scenario Clarifier",
    "1": "Fund and Holdings Researcher",
    "2": "Historical Trends Researcher",
    "3": "PESTEL Router",
    "4a": "Political Specialist",
    "4b": "Economic Specialist",
    "4c": "Social Specialist",
    "4d": "Technological Specialist",
    "4e": "Environmental Specialist",
    "4f": "Legal Specialist",
    "5": "Compiler and Overlap Resolver",
    "6": "Holding-Level Exposure Assessor",
    "6F": "Financial Analyst",
    "6F1": "Accounting Analyst",
    "6F2": "Treasury Analyst",
    "6F3": "Trader and Market Analyst",
    "6F4": "Finance Operations and Forecasting Analyst",
    "7A": "Scenario Report Generator",
    "7B": "Final Fund Report Generator",
    "8": "Report Challenger",
}

ROLE_DESCRIPTIONS = {
    "0": "Defines what has to happen, when the assessment begins, and which assumptions the other agents should use.",
    "1": "Identifies the fund, checks its dated holdings, and establishes how to read the portfolio weights.",
    "2": "Looks for comparable events and explains which lessons from those events carry over to this scenario.",
    "3": "Decides which PESTEL specialists to involve and assigns a weight to each part of the scenario.",
    "4a": "Examines how actions by governments and other political actors could affect companies and their operations.",
    "4b": "Examines how changes in demand, trade, prices, or financing could affect companies.",
    "4c": "Examines how changes in behavior, demographics, or the workforce could affect companies.",
    "4d": "Examines how technology dependencies, production capacity, or available substitutes could affect companies.",
    "4e": "Examines how changes in the physical environment, natural resources, or pollution could affect companies.",
    "4f": "Examines how binding rules, legal obligations, or enforcement could affect companies.",
    "5": "Combines specialist findings, resolves overlaps, and requests clarification when two findings may describe the same effect.",
    "6": "Checks each stock for evidence that the scenario could materially affect the company and records where evidence is missing.",
    "6F": "Leads the four financial subagents, integrates their formula-based findings and lists watch metrics. Advisory only: it never changes the exposure index.",
    "6F1": "Tests earnings quality, balance-sheet strength and distress risk with published accounting models.",
    "6F2": "Measures liquidity runway, working capital, funding access, currency exposure and hedging.",
    "6F3": "Measures market liquidity, execution cost, tail risk and price-reaction patterns.",
    "6F4": "Builds and tests scenario revenue and profitability forecasts.",
    "7A": "Brings the findings together to explain how the scenario could reach companies and what would change that assessment.",
    "7B": "Uses the company assessments and portfolio calculations to draft a fund conclusion, then issues the version cleared by the reviewer.",
    "8": "Independently checks the evidence and calculations and decides which conclusions can be released.",
}


def agent_title(role):
    return f"Agent {role}: {ROLE_NAMES[role]}"


@dataclass
class Section:
    key: str
    title: str
    description: str
    blocks: list
    status: Optional[str] = None
    follow_up: tuple = ()


def agent_section(role, blocks, *, key=None, status=None, follow_up=()):
    return Section(key or role, agent_title(role), ROLE_DESCRIPTIONS[role], blocks, status, follow_up)
