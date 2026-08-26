import argparse, json, os
from dotenv import load_dotenv
from src.data import load_data
from src.schemas import TicketInput
from src.triage import triage
from src.account_health import summarize

load_dotenv()

def main():
    parser = argparse.ArgumentParser(description="US Delivery Internship AI support tools")
    sub = parser.add_subparsers(dest="command", required=True)

    p1 = sub.add_parser("triage")
    p1.add_argument("--subject", required=True)
    p1.add_argument("--body", required=True)
    p1.add_argument("--kb-root", default="knowledge-base")

    p2 = sub.add_parser("account")
    p2.add_argument("--account-id", required=True)
    p2.add_argument("--days", type=int, default=90)

    args = parser.parse_args()
    tickets, accounts = load_data()

    if args.command == "triage":
        result = triage(TicketInput(subject=args.subject, body=args.body), args.kb_root)
    else:
        result = summarize(args.account_id, tickets, accounts, args.days)
    print(json.dumps(result.model_dump(), indent=2))

if __name__ == "__main__":
    main()
