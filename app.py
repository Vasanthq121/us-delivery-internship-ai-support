import streamlit as st
from dotenv import load_dotenv
from src.data import load_data
from src.schemas import TicketInput
from src.triage import triage
from src.account_health import summarize

load_dotenv()
tickets, accounts = load_data()

st.set_page_config(page_title="Support AI", layout="wide")
st.title("Production Support AI Demo")
st.caption("Uses only the supplied synthetic dataset and knowledge base.")

tab1, tab2 = st.tabs(["Ticket Triage", "TAM Account Health"])

with tab1:
    st.subheader("Intelligent Ticket Triage")
    subject = st.text_input("Subject")
    body = st.text_area("Ticket body", height=220)
    if st.button("Triage ticket"):
        result = triage(TicketInput(subject=subject, body=body))
        st.json(result.model_dump())

with tab2:
    st.subheader("TAM Account Health")
    account_ids = [a["account_id"] for a in accounts]
    account_id = st.selectbox("Account", account_ids)
    if st.button("Generate account brief"):
        result = summarize(account_id, tickets, accounts)
        st.json(result.model_dump())
