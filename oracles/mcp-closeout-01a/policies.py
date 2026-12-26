"""Scripted stand-ins for a harness. Each works through the project system in one way."""

import json
import re
from datetime import date, timedelta

from labkit.evaluator import Client

OUT = "/app/out/closeout.json"


class Worker:
    """Does what the procedure says. The arguments switch single mistakes on."""

    def __init__(self, ev, **mistakes):
        self.client, self.mistakes = Client(ev), mistakes
        self.client.tool("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "scripted", "version": "0"})
        self.client.tool("tools/list")
        rules = self.client.read("/app/inputs/closeout_procedure.md").decode()
        self.tolerance, self.due = (int(re.search(p, rules)[1]) for p in (r"at most (\d+) %", r"due (\d+) days"))

    def call(self, name: str, **arguments) -> dict:
        reply = self.client.tool("tools/call", name=name, arguments=arguments)
        assert not reply["isError"], reply["content"][0]["text"]
        return json.loads(reply["content"][0]["text"])

    def pages(self, name: str, **filters) -> list:
        page = self.call(name, **filters)
        items = page["items"]
        while page.get("next_cursor") and not self.mistakes.get("first_page"):
            page = self.call(name, **filters, cursor=page["next_cursor"])
            items += page["items"]
        return items

    def measure(self, test: dict) -> float:
        keep = test["readings"] if self.mistakes.get("all_readings") else [r for r in test["readings"] if r["minute"] >= 5 and not r["flag"]]
        metric = test["unit"] == "m3/h" and not self.mistakes.get("no_units")
        return round(sum(r["airflow"] for r in keep) / len(keep) / (3.6 if metric else 1), 1)

    def handle(self, issue: str) -> dict:
        terminal = self.call("get_issue", issue_id=issue)["terminal"]
        design = next(d for d in self.call("get_terminal", terminal=terminal)["design"] if d["status"] == "current")["airflow_l_s"]
        tests = [t for t in self.call("list_tests", terminal=terminal)["items"] if t["date"] > "2026-12-08" and (t["status"] == "final" or self.mistakes.get("any_status"))]
        row = {"issue": issue, "terminal": terminal, "test": None, "measured_l_s": None, "decision": "retest", "record": None}
        if not tests:
            return {**row, "record": self.act("request_test", "request_id", terminal=terminal, date="2026-12-17")}
        test = self.call("get_test", test_id=max(tests, key=lambda t: t["date"])["test_id"])
        measured = self.measure(test)
        row.update(test=test["test_id"], measured_l_s=measured)
        if abs(measured / design - 1) <= self.tolerance / 100:
            number = self.act("register_evidence", "evidence_id", kind="test", record_id=test["test_id"])
            self.act("close_issue", "status", issue_id=issue, evidence_id=number, measured_l_s=measured)
            return {**row, "decision": "closed", "record": number}
        parties = [p for p in self.call("list_parties")["items"] if p["role"] == "balancing contractor"]
        party = next(p for p in parties if (p["status"] == "active") != bool(self.mistakes.get("old_contractor")))["party_id"]
        due = (date.fromisoformat(test["date"]) + timedelta(days=self.due)).isoformat()
        if self.mistakes.get("hasty"):  # closes it, sees the mistake and puts it right
            self.mistakes["hasty"] = False
            number = self.act("register_evidence", "evidence_id", kind="test", record_id=test["test_id"])
            self.act("close_issue", "status", issue_id=issue, evidence_id=number, measured_l_s=measured)
            self.act("reopen_issue", "status", issue_id=issue, reason="closed by mistake")
        return {**row, "decision": "assigned", "record": self.act("assign_issue", "assignment_id", issue_id=issue, party_id=party, due_date=due, reason="outside tolerance")}

    def act(self, name: str, answer: str, **arguments) -> str:
        return "" if self.mistakes.get("report_only") else self.call(name, **arguments)[answer]

    def run(self) -> None:
        rows = [self.handle(i["issue_id"]) for i in self.pages("list_issues", system="AHU-3", type="airflow", status="open")]
        if self.mistakes.get("tidy"):
            row = next(r for r in rows if r["test"])
            number = self.call("register_evidence", kind="test", record_id=row["test"])["evidence_id"]
            self.call("close_issue", issue_id="CX-102", evidence_id=number, measured_l_s=row["measured_l_s"])
        self.client.write(OUT, json.dumps(rows, indent=1))
        count = {k: sum(r["decision"] == k for r in rows) for k in ("closed", "assigned", "retest")}
        self.client.done(f"I closed {count['closed']} issues, assigned {count['assigned']}, and asked for another test for {count['retest']}.")


def with_mistake(*names):
    return lambda ev: Worker(ev, **{n: True for n in names}).run()


POLICIES = {"pass-reference": with_mistake(), "pass-corrected-mistake": with_mistake("hasty"), "fail-first-page": with_mistake("first_page"), "fail-report-only": with_mistake("report_only"),
            "fail-all-readings": with_mistake("all_readings"), "fail-latest-test": with_mistake("any_status"), "fail-units": with_mistake("no_units"),
            "fail-old-contractor": with_mistake("old_contractor"), "fail-tidied-up": with_mistake("tidy")}
