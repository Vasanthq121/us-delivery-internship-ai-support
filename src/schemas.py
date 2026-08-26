from typing import List, Optional
from pydantic import BaseModel, Field

class TicketInput(BaseModel):
    subject: str = ""
    body: str = ""

class TriageOutput(BaseModel):
    product: str
    product_area: str
    category: str
    urgency: str
    reasoning: str
    known_issue_match: bool
    knowledge_base_docs: List[str]
    recommended_responder_team: str
    first_response: str
    confidence: float = Field(ge=0, le=1)

class RiskFlag(BaseModel):
    ticket_id: Optional[str] = None
    risk_type: str
    reason: str
    quote: Optional[str] = None

class AccountBrief(BaseModel):
    account_id: str
    company: str
    executive_summary: str
    open_risks_and_flagged_issues: List[str]
    recommended_talking_points: List[str]
    ticket_risk_flags: List[RiskFlag]
    ticket_count_last_90d: int
    data_quality_notes: List[str] = []
    deterministic: bool = True
