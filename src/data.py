import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

def load_data(root="data"):
    root = Path(root)
    tickets = json.loads((root / "tickets.json").read_text(encoding="utf-8"))
    accounts = json.loads((root / "accounts.json").read_text(encoding="utf-8"))
    return tickets, accounts

def get_account_tickets(account_id, tickets, days=90, now=None):
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)
    out = []
    for t in tickets:
        if t.get("account_id") != account_id:
            continue
        try:
            created = datetime.fromisoformat(t["created_at"].replace("Z", "+00:00"))
        except Exception:
            continue
        if created > cutoff:
            out.append(t)
    return sorted(out, key=lambda x: x.get("created_at", ""), reverse=True)
