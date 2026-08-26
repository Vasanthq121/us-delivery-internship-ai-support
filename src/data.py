import json
from datetime import datetime, timedelta, timezone
from pathlib import Path


def load_data(root="data"):
    root = Path(root)

    tickets = json.loads(
        (root / "tickets.json").read_text(
            encoding="utf-8"
        )
    )

    accounts = json.loads(
        (root / "accounts.json").read_text(
            encoding="utf-8"
        )
    )

    return tickets, accounts


def parse_timestamp(value):
    return datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )


def get_reference_date(tickets):
    """
    Use the latest ticket timestamp as the reference date.

    This makes historical synthetic datasets reproducible.
    """
    valid_dates = []

    for ticket in tickets:
        created_at = ticket.get("created_at")

        if not created_at:
            continue

        try:
            valid_dates.append(
                parse_timestamp(created_at)
            )
        except ValueError:
            continue

    if not valid_dates:
        return datetime.now(timezone.utc)

    return max(valid_dates)


def get_account_tickets(
    account_id,
    tickets,
    days=90,
    reference_date=None,
):
    """
    Return tickets for an account within the last `days`
    relative to an explicit reference date.

    If no reference date is supplied, the latest timestamp
    in the supplied dataset is used.
    """

    if reference_date is None:
        reference_date = get_reference_date(tickets)

    cutoff = reference_date - timedelta(days=days)

    account_tickets = []

    for ticket in tickets:
        if ticket.get("account_id") != account_id:
            continue

        created_at = ticket.get("created_at")

        if not created_at:
            continue

        try:
            created = parse_timestamp(created_at)
        except ValueError:
            continue

        if cutoff <= created <= reference_date:
            account_tickets.append(ticket)

    return sorted(
        account_tickets,
        key=lambda ticket: ticket.get(
            "created_at",
            ""
        ),
        reverse=True,
    )