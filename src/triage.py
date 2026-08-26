import json
import os
from .retrieval import build_chunks, retrieve
from .schemas import TriageOutput, TicketInput

PRODUCTS = [
    "DataBridge Pro",
    "CloudSync",
    "AnalyticsHub",
    "SecureVault",
    "WorkflowEngine",
]

CATEGORIES = [
    "Bug",
    "Feature Request",
    "How-To",
    "Performance",
    "Billing",
    "Integration",
    "Onboarding",
    "Data Loss",
]

TEAM_BY_CATEGORY = {
    "Bug": "Technical Support — Product Engineering",
    "Feature Request": "Technical Support — Product/Product Management",
    "How-To": "Technical Support — Tier 1",
    "Performance": "Technical Support — Tier 2 / Reliability",
    "Billing": "Technical Support — Billing Operations",
    "Integration": "Technical Support — Integrations",
    "Onboarding": "Technical Support — Onboarding",
    "Data Loss": "Technical Support — Data Reliability",
}

AREA_HINTS = {
    "DataBridge Pro": [
        "Data Ingestion",
        "Schema Management",
        "Connectors",
        "Transformations",
        "Pipeline Monitoring",
    ],
    "CloudSync": [
        "File Sync",
        "Conflict Resolution",
        "Permissions",
        "Integrations",
        "Bandwidth Limits",
    ],
    "AnalyticsHub": [
        "Dashboard",
        "Reports",
        "Data Sources",
        "Alerts",
        "Exports",
    ],
    "SecureVault": [
        "Authentication",
        "Encryption",
        "Audit Logs",
        "Key Management",
        "SSO",
    ],
    "WorkflowEngine": [
        "Triggers",
        "Actions",
        "Scheduling",
        "Templates",
        "Integrations",
    ],
}


def find_phrases(text, phrases):
    text = text.lower()
    return [phrase for phrase in phrases if phrase.lower() in text]


def infer_product(text):
    matches = find_phrases(text, PRODUCTS)

    if not matches:
        return "Unknown"

    return max(
        matches,
        key=lambda product: text.lower().count(product.lower())
    )


def infer_area(product, text):
    if product in AREA_HINTS:
        matches = find_phrases(text, AREA_HINTS[product])

        if matches:
            return matches[0]

    # Cross-product authentication/integration signals.
    authentication_terms = [
        "authentication",
        "sso",
        "oauth",
        "token",
        "auth_token",
    ]

    if any(term in text.lower() for term in authentication_terms):
        return "Authentication"

    integration_terms = [
        "integration",
        "third-party",
        "salesforce",
        "snowflake",
        "azure ad",
        "aws s3",
        "api",
    ]

    if any(term in text.lower() for term in integration_terms):
        return "Integrations"

    return "Unknown"


def infer_category(text):
    text = text.lower()

    # Check specific categories before generic Bug/How-To.
    if any(
        phrase in text
        for phrase in [
            "feature request",
            "would like",
            "please add",
            "need the ability",
            "bulk operations",
            "new functionality",
        ]
    ):
        return "Feature Request"

    if any(
        phrase in text
        for phrase in [
            "invoice",
            "billing",
            "charged",
            "charge",
            "pricing",
            "payment",
        ]
    ):
        return "Billing"

    if any(
        phrase in text
        for phrase in [
            "onboard",
            "onboarding",
            "new user",
            "new organisation",
            "new organization",
            "getting started",
            "provision",
        ]
    ):
        return "Onboarding"

    if any(
        phrase in text
        for phrase in [
            "missing data",
            "data loss",
            "data lost",
            "corrupt",
            "deleted",
            "disappeared",
            "inaccessible data",
        ]
    ):
        return "Data Loss"

    # Authentication/API/token failures are integration problems.
    if any(
        phrase in text
        for phrase in [
            "auth_token",
            "auth-token",
            "token expired",
            "token_expired",
            "authentication failed",
            "authentication error",
            "oauth",
            "sso",
            "third-party integration",
            "integration failed",
            "api authentication",
        ]
    ):
        return "Integration"

    if any(
        phrase in text
        for phrase in [
            "slow",
            "slowness",
            "performance degradation",
            "timeout",
            "timing out",
            "latency",
            "throughput",
            "seconds to load",
        ]
    ):
        return "Performance"

    if any(
        phrase in text
        for phrase in [
            "integration",
            "third-party",
            "salesforce",
            "snowflake",
            "azure ad",
            "aws s3",
            "api",
        ]
    ):
        return "Integration"

    if any(
        phrase in text
        for phrase in [
            "how do i",
            "how can i",
            "documentation",
            "guide",
            "steps to",
            "where can i",
        ]
    ):
        return "How-To"

    if any(
        phrase in text
        for phrase in [
            "error",
            "fails",
            "failure",
            "broken",
            "not working",
            "unexpected",
            "issue",
        ]
    ):
        return "Bug"

    return "How-To"


def infer_urgency(text):
    text = text.lower()

    if any(
        phrase in text
        for phrase in [
            "business stopped",
            "all users",
            "entire organisation",
            "entire organization",
            "production down",
            "security breach",
            "complete outage",
        ]
    ):
        return "P1"

    if any(
        phrase in text
        for phrase in [
            "critical",
            "blocked",
            "major impact",
            "significant impact",
            "many users",
            "production",
            "urgent",
            "timing out",
        ]
    ):
        return "P2"

    if any(
        phrase in text
        for phrase in [
            "moderate",
            "workaround",
            "intermittent",
            "some users",
        ]
    ):
        return "P3"

    return "P3"


def make_first_response(
    product,
    area,
    category,
    urgency,
    kb_docs,
):
    if urgency in {"P1", "P2"}:
        opener = (
            "Thanks for flagging this. We understand the impact "
            "and are treating it as a priority."
        )
    else:
        opener = (
            "Thanks for the detailed report. "
            "We can help investigate this."
        )

    if kb_docs:
        document = kb_docs[0].split("/")[-1]

        return (
            f"{opener} We'll start by checking the {area} behavior "
            f"in {product} and the relevant troubleshooting guidance "
            f"({document}). Please keep the affected environment, "
            "version, and exact error message available so we can "
            "reproduce the issue."
        )

    return (
        f"{opener} We'll review the {area} issue in {product}. "
        "Please keep the affected environment, version, and exact "
        "error message available so we can reproduce the issue."
    )


def heuristic_triage(ticket: TicketInput, kb_root="knowledge-base"):
    text = f"{ticket.subject}\n{ticket.body}".strip()

    product = infer_product(text)
    area = infer_area(product, text)
    category = infer_category(text)
    urgency = infer_urgency(text)

    chunks = build_chunks(kb_root)
    retrieved = retrieve(text, chunks, top_k=3)

    documents = [chunk["path"] for chunk in retrieved]

    confidence = 0.85

    if product == "Unknown":
        confidence -= 0.15

    if area == "Unknown":
        confidence -= 0.10

    reasoning = (
        "Classification is based on explicit product, module, "
        "category, authentication/integration, and urgency signals "
        "in the ticket. Knowledge-base retrieval was performed "
        "using lexical/error-code matching."
    )

    return TriageOutput(
        product=product,
        product_area=area,
        category=category,
        urgency=urgency,
        reasoning=reasoning,
        known_issue_match=bool(retrieved),
        knowledge_base_docs=documents,
        recommended_responder_team=TEAM_BY_CATEGORY[category],
        first_response=make_first_response(
            product,
            area,
            category,
            urgency,
            documents,
        ),
        confidence=max(0.0, min(1.0, confidence)),
    )


def llm_triage(ticket: TicketInput, kb_root="knowledge-base"):
    from openai import OpenAI

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    chunks = retrieve(
        f"{ticket.subject}\n{ticket.body}",
        build_chunks(kb_root),
        top_k=4,
    )

    context = "\n\n".join(
        f"DOCUMENT: {chunk['path']}\n"
        f"HEADING: {chunk['heading']}\n"
        f"{chunk['text'][:5000]}"
        for chunk in chunks
    )

    system = """
You are a production support triage classifier.

Use ONLY the supplied ticket and knowledge-base context.

Return JSON with exactly these keys:

product
product_area
category
urgency
reasoning
known_issue_match
knowledge_base_docs
recommended_responder_team
first_response
confidence

Allowed categories:
Bug, Feature Request, How-To, Performance, Billing,
Integration, Onboarding, Data Loss.

Allowed urgency:
P1, P2, P3, P4.

Do not invent knowledge-base documents.
If uncertain, explicitly explain the uncertainty.
"""

    user = f"""
TICKET

Subject:
{ticket.subject}

Body:
{ticket.body}

KNOWLEDGE BASE

{context}
"""

    response = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
    )

    return TriageOutput.model_validate(
        json.loads(response.choices[0].message.content)
    )


def triage(ticket: TicketInput, kb_root="knowledge-base"):
    if (
        os.getenv("LLM_ENABLED", "true").lower() == "true"
        and os.getenv("OPENAI_API_KEY")
    ):
        try:
            return llm_triage(ticket, kb_root)
        except Exception:
            # Safe deterministic fallback.
            return heuristic_triage(ticket, kb_root)

    return heuristic_triage(ticket, kb_root)