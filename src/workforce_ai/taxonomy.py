"""Reference taxonomy: skills, departments, roles and the tasks inside each role.

Everything here is hand-written, synthetic reference data for a fictional
company ("Example Corp"). Task ratings are the inputs to the transparent
opportunity rubric in :mod:`workforce_ai.opportunity`; they are judgement
calls written down so that anyone can read, challenge and change them.

Rating scale for task factors (1 = low, 5 = high):

* ``repetitive``   - how rule-based and repeatable the task is
* ``digital``      - how far its inputs and outputs are already digital and structured
* ``judgment``     - how much human judgement, empathy or negotiation it needs
* ``error_cost``   - how costly or hard to reverse a mistake is (money, legal, people)
* ``ai_maturity``  - how mature today's AI tools are for this kind of work

Tasks marked ``protected=True`` involve decisions about people's employment
(selection, discipline, pay, termination). They are always classified as
"Human decision (protected)" no matter what their factor ratings say.
"""

from __future__ import annotations

from dataclasses import dataclass, field

PROFICIENCY_LABELS: dict[int, str] = {
    0: "None",
    1: "Awareness",
    2: "Working",
    3: "Proficient",
    4: "Expert",
}


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    category: str


@dataclass(frozen=True)
class Task:
    name: str
    share: float  # share of the role's working time, 0..1
    repetitive: int
    digital: int
    judgment: int
    error_cost: int
    ai_maturity: int
    skills: tuple[str, ...]
    protected: bool = False


@dataclass(frozen=True)
class Role:
    id: str
    name: str
    department: str
    loaded_hourly_cost: float  # synthetic fully loaded cost, USD per hour
    headcount_weight: float  # relative size of the role in the synthetic workforce
    profile: dict[str, int]  # skill id -> required proficiency today
    tasks: tuple[Task, ...] = field(default_factory=tuple)


SKILLS: tuple[Skill, ...] = (
    # AI and data foundations
    Skill("ai_literacy", "AI literacy", "AI & data foundations"),
    Skill("prompt_engineering", "Prompt and context design", "AI & data foundations"),
    Skill("ai_output_review", "Critical review of AI output", "AI & data foundations"),
    Skill("workflow_automation", "Workflow automation design", "AI & data foundations"),
    Skill("data_literacy", "Data literacy", "AI & data foundations"),
    Skill("responsible_ai", "Responsible AI and risk", "AI & data foundations"),
    Skill("data_privacy", "Data privacy and protection", "AI & data foundations"),
    # Technical
    Skill("spreadsheet_modelling", "Spreadsheet modelling", "Technical"),
    Skill("sql", "SQL", "Technical"),
    Skill("python", "Python", "Technical"),
    Skill("data_visualisation", "Data visualisation", "Technical"),
    Skill("software_engineering", "Software engineering", "Technical"),
    Skill("system_design", "System design", "Technical"),
    # Functional
    Skill("financial_reporting", "Financial reporting", "Functional"),
    Skill("financial_analysis", "Financial analysis", "Functional"),
    Skill("procurement", "Procurement", "Functional"),
    Skill("supply_chain", "Supply chain operations", "Functional"),
    Skill("sales_negotiation", "Sales and negotiation", "Functional"),
    Skill("account_management", "Account management", "Functional"),
    Skill("content_writing", "Content writing", "Functional"),
    Skill("campaign_analytics", "Campaign analytics", "Functional"),
    Skill("customer_communication", "Customer communication", "Functional"),
    Skill("case_resolution", "Complex case resolution", "Functional"),
    Skill("employment_law", "Employment law and policy", "Functional"),
    Skill("talent_development", "Talent development", "Functional"),
    Skill("contract_review", "Contract review", "Functional"),
    # Human and change
    Skill("stakeholder_management", "Stakeholder management", "Human & change"),
    Skill("change_management", "Change management", "Human & change"),
    Skill("process_improvement", "Process improvement", "Human & change"),
    Skill("coaching", "Coaching and feedback", "Human & change"),
)

SKILL_INDEX: dict[str, Skill] = {s.id: s for s in SKILLS}

# Skills every role needs once AI tools are part of daily work.
AI_BASELINE_PROFILE: dict[str, int] = {
    "ai_literacy": 2,
    "prompt_engineering": 2,
    "ai_output_review": 2,
    "data_privacy": 2,
    "responsible_ai": 1,
}


def _t(name: str, share: float, rep: int, dig: int, judg: int, err: int, mat: int, *skills: str, protected: bool = False) -> Task:
    return Task(name, share, rep, dig, judg, err, mat, tuple(skills), protected)


ROLES: tuple[Role, ...] = (
    # ---------------------------------------------------------------- Finance
    Role(
        "ap_specialist",
        "Accounts Payable Specialist",
        "Finance",
        32.0,
        6,
        {"financial_reporting": 2, "spreadsheet_modelling": 2, "data_literacy": 1, "process_improvement": 1, "stakeholder_management": 1},
        (
            _t("Invoice data entry and three-way matching", 0.30, 5, 5, 1, 3, 5, "financial_reporting", "spreadsheet_modelling"),
            _t("Answering vendor payment queries", 0.15, 4, 4, 2, 2, 4, "stakeholder_management"),
            _t("Preparing the payment run", 0.15, 4, 5, 2, 4, 3, "financial_reporting"),
            _t("Investigating exceptions and mismatches", 0.20, 2, 4, 4, 3, 3, "financial_reporting", "data_literacy"),
            _t("Month-end accrual support", 0.10, 3, 4, 3, 4, 3, "financial_reporting"),
            _t("Process documentation", 0.10, 3, 4, 2, 1, 4, "process_improvement"),
        ),
    ),
    Role(
        "financial_analyst",
        "Financial Analyst",
        "Finance",
        48.0,
        5,
        {
            "financial_analysis": 3,
            "financial_reporting": 2,
            "spreadsheet_modelling": 3,
            "data_visualisation": 2,
            "sql": 1,
            "stakeholder_management": 2,
            "data_literacy": 2,
        },
        (
            _t("Variance analysis and commentary", 0.25, 3, 5, 3, 3, 4, "financial_analysis", "content_writing"),
            _t("Forecast model maintenance", 0.20, 3, 5, 3, 4, 3, "spreadsheet_modelling", "financial_analysis"),
            _t("Management reporting pack", 0.20, 4, 5, 2, 3, 4, "financial_reporting", "data_visualisation"),
            _t("Business partnering with budget holders", 0.20, 1, 3, 5, 3, 2, "stakeholder_management", "financial_analysis"),
            _t("Data extraction and reconciliation", 0.15, 4, 5, 1, 3, 4, "sql", "data_literacy"),
        ),
    ),
    # ---------------------------------------------------------------- People (HR)
    Role(
        "hrbp",
        "HR Business Partner",
        "People",
        52.0,
        3,
        {"employment_law": 3, "coaching": 3, "stakeholder_management": 3, "change_management": 2, "data_literacy": 1, "data_privacy": 2},
        (
            _t("Employee relations casework", 0.25, 1, 2, 5, 5, 1, "employment_law", "coaching"),
            _t("Answering routine policy questions", 0.15, 4, 4, 2, 3, 4, "employment_law"),
            _t("Workforce planning support", 0.15, 2, 4, 4, 3, 3, "data_literacy", "stakeholder_management"),
            _t("Coaching people managers", 0.20, 1, 1, 5, 3, 1, "coaching"),
            _t("HR reporting and analytics", 0.15, 4, 5, 2, 2, 4, "data_literacy", "data_visualisation"),
            _t("Change programme support", 0.10, 2, 3, 4, 3, 2, "change_management"),
        ),
    ),
    Role(
        "ta_coordinator",
        "Talent Acquisition Coordinator",
        "People",
        30.0,
        3,
        {"stakeholder_management": 2, "customer_communication": 2, "employment_law": 1, "data_privacy": 2, "content_writing": 1},
        (
            _t("Interview scheduling", 0.25, 5, 5, 1, 1, 5, "stakeholder_management"),
            _t("Drafting job descriptions", 0.15, 3, 5, 2, 2, 4, "content_writing", "employment_law"),
            _t("Candidate communications", 0.20, 4, 4, 2, 2, 4, "customer_communication"),
            _t("Interview logistics and feedback collection", 0.15, 4, 4, 2, 3, 3, "stakeholder_management"),
            _t("Candidate selection and shortlisting decisions", 0.15, 2, 4, 5, 5, 3, "employment_law", protected=True),
            _t("Offer administration", 0.10, 3, 5, 2, 4, 3, "employment_law", "data_privacy"),
        ),
    ),
    Role(
        "ld_specialist",
        "Learning and Development Specialist",
        "People",
        40.0,
        2,
        {"talent_development": 3, "content_writing": 2, "coaching": 2, "data_literacy": 1, "stakeholder_management": 2},
        (
            _t("Course content creation", 0.25, 3, 5, 3, 2, 4, "content_writing", "talent_development"),
            _t("Training needs analysis", 0.20, 2, 4, 4, 2, 3, "talent_development", "data_literacy"),
            _t("Facilitating live sessions", 0.25, 1, 1, 5, 2, 1, "coaching"),
            _t("Learning platform admin and reporting", 0.15, 5, 5, 1, 1, 4, "data_literacy"),
            _t("Analysing evaluation surveys", 0.15, 4, 5, 2, 1, 4, "data_literacy"),
        ),
    ),
    # ---------------------------------------------------------------- Customer Support
    Role(
        "support_agent",
        "Customer Support Agent",
        "Customer Support",
        24.0,
        14,
        {"customer_communication": 3, "case_resolution": 2, "data_privacy": 1, "process_improvement": 1},
        (
            _t("Answering routine tickets", 0.35, 5, 5, 2, 2, 5, "customer_communication"),
            _t("Resolving complex cases", 0.20, 2, 4, 4, 3, 3, "case_resolution"),
            _t("De-escalating upset customers", 0.15, 1, 3, 5, 4, 2, "customer_communication", "case_resolution"),
            _t("Ticket tagging and case notes", 0.15, 5, 5, 1, 1, 5, "customer_communication"),
            _t("Knowledge base updates", 0.10, 3, 5, 2, 2, 4, "content_writing", "process_improvement"),
            _t("Peer quality reviews", 0.05, 3, 4, 3, 2, 3, "coaching"),
        ),
    ),
    Role(
        "support_lead",
        "Customer Support Team Lead",
        "Customer Support",
        38.0,
        3,
        {"coaching": 3, "case_resolution": 3, "customer_communication": 3, "data_literacy": 2, "process_improvement": 2, "employment_law": 1},
        (
            _t("Shift scheduling and forecasting", 0.20, 4, 5, 2, 2, 4, "data_literacy"),
            _t("Quality coaching", 0.25, 1, 2, 5, 2, 2, "coaching"),
            _t("Team performance reporting", 0.15, 4, 5, 2, 2, 4, "data_literacy", "data_visualisation"),
            _t("Owning escalations", 0.20, 1, 3, 5, 4, 2, "case_resolution"),
            _t("Performance management and disciplinary decisions", 0.10, 1, 3, 5, 5, 2, "employment_law", "coaching", protected=True),
            _t("Process improvement", 0.10, 2, 4, 4, 2, 3, "process_improvement"),
        ),
    ),
    # ---------------------------------------------------------------- Sales
    Role(
        "account_executive",
        "Account Executive",
        "Sales",
        55.0,
        8,
        {"sales_negotiation": 3, "account_management": 2, "stakeholder_management": 2, "content_writing": 1, "data_literacy": 1},
        (
            _t("Prospect research", 0.15, 4, 5, 2, 1, 5, "account_management", "data_literacy"),
            _t("Drafting outreach emails", 0.15, 4, 5, 2, 2, 5, "content_writing"),
            _t("Discovery calls and negotiation", 0.35, 1, 2, 5, 4, 1, "sales_negotiation", "stakeholder_management"),
            _t("Writing proposals", 0.15, 3, 5, 3, 3, 4, "content_writing", "account_management"),
            _t("CRM updates", 0.10, 5, 5, 1, 1, 5, "account_management"),
            _t("Pipeline forecasting", 0.10, 3, 5, 3, 3, 3, "data_literacy"),
        ),
    ),
    Role(
        "sales_ops_analyst",
        "Sales Operations Analyst",
        "Sales",
        42.0,
        2,
        {"sql": 2, "spreadsheet_modelling": 3, "data_visualisation": 2, "data_literacy": 3, "stakeholder_management": 2, "process_improvement": 2},
        (
            _t("Pipeline reporting", 0.30, 4, 5, 2, 2, 4, "data_visualisation", "sql"),
            _t("Territory and quota modelling", 0.20, 3, 5, 3, 3, 3, "spreadsheet_modelling"),
            _t("CRM data hygiene", 0.25, 5, 5, 1, 2, 5, "data_literacy"),
            _t("Commission calculations", 0.15, 4, 5, 2, 4, 3, "spreadsheet_modelling"),
            _t("Sales enablement for stakeholders", 0.10, 1, 3, 4, 2, 2, "stakeholder_management"),
        ),
    ),
    # ---------------------------------------------------------------- Marketing
    Role(
        "content_marketer",
        "Content Marketer",
        "Marketing",
        40.0,
        4,
        {"content_writing": 3, "campaign_analytics": 1, "stakeholder_management": 2, "data_literacy": 1},
        (
            _t("First-draft content", 0.30, 3, 5, 3, 2, 5, "content_writing"),
            _t("SEO and keyword research", 0.15, 4, 5, 2, 1, 5, "campaign_analytics"),
            _t("Editing and brand review", 0.20, 2, 5, 4, 3, 3, "content_writing"),
            _t("Social scheduling", 0.15, 5, 5, 1, 1, 5, "content_writing"),
            _t("Campaign ideation", 0.20, 1, 4, 5, 2, 3, "content_writing", "stakeholder_management"),
        ),
    ),
    Role(
        "marketing_analyst",
        "Marketing Analyst",
        "Marketing",
        45.0,
        2,
        {"campaign_analytics": 3, "sql": 2, "data_visualisation": 2, "python": 1, "data_literacy": 3, "stakeholder_management": 2},
        (
            _t("Campaign performance reporting", 0.30, 4, 5, 2, 2, 4, "campaign_analytics", "data_visualisation"),
            _t("Attribution analysis", 0.25, 3, 5, 3, 3, 3, "campaign_analytics", "sql"),
            _t("Audience segmentation", 0.20, 3, 5, 3, 3, 4, "python", "data_literacy"),
            _t("Experiment design", 0.15, 2, 4, 4, 3, 3, "data_literacy"),
            _t("Insight presentations", 0.10, 2, 4, 4, 2, 3, "stakeholder_management", "data_visualisation"),
        ),
    ),
    # ---------------------------------------------------------------- Engineering
    Role(
        "software_engineer",
        "Software Engineer",
        "Engineering",
        70.0,
        12,
        {"software_engineering": 3, "system_design": 2, "python": 2, "sql": 2, "ai_literacy": 1, "stakeholder_management": 1},
        (
            _t("Writing new code", 0.30, 3, 5, 3, 3, 4, "software_engineering", "python"),
            _t("Code review", 0.15, 2, 5, 4, 4, 3, "software_engineering"),
            _t("Testing and debugging", 0.20, 3, 5, 3, 3, 4, "software_engineering"),
            _t("Technical documentation", 0.10, 3, 5, 2, 1, 5, "content_writing"),
            _t("System design", 0.15, 1, 4, 5, 4, 2, "system_design"),
            _t("Incident response", 0.10, 2, 4, 4, 5, 2, "system_design", "software_engineering"),
        ),
    ),
    Role(
        "data_analyst",
        "Data Analyst",
        "Engineering",
        50.0,
        4,
        {"sql": 3, "python": 2, "data_visualisation": 3, "data_literacy": 3, "stakeholder_management": 2, "data_privacy": 1},
        (
            _t("Data cleaning and preparation", 0.25, 4, 5, 2, 2, 4, "python", "sql"),
            _t("Writing SQL queries", 0.20, 4, 5, 2, 2, 5, "sql"),
            _t("Dashboard maintenance", 0.20, 4, 5, 2, 2, 4, "data_visualisation"),
            _t("Gathering stakeholder requirements", 0.15, 1, 3, 5, 2, 2, "stakeholder_management"),
            _t("Writing the insight narrative", 0.20, 2, 5, 4, 3, 3, "data_literacy", "content_writing"),
        ),
    ),
    # ---------------------------------------------------------------- Operations
    Role(
        "ops_coordinator",
        "Operations Coordinator",
        "Operations",
        28.0,
        8,
        {"supply_chain": 2, "spreadsheet_modelling": 2, "stakeholder_management": 2, "process_improvement": 1, "data_literacy": 1},
        (
            _t("Order processing", 0.25, 5, 5, 1, 3, 4, "supply_chain"),
            _t("Shipment tracking and customer updates", 0.20, 5, 5, 1, 2, 5, "customer_communication"),
            _t("Vendor coordination", 0.20, 2, 3, 4, 3, 2, "stakeholder_management"),
            _t("Inventory reconciliation", 0.15, 4, 5, 2, 3, 4, "spreadsheet_modelling", "supply_chain"),
            _t("Maintaining standard operating procedures", 0.10, 3, 5, 2, 2, 4, "process_improvement"),
            _t("On-site issue resolution", 0.10, 1, 1, 5, 4, 1, "supply_chain", "stakeholder_management"),
        ),
    ),
    Role(
        "procurement_specialist",
        "Procurement Specialist",
        "Operations",
        44.0,
        3,
        {"procurement": 3, "contract_review": 2, "sales_negotiation": 2, "spreadsheet_modelling": 2, "stakeholder_management": 2},
        (
            _t("Preparing requests for quotation", 0.20, 4, 5, 2, 2, 4, "procurement", "content_writing"),
            _t("Comparing supplier quotes", 0.20, 4, 5, 3, 3, 4, "procurement", "spreadsheet_modelling"),
            _t("Supplier negotiation", 0.25, 1, 2, 5, 4, 1, "sales_negotiation"),
            _t("Contract compliance checks", 0.15, 3, 5, 3, 4, 3, "contract_review"),
            _t("Supplier risk monitoring", 0.20, 3, 4, 3, 4, 3, "procurement", "data_literacy"),
        ),
    ),
    # ---------------------------------------------------------------- Legal
    Role(
        "legal_counsel",
        "Legal Counsel",
        "Legal",
        90.0,
        2,
        {"contract_review": 4, "employment_law": 2, "stakeholder_management": 3, "content_writing": 3, "data_privacy": 3},
        (
            _t("First-pass contract review", 0.25, 3, 5, 4, 5, 3, "contract_review"),
            _t("Legal research", 0.20, 3, 5, 4, 4, 4, "contract_review", "employment_law"),
            _t("Advising the business", 0.30, 1, 3, 5, 5, 1, "stakeholder_management"),
            _t("Template drafting", 0.10, 4, 5, 2, 3, 4, "content_writing", "contract_review"),
            _t("Regulatory horizon scanning", 0.15, 3, 5, 3, 3, 4, "data_privacy"),
        ),
    ),
)

ROLE_INDEX: dict[str, Role] = {r.id: r for r in ROLES}
DEPARTMENTS: tuple[str, ...] = tuple(dict.fromkeys(r.department for r in ROLES))


def validate_taxonomy() -> list[str]:
    """Return a list of problems with the reference taxonomy (empty when valid)."""
    problems: list[str] = []
    for role in ROLES:
        total = sum(t.share for t in role.tasks)
        if abs(total - 1.0) > 1e-6:
            problems.append(f"{role.id}: task shares sum to {total:.2f}, expected 1.00")
        for skill_id, level in role.profile.items():
            if skill_id not in SKILL_INDEX:
                problems.append(f"{role.id}: unknown skill {skill_id!r} in profile")
            if not 0 <= level <= 4:
                problems.append(f"{role.id}: level {level} for {skill_id} is outside 0..4")
        for task in role.tasks:
            for value in (task.repetitive, task.digital, task.judgment, task.error_cost, task.ai_maturity):
                if not 1 <= value <= 5:
                    problems.append(f"{role.id}/{task.name}: factor {value} outside 1..5")
            for skill_id in task.skills:
                if skill_id not in SKILL_INDEX:
                    problems.append(f"{role.id}/{task.name}: unknown skill {skill_id!r}")
    return problems
