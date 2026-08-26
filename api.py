from fastapi import FastAPI
from src.data import load_data
from src.schemas import TicketInput
from src.triage import triage
from src.account_health import summarize

app = FastAPI(title="Support AI Task Round", version="1.0.0")
tickets, accounts = load_data()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/triage")
def triage_ticket(ticket: TicketInput):
    return triage(ticket).model_dump()

@app.get("/account/{account_id}")
def account_health(account_id: str):
    return summarize(account_id, tickets, accounts).model_dump()
