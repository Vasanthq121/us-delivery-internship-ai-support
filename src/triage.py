import json
import os
import re
from typing import Dict, List
from .retrieval import build_chunks, retrieve
from .schemas import TriageOutput, TicketInput

PRODUCTS = ["DataBridge Pro", "CloudSync", "AnalyticsHub", "SecureVault", "WorkflowEngine"]
CATEGORIES = ["Bug", "Feature Request", "How-To", "Performance", "Billing", "Integration", "Onboarding", "Data Loss"]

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
    "DataBridge Pro": ["Data Ingestion", "Schema Management", "Connectors", "Transformations", "Pipeline Monitoring"],
    "CloudSync": ["File Sync", "Conflict Resolution", "Permissions", "Integrations", "Bandwidth Limits"],
    "AnalyticsHub": ["Dashboard", "Reports", "Data Sources", "Alerts", "Exports"],
    "SecureVault": ["Authentication", "Encryption", "Audit Logs", "Key Management", "SSO"],
    "WorkflowEngine": ["Triggers", "Actions", "Scheduling", "Templates", "Integrations"],
}

def _contains(text, phrases):
    t = text.lower()
    return [p for p in phrases if p.lower() in t]

def infer_product(text):
    hits = _contains(text, PRODUCTS)
    if hits:
        return max(hits, key=lambda p: text.lower().count(p.lower()))
    return "Unknown"

def infer_area(product, text):
    if product in AREA_HINTS:
        hits = _contains(text, AREA_HINTS[product])
        if hits:
            return hits[0]
    # Cross-product KB signals
    for area in ["SSO", "Authentication", "Reports", "Data Sources", "Integrations", "File Sync"]:
        if area.lower() in text.lower():
            return area
    return "Unknown"

def infer_category(text):
    t = text.lower()
    scores = {c: 0 for c in CATEGORIES}
    rules = {
        "Feature Request": ["feature", "request", "would like", "please add", "need the ability", "bulk operations"],
        "Performance": ["slow", "slowness", "performance degradation", "timeout", "timing out", "latency", "seconds to load"],
        "Billing": ["invoice", "billing", "charged", "charge", "seat", "pricing", "payment"],
        "Integration": ["integrat", "third-party", "oauth", "api", "azure ad", "aws s3", "salesforce", "snowflake"],
        "Onboarding": ["onboard", "new user", "new join", "setup", "provision", "getting started"],
        "Data Loss": ["lost", "missing data", "corrupt", "deleted", "disappeared", "inaccessible data"],
        "How-To": ["how do i", "how can i", "documentation", "guide", "steps to", "where can i"],
        "Bug": ["error", "fails", "failure", "broken", "not working", "unexpected", "issue"],
    }
    for cat, phrases in rules.items():
        for p in phrases:
            if p in t:
                scores[cat] += 1
    # Prefer specific semantic categories over generic Bug.
    if scores["Feature Request"] > 0: return "Feature Request"
    if scores["Billing"] > 0 and scores["Integration"] == 0: return "Billing"
    if scores["Onboarding"] > 0: return "Onboarding"
    if scores["Data Loss"] > 0: return "Data Loss"
    if scores["Performance"] > 0: return "Performance"
    if scores["Integration"] > 0: return "Integration"
    if scores["How-To"] > 0 and scores["Bug"] == 0: return "How-To"
    if scores["Bug"] > 0: return "Bug"
    return "How-To"

def infer_urgency(text):
    t = text.lower()
    p1 = ["business stopped", "all users", "entire organisation", "production down", "data loss", "security breach"]
    p2 = ["critical", "blocked", "major impact", "significant impact", "many users", "all user", "production", "urgent", "timing out"]
    p3 = ["moderate", "workaround", "intermittent", "some users"]
    if any(x in t for x in p1): return "P1"
    if any(x in t for x in p2): return "P2"
    if any(x in t for x in p3): return "P3"
    return "P3"

def make_first_response(product, area, category, urgency, kb_docs):
    if urgency in {"P1", "P2"}:
        opener = "Thanks for flagging this. We understand the impact and are treating it as a priority."
    else:
        opener = "Thanks for the detailed report. We can help investigate this."
    if kb_docs:
        doc = kb_docs[0].split("/")[-1]
        return f"{opener} We’ll start by checking the {area} behavior in {product} and the relevant troubleshooting guidance ({doc}). Please keep the affected environment/version and exact error message available so we can reproduce the issue."
    return f"{opener} We’ll review the {area} issue in {product}. Please keep the affected environment/version and exact error message available so we can reproduce the issue."

def heuristic_triage(ticket: TicketInput, kb_root="knowledge-base"):
    text = f"{ticket.subject}\n{ticket.body}".strip()
    product = infer_product(text)
    area = infer_area(product, text)
    category = infer_category(text)
    urgency = infer_urgency(text)
    chunks = build_chunks(kb_root)
    retrieved = retrieve(text, chunks, top_k=3)
    known = len(retrieved) > 0
    docs = [x["path"] for x in retrieved]
    confidence = 0.85 if product != "Unknown" and area != "Unknown" else 0.6
    reasoning = (
        f"Classified from explicit product/module references and issue language. "
        f"Category={category}; urgency={urgency}. "
        f"Retrieved {len(retrieved)} knowledge-base chunks using lexical/error-code matching."
    )
    return TriageOutput(
        product=product,
        product_area=area,
        category=category,
        urgency=urgency,
        reasoning=reasoning,
        known_issue_match=known,
        knowledge_base_docs=docs,
        recommended_responder_team=TEAM_BY_CATEGORY[category],
        first_response=make_first_response(product, area, category, urgency, docs),
        confidence=confidence,
    )

def llm_triage(ticket: TicketInput, kb_root="knowledge-base"):
    from openai import OpenAI
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    chunks = retrieve(f"{ticket.subject}\n{ticket.body}", build_chunks(kb_root), top_k=4)
    context = "\n\n".join(
        f"DOCUMENT: {c['path']}\nHEADING: {c['heading']}\n{c['text'][:5000]}" for c in chunks
    )
    system = """You are a production support triage classifier. Use only the supplied ticket and knowledge-base context.
Return JSON with exactly these keys:
product, product_area, category, urgency, reasoning, known_issue_match, knowledge_base_docs,
recommended_responder_team, first_response, confidence.
category must be one of: Bug, Feature Request, How-To, Performance, Billing, Integration, Onboarding, Data Loss.
urgency must be P1, P2, P3, or P4. Do not invent knowledge-base documents. If uncertain, say so in reasoning."""
    user = f"TICKET:\nSubject: {ticket.subject}\nBody:\n{ticket.body}\n\nKNOWLEDGE BASE:\n{context}"
    kwargs = dict(model=model, temperature=0, messages=[{"role":"system","content":system},{"role":"user","content":user}], response_format={"type":"json_object"})
    try:
        kwargs["seed"] = 7
        response = client.chat.completions.create(**kwargs)
    except TypeError:
        kwargs.pop("seed", None)
        response = client.chat.completions.create(**kwargs)
    return TriageOutput.model_validate(json.loads(response.choices[0].message.content))

def triage(ticket: TicketInput, kb_root="knowledge-base"):
    if os.getenv("LLM_ENABLED", "true").lower() == "true" and os.getenv("OPENAI_API_KEY"):
        try:
            return llm_triage(ticket, kb_root)
        except Exception:
            # Production safety: fall back to deterministic local behavior.
            return heuristic_triage(ticket, kb_root)
    return heuristic_triage(ticket, kb_root)
