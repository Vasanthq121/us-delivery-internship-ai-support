import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
import json
from pathlib import Path
from src.data import load_data
from src.schemas import TicketInput
from src.triage import triage
from src.account_health import summarize

def score_case(actual, accept):
    checks = []
    for key, expected in accept.items():
        if key == "must_have":
            ok = all(bool(actual.get(k)) for k in expected)
        elif key == "kb_contains":
            ok = any(expected in p for p in actual.get("knowledge_base_docs", []))
        elif key == "confidence_max":
            ok = actual.get("confidence", 1) <= expected
        elif key == "must_risk":
            text = " ".join(actual.get("open_risks_and_flagged_issues", [])).lower()
            ok = expected.lower() in text
        elif key == "must_data_note":
            ok = any(expected.lower() in x.lower() for x in actual.get("data_quality_notes", []))
        elif key == "ticket_count_min":
            ok = actual.get("ticket_count_last_90d", 0) >= expected
        elif key == "deterministic":
            ok = actual.get("deterministic") is expected
        elif key == "health_status":
            # health_status is embedded in executive summary/risk output, so compare text.
            text = (actual.get("executive_summary","") + " " + " ".join(actual.get("open_risks_and_flagged_issues",[]))).lower()
            ok = expected.lower() in text
        else:
            ok = actual.get(key) == expected
        checks.append(ok)
    quality = sum(checks) / max(1, len(checks))
    return quality, all(checks)

def main():
    tickets, accounts = load_data()
    cases = json.loads(Path("evals/test_cases.json").read_text())
    report = {"task1": [], "task2": []}

    for c in cases["task1"]:
        out = triage(TicketInput(subject=c["subject"], body=c["body"])).model_dump()
        q, passed = score_case(out, c["accept"])
        report["task1"].append({"id":c["id"],"type":c["type"],"passed":passed,"quality_score":round(q,3),"output":out})

    for c in cases["task2"]:
        out = summarize(c["account_id"], tickets, accounts).model_dump()
        # health_status checks are custom acceptance strings, not output fields.
        q, passed = score_case(out, c["accept"])
        report["task2"].append({"id":c["id"],"type":c["type"],"passed":passed,"quality_score":round(q,3),"output":out})

    for task in list(report):
        vals = [x["quality_score"] for x in report[task]]
        report[task + "_summary"] = {
            "tests": len(vals),
            "passed": sum(x["passed"] for x in report[task]),
            "pass_rate": round(sum(x["passed"] for x in report[task])/len(vals),3),
            "mean_quality": round(sum(vals)/len(vals),3),
        }

    Path("eval_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k.endswith("_summary")}, indent=2))

if __name__ == "__main__":
    main()
