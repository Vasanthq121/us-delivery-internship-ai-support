import re
from .data import get_account_tickets
from .schemas import AccountBrief, RiskFlag

RISK_PATTERNS = [
    ("churn_risk", ["considering competing vendor", "switching", "cancel", "cancellation", "leave", "renewal concern"]),
    ("escalation", ["critical", "urgent", "escalat", "frustrat", "blocked", "unacceptable", "significant performance degradation"]),
    ("negative_sentiment", ["frustrat", "unacceptable", "disappointed", "poor experience", "not happy"]),
]

def direct_quote(body, phrase):
    idx = body.lower().find(phrase.lower())
    if idx < 0:
        return body.strip()[:220]
    start = max(0, idx - 80)
    end = min(len(body), idx + len(phrase) + 100)
    return body[start:end].strip().replace("\n", " ")

def find_ticket_flags(tickets):
    flags = []
    for t in tickets:
        body = f"{t.get('subject','')}\n{t.get('body','')}"
        low = body.lower()
        for risk_type, patterns in RISK_PATTERNS:
            match = next((p for p in patterns if p in low), None)
            if match:
                flags.append(RiskFlag(
                    ticket_id=t.get("ticket_id"),
                    risk_type=risk_type,
                    reason=f"Ticket contains an {risk_type.replace('_',' ')} signal.",
                    quote=direct_quote(body, match),
                ))
                break
    return flags

def summarize(account_id, tickets, accounts, days=90):
    account = next((a for a in accounts if a.get("account_id") == account_id), None)
    recent = get_account_tickets(account_id, tickets, days=days)

    if account is None:
        return AccountBrief(
            account_id=account_id,
            company="Unknown",
            executive_summary=(
                "No matching account summary was found. Ticket history is available for this account ID, "
                "so the account record should be reconciled before a QBR."
            ),
            open_risks_and_flagged_issues=[
                f"Account master-data gap: no accounts.json record for {account_id}.",
                f"{len(recent)} ticket(s) were found in the last {days} days."
            ],
            recommended_talking_points=[
                "Confirm the account mapping and ownership.",
                "Review the recent ticket history once account metadata is restored."
            ],
            ticket_risk_flags=find_ticket_flags(recent),
            ticket_count_last_90d=len(recent),
            data_quality_notes=["Missing account summary record."],
        )

    flags = find_ticket_flags(recent)
    risks = []
    notes = []

    if account.get("health_status") in {"At Risk", "Churning"}:
        risks.append(f"Account health is {account['health_status']}.")
    if account.get("usage_trend") in {"Declining", "Inactive"}:
        risks.append(f"Usage trend is {account['usage_trend']}.")
    if account.get("p1_tickets_last_30d", 0) > 0:
        risks.append(f"{account['p1_tickets_last_30d']} P1 ticket(s) in the last 30 days.")
    if account.get("open_tickets", 0) > 0:
        risks.append(f"{account['open_tickets']} open ticket(s) are recorded on the account.")
    if account.get("nps_score") is not None and account["nps_score"] <= 5:
        risks.append(f"NPS is {account['nps_score']}/10, indicating a low customer score.")
    for note in account.get("escalation_notes", []):
        risks.append(f"Account escalation note: {note}")

    for f in flags:
        risks.append(f"Ticket {f.ticket_id}: {f.reason} Quote: “{f.quote}”")

    active = account.get("seats_active", 0)
    licensed = account.get("seats_licensed", 0)
    utilization = (active / licensed * 100) if licensed else None

    summary_parts = [
        f"{account['company']} is a {account.get('plan_tier','unknown')} account with {account.get('health_status','unknown')} health and {account.get('usage_trend','unknown').lower()} usage.",
        f"It has {account.get('open_tickets',0)} open ticket(s), with {account.get('p1_tickets_last_30d',0)} P1 ticket(s) in the last 30 days.",
    ]
    if utilization is not None:
        summary_parts.append(f"Seat utilization is {utilization:.0f}% ({active}/{licensed}).")
    if account.get("arr_usd") is not None:
        summary_parts.append(f"ARR is ${account['arr_usd']:,.0f}.")
    if recent:
        summary_parts.append(f"{len(recent)} ticket(s) were created in the last {days} days.")

    talking = [
        f"Review the {account.get('health_status','unknown').lower()} health/usage trend and agree on a recovery plan.",
        "Walk through the highest-impact support and escalation signals.",
    ]
    if account.get("renewal_date"):
        talking.append(f"Confirm renewal plan and next milestones around {account['renewal_date']}.")
    if account.get("escalation_notes"):
        talking.append("Address the account's recorded escalation concerns directly with the customer.")
    if utilization is not None and utilization < 70:
        talking.append("Discuss adoption blockers because active-seat utilization is below 70%.")

    return AccountBrief(
        account_id=account_id,
        company=account["company"],
        executive_summary=" ".join(summary_parts[:5]),
        open_risks_and_flagged_issues=risks or ["No material risk signals found in the supplied account and recent ticket data."],
        recommended_talking_points=talking[:5],
        ticket_risk_flags=flags,
        ticket_count_last_90d=len(recent),
        data_quality_notes=notes,
    )
