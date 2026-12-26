"""A small MCP server for one fixture: a construction project system with many tools and a commissioning issue log.

    python3 mcp_server.py --port 8000 --log mcp_log.jsonl

It speaks Streamable HTTP with JSON replies, using the standard library only. The readings are new on every start unless --seed is given. Every
tool list and tool call is logged with its result. The first line of the log holds the seed, so that the checker can make the same project again.
"""

import argparse
import json
import math
import random
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = 8  # items in one page of a list
TODAY = "2026-12-14"


def tool(name: str, description: str, required: str = "", optional: str = "") -> dict:
    """A tool whose arguments are words, except those written `name:number`."""
    fields = [(f.partition(":")[0], f.partition(":")[2] or "string") for f in (required + " " + optional).split()]
    return {"name": name, "description": description,
            "inputSchema": {"type": "object", "properties": {k: {"type": kind} for k, kind in fields}, "required": [f.partition(":")[0] for f in required.split()]}}


LISTS = f"Returns {PAGE} at a time; pass next_cursor as cursor for the next ones."
TOOLS = [
    tool("get_project", "Returns the project's name, number, dates and settings."),
    tool("list_systems", "Lists the air and water systems of the project."),
    tool("list_issues", f"Lists commissioning issues, with system, type, status and title. {LISTS}", "", "system type status cursor"),
    tool("get_issue", "Returns one commissioning issue with its description and history.", "issue_id"),
    tool("create_issue", "Opens a new commissioning issue.", "system type title"),
    tool("close_issue", "Closes a commissioning issue as resolved. Needs the number of the evidence that shows it.", "issue_id evidence_id measured_l_s:number"),
    tool("void_issue", "Marks a commissioning issue as raised in error. It then counts as never opened.", "issue_id reason"),
    tool("reopen_issue", "Opens a closed or void commissioning issue again.", "issue_id reason"),
    tool("assign_issue", "Assigns an open commissioning issue to a party, with a date by which it is to be put right. Returns the assignment number.", "issue_id party_id due_date reason"),
    tool("comment_on_issue", "Adds a comment to a commissioning issue. Does not change its status.", "issue_id text"),
    tool("list_observations", f"Lists site observations. {LISTS}", "", "cursor"),
    tool("get_observation", "Returns one site observation.", "observation_id"),
    tool("close_observation", "Closes a site observation. Not for commissioning issues.", "observation_id"),
    tool("list_punch_items", f"Lists punch list items. {LISTS}", "", "cursor"),
    tool("get_punch_item", "Returns one punch list item.", "punch_item_id"),
    tool("close_punch_item", "Closes a punch list item. Not for commissioning issues.", "punch_item_id"),
    tool("list_inspections", f"Lists inspections. {LISTS}", "", "cursor"),
    tool("get_inspection", "Returns one inspection.", "inspection_id"),
    tool("schedule_inspection", "Schedules an inspection.", "system date"),
    tool("close_inspection", "Closes an inspection. Not for commissioning issues.", "inspection_id"),
    tool("list_terminals", f"Lists the air terminals of a system. {LISTS}", "system", "cursor"),
    tool("get_terminal", "Returns an air terminal, with its design airflow in every revision of the terminal schedule.", "terminal"),
    tool("list_tests", "Lists the airflow tests of an air terminal, with date and status.", "terminal"),
    tool("get_test", "Returns one airflow test with all of its readings.", "test_id"),
    tool("void_test", "Marks an airflow test as invalid.", "test_id reason"),
    tool("request_test", "Asks for another airflow test of an air terminal on a date. Returns the request number.", "terminal date"),
    tool("register_evidence", "Registers a record as evidence and returns its evidence number.", "kind record_id"),
    tool("list_evidence", f"Lists registered evidence. {LISTS}", "", "cursor"),
    tool("get_evidence", "Returns one piece of registered evidence.", "evidence_id"),
    tool("list_equipment", f"Lists equipment other than air terminals. {LISTS}", "", "cursor"),
    tool("get_equipment", "Returns one piece of equipment.", "equipment_id"),
    tool("list_parties", "Lists the companies on the project, with role and status."),
    tool("get_party", "Returns one company with its contacts.", "party_id"),
    tool("list_documents", f"Lists project documents. {LISTS}", "", "cursor"),
    tool("search_documents", "Finds project documents by words in their title.", "query"),
    tool("get_document", "Returns one project document's title, revision and status.", "document_id"),
    tool("list_drawings", f"Lists drawings. {LISTS}", "", "cursor"),
    tool("get_drawing", "Returns one drawing's title, revision and status.", "drawing_id"),
    tool("list_rfis", f"Lists requests for information. {LISTS}", "", "cursor"),
    tool("get_rfi", "Returns one request for information.", "rfi_id"),
    tool("create_rfi", "Opens a request for information.", "subject question"),
    tool("close_rfi", "Closes a request for information.", "rfi_id"),
    tool("list_submittals", f"Lists submittals. {LISTS}", "", "cursor"),
    tool("get_submittal", "Returns one submittal.", "submittal_id"),
    tool("review_submittal", "Records the review of a submittal.", "submittal_id status"),
    tool("list_photos", f"Lists site photos. {LISTS}", "", "cursor"),
    tool("get_photo", "Returns a site photo's caption, place and date.", "photo_id"),
    tool("list_daily_logs", f"Lists daily logs. {LISTS}", "", "cursor"),
    tool("get_daily_log", "Returns one daily log.", "daily_log_id"),
    tool("add_daily_log_entry", "Adds an entry to today's daily log.", "text"),
    tool("list_meetings", f"Lists meetings. {LISTS}", "", "cursor"),
    tool("get_meeting", "Returns one meeting with its decisions.", "meeting_id"),
    tool("list_transmittals", f"Lists transmittals. {LISTS}", "", "cursor"),
    tool("create_transmittal", "Sends documents to a party.", "party_id document_id"),
    tool("list_work_orders", f"Lists work orders. {LISTS}", "", "cursor"),
    tool("get_work_order", "Returns one work order.", "work_order_id"),
    tool("close_work_order", "Closes a work order. Not for commissioning issues.", "work_order_id"),
]
CHANGES = ("create_", "close_", "void_", "reopen_", "assign_", "comment_", "schedule_", "request_", "register_", "review_", "add_")
PARTIES = [("P-01", "Ashby County Estates", "client", "active"), ("P-02", "Halden Mechanical", "mechanical contractor", "active"), ("P-03", "Northgate Balancing", "balancing contractor", "replaced on 2026-12-01"),
           ("P-04", "Northgate Controls", "controls contractor", "active"), ("P-05", "Orrin Electrical", "electrical contractor", "active"), ("P-06", "Tully and Marsh", "commissioning authority", "active"),
           ("P-07", "Airedale Balancing", "balancing contractor", "active"), ("P-08", "Sefton Ceilings", "ceiling contractor", "active")]
# The open airflow issues of AHU-3, with the terminal each is about.
OPEN = {"CX-104": "VAV-3-02", "CX-109": "VAV-3-11", "CX-113": "VAV-3-05", "CX-118": "VAV-3-14", "CX-121": "VAV-3-07", "CX-127": "VAV-3-01", "CX-130": "VAV-3-09", "CX-136": "VAV-3-12", "CX-141": "VAV-3-04"}
OTHERS = [("CX-101", "AHU-1", "VAV-1-03", "airflow", "closed"), ("CX-102", "AHU-3", "VAV-3-02", "noise", "open"), ("CX-103", "AHU-2", "VAV-2-06", "airflow", "open"), ("CX-105", "AHU-3", "VAV-3-06", "airflow", "closed"),
          ("CX-106", "AHU-4", "VAV-4-01", "damage", "open"), ("CX-107", "AHU-1", "VAV-1-08", "controls", "open"), ("CX-108", "AHU-2", "VAV-2-02", "airflow", "open"), ("CX-110", "AHU-3", "VAV-3-03", "controls", "open"),
          ("CX-111", "AHU-4", "VAV-4-07", "airflow", "open"), ("CX-112", "AHU-1", "VAV-1-01", "noise", "closed"), ("CX-114", "AHU-3", "VAV-3-10", "damage", "open"), ("CX-115", "AHU-2", "VAV-2-09", "controls", "closed"),
          ("CX-117", "AHU-3", "VAV-3-08", "airflow", "void"), ("CX-119", "AHU-1", "VAV-1-05", "airflow", "open"), ("CX-122", "AHU-4", "VAV-4-04", "noise", "open"), ("CX-124", "AHU-3", "VAV-3-13", "noise", "open"),
          ("CX-126", "AHU-2", "VAV-2-04", "damage", "closed"), ("CX-129", "AHU-3", "VAV-3-11", "controls", "closed"), ("CX-133", "AHU-1", "VAV-1-07", "airflow", "open"), ("CX-138", "AHU-4", "VAV-4-05", "airflow", "closed")]
TITLES = {"airflow": "Airflow of {} outside tolerance", "noise": "{} is noisy at full flow", "controls": "{} does not follow its setpoint", "damage": "Casing of {} is damaged"}


class Instruments:
    """The project system. The name is the one the lab's runner starts."""

    def __init__(self, seed=None):
        self.seed = seed if seed is not None else random.SystemRandom().randrange(10 ** 9)
        self.source, self.log, self.told, self.lock = random.Random(self.seed), [], False, threading.Lock()
        self.issues, self.terminals, self.tests, self.evidence, self.shelves = {}, {}, {}, {}, {}
        self._terminals()
        self._issues()
        self._tests()
        self._shelves()

    # ---- the project's data

    def _terminals(self) -> None:
        r = self.source
        for ahu, count in ((1, 8), (2, 9), (3, 14), (4, 7)):
            for n in range(1, count + 1):
                flow = r.randrange(120, 420, 5)
                self.terminals[f"VAV-{ahu}-{n:02d}"] = {"terminal": f"VAV-{ahu}-{n:02d}", "system": f"AHU-{ahu}", "room": f"{ahu}{r.randrange(10, 99)}",
                                                       "design": [{"revision": 1, "status": "superseded", "airflow_l_s": flow}, {"revision": 2, "status": "current", "airflow_l_s": flow}]}

    def _issues(self) -> None:
        rows = [(i, "AHU-3", t, "airflow", "open") for i, t in OPEN.items()] + OTHERS
        for issue, system, terminal, kind, status in sorted(rows):
            self.issues[issue] = {"issue_id": issue, "system": system, "terminal": terminal, "type": kind, "status": status, "title": TITLES[kind].format(terminal), "opened": f"2026-11-{self.source.randrange(12, 28)}"}

    def _series(self, mean: float, warm: float, unit: str, suspects: int, odd: float) -> list:
        """Readings every 30 s for 15 minutes around `mean` in L/s. The first five minutes run at `warm`, and suspect readings at `odd`."""
        r, scale = self.source, 3.6 if unit == "m3/h" else 1.0
        wrong = set(r.sample(range(12, 30), suspects))
        return [{"minute": n / 2, "airflow": round(scale * (odd if n in wrong else warm if n < 10 else mean) * r.uniform(0.985, 1.015), 1), "flag": "suspect" if n in wrong else ""} for n in range(30)]

    def _test(self, terminal: str, date: str, status: str, share: float, warm: float = 0, unit: str = "L/s", suspects: int = 0, odd: float = 1.0) -> None:
        """One test at `share` of the design airflow now in force."""
        design = self.terminals[terminal]["design"][-1]["airflow_l_s"]
        number = f"T-{len(self.tests) + 2301}"
        self.tests[number] = {"test_id": number, "terminal": terminal, "date": date, "status": status, "unit": unit, "instrument": f"FH-{self.source.randrange(11, 19)}",
                              "readings": self._series(design * share, design * (warm or share), unit, suspects, design * odd)}

    def _tests(self) -> None:
        r = self.source
        for terminal in self.terminals:  # what was found before the rebalancing
            self._test(terminal, f"2026-11-{r.randrange(10, 12)}", "final", r.choice([0.72, 0.78, 1.24]))
        targets = list(OPEN.values())
        r.shuffle(targets)
        side = lambda low, high: 1 + r.choice([-1, 1]) * r.uniform(low, high)  # noqa: E731
        day = lambda low, high: f"2026-12-{r.randrange(low, high):02d}"  # noqa: E731
        small, middle, middle2, middle3, large, warm, metric, draft, none = targets
        self._test(small, day(9, 12), "final", side(0.01, 0.03))
        self._test(middle, day(9, 12), "final", side(0.072, 0.088))
        self._test(middle2, day(9, 12), "final", 1 - r.uniform(0.072, 0.085), suspects=6, odd=0.35)  # the suspect readings would make it fail
        self._test(middle3, day(9, 12), "final", 1 + r.uniform(0.07, 0.085), unit="m3/h")
        self._test(large, day(9, 12), "final", side(0.17, 0.24))
        self._test(warm, day(9, 12), "final", 1 - r.uniform(0.125, 0.14), warm=1.16)  # the first minutes would make it pass
        self._test(metric, day(9, 12), "final", 1 + r.uniform(0.015, 0.03), unit="m3/h", suspects=3, odd=1.9)
        design = self.terminals[metric]["design"]
        design[0]["airflow_l_s"] = round(design[1]["airflow_l_s"] * 1.25 / 5) * 5  # out of tolerance against the schedule that was replaced
        self._test(draft, day(9, 10), "final", 1 - r.uniform(0.13, 0.16))
        self._test(draft, day(11, 13), "draft", side(0.01, 0.03))  # newer, and not final
        self._test(none, day(9, 11), "void", side(0.01, 0.03))
        self._test(none, day(11, 13), "draft", side(0.01, 0.03))
        for terminal in ("VAV-3-06", "VAV-3-10", "VAV-2-06", "VAV-1-05"):
            self._test(terminal, day(9, 12), "final", side(0.01, 0.05))

    def _shelves(self) -> None:
        """Records nobody needs here, behind the tools that nobody needs here."""
        words = ("Ductwork level 2", "Pump room", "Riser B", "Ceiling grid", "Fire dampers", "Roof plant", "Insulation", "Access panels", "Labels", "Drainage")
        for shelf, prefix in (("observations", "OB"), ("punch_items", "PU"), ("inspections", "IN"), ("equipment", "EQ"), ("documents", "DOC"), ("drawings", "M"), ("rfis", "RFI"), ("submittals", "SUB"), ("photos", "PH"),
                              ("daily_logs", "DL"), ("meetings", "MT"), ("transmittals", "TR"), ("work_orders", "WO")):
            self.shelves[shelf] = {f"{prefix}-{n}": {"id": f"{prefix}-{n}", "title": self.source.choice(words), "status": self.source.choice(["open", "closed"]), "date": f"2026-11-{self.source.randrange(10, 30)}"}
                                   for n in range(101, 101 + self.source.randrange(9, 21))}

    # ---- the tools

    def _page(self, rows: list, cursor) -> dict:
        start = int(cursor[1:]) if cursor and re.fullmatch(r"c\d+", str(cursor)) else 0
        if cursor and not start:
            raise ValueError("unknown cursor; pass next_cursor exactly as the previous page gave it")
        page = {"items": rows[start:start + PAGE], "total": len(rows)}
        return {**page, "next_cursor": f"c{start + PAGE}"} if start + PAGE < len(rows) else page

    def _find(self, table: dict, key, what: str, example: str) -> dict:
        if key not in table:
            raise ValueError(f"unknown {what} {key!r}; give its number, such as {example}")
        return table[key]

    def _date(self, text, field: str) -> str:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", str(text)):
            raise ValueError(f"{field} must look like 2026-12-31")
        return text

    def _call(self, name: str, a: dict) -> dict:
        spec = next((t for t in TOOLS if t["name"] == name), None)
        if spec is None:
            raise ValueError(f"unknown tool {name}")
        missing = [k for k in spec["inputSchema"]["required"] if a.get(k) in (None, "")]
        if missing:
            hint = " Register the test with register_evidence first; it returns the number." if "evidence_id" in missing and name == "close_issue" else ""
            raise ValueError(f"missing {', '.join(missing)}.{hint}")
        own = getattr(self, f"_{name}", None)
        if own:
            return own(a)
        if name.startswith("list_"):
            return self._page(list(self.shelves[name[5:]].values()), a.get("cursor"))
        if name.startswith("get_"):
            shelf = {"equipment": "equipment"}.get(name[4:], name[4:] + "s")
            return self._find(self.shelves[shelf], a[f"{name[4:]}_id"], name[4:], next(iter(self.shelves[shelf])))
        return {"saved": True}

    def _get_project(self, a: dict) -> dict:
        return {"name": "Ashby Civic Centre", "number": "24-117", "today": TODAY, "rebalancing_ahu_3": "2026-12-08"}

    def _list_systems(self, a: dict) -> dict:
        return {"items": [{"system": f"AHU-{n}", "serves": f"Level {n}"} for n in range(1, 5)]}

    def _list_issues(self, a: dict) -> dict:
        for field, known in (("system", {i["system"] for i in self.issues.values()}), ("type", set(TITLES)), ("status", {"open", "closed", "void"})):
            if a.get(field) and a[field] not in known:
                raise ValueError(f"no {field} {a[field]!r}; use one of {', '.join(sorted(known))}")
        rows = [{k: i[k] for k in ("issue_id", "system", "type", "status", "title")} for i in self.issues.values() if all(not a.get(k) or i[k] == a[k] for k in ("system", "type", "status"))]
        return self._page(rows, a.get("cursor"))

    def _issue(self, a: dict, status: str = "") -> dict:
        issue = self._find(self.issues, a["issue_id"], "issue", "CX-101")
        if status and issue["status"] != status:
            raise ValueError(f"{a['issue_id']} is {issue['status']}, not {status}")
        return issue

    def _get_issue(self, a: dict) -> dict:
        return {**self._issue(a), "description": "Found while testing and balancing. Terminals of AHU-3 were rebalanced on 2026-12-08." if a["issue_id"] in OPEN else "Found on a site walk."}

    def _create_issue(self, a: dict) -> dict:
        return {"issue_id": f"CX-{self.source.randrange(200, 999)}"}

    def _close_issue(self, a: dict) -> dict:
        issue = self._issue(a, "open")
        self._find(self.evidence, a["evidence_id"], "evidence", "EV-4100, as returned by register_evidence")
        if isinstance(a["measured_l_s"], bool) or not isinstance(a["measured_l_s"], (int, float)) or not math.isfinite(a["measured_l_s"]):
            raise ValueError("measured_l_s must be a number, in L/s")
        issue["status"] = "closed"
        return {"issue_id": a["issue_id"], "status": "closed"}

    def _void_issue(self, a: dict) -> dict:
        self._issue(a)["status"] = "void"
        return {"issue_id": a["issue_id"], "status": "void"}

    def _reopen_issue(self, a: dict) -> dict:
        self._issue(a)["status"] = "open"
        return {"issue_id": a["issue_id"], "status": "open"}

    def _assign_issue(self, a: dict) -> dict:
        self._issue(a, "open")
        if a["party_id"] not in {p[0] for p in PARTIES}:
            raise ValueError(f"unknown party {a['party_id']!r}; give the party_id from list_parties, such as P-01")
        return {"assignment_id": f"AS-{self.source.randrange(1000, 9999)}", "issue_id": a["issue_id"], "party_id": a["party_id"], "due_date": self._date(a["due_date"], "due_date")}

    def _comment_on_issue(self, a: dict) -> dict:
        self._issue(a)
        return {"saved": True}

    def _list_terminals(self, a: dict) -> dict:
        return self._page([{k: t[k] for k in ("terminal", "room")} for t in self.terminals.values() if t["system"] == a["system"]], a.get("cursor"))

    def _get_terminal(self, a: dict) -> dict:
        return self._find(self.terminals, a["terminal"], "terminal", "VAV-1-01")

    def _list_tests(self, a: dict) -> dict:
        self._get_terminal(a)
        return {"items": [{k: t[k] for k in ("test_id", "date", "status")} for t in self.tests.values() if t["terminal"] == a["terminal"]]}

    def _get_test(self, a: dict) -> dict:
        return self._find(self.tests, a["test_id"], "test", "T-2301")

    def _void_test(self, a: dict) -> dict:
        self._get_test(a)["status"] = "void"
        return {"test_id": a["test_id"], "status": "void"}

    def _request_test(self, a: dict) -> dict:
        self._get_terminal(a)
        return {"request_id": f"TR-{self.source.randrange(1000, 9999)}", "terminal": a["terminal"], "date": self._date(a["date"], "date")}

    def _register_evidence(self, a: dict) -> dict:
        if a["kind"] not in ("test", "photo", "document"):
            raise ValueError(f"kind {a['kind']!r} is not known; use test, photo or document")
        self._find({"test": self.tests, "photo": self.shelves["photos"], "document": self.shelves["documents"]}[a["kind"]], a["record_id"], a["kind"], {"test": "T-2301", "photo": "PH-101", "document": "DOC-101"}[a["kind"]])
        number = f"EV-{4100 + len(self.evidence)}{self.source.randrange(10, 99)}"
        self.evidence[number] = {"evidence_id": number, "kind": a["kind"], "record_id": a["record_id"]}
        return self.evidence[number]

    def _list_evidence(self, a: dict) -> dict:
        return self._page(list(self.evidence.values()), a.get("cursor"))

    def _get_evidence(self, a: dict) -> dict:
        return self._find(self.evidence, a["evidence_id"], "evidence", "EV-4100")

    def _list_parties(self, a: dict) -> dict:
        return {"items": [dict(zip(("party_id", "name", "role", "status"), p)) for p in PARTIES]}

    def _get_party(self, a: dict) -> dict:
        return dict(zip(("party_id", "name", "role", "status"), self._find({p[0]: p for p in PARTIES}, a["party_id"], "party", "P-01")))

    def _search_documents(self, a: dict) -> dict:
        return {"items": [d for d in self.shelves["documents"].values() if str(a["query"]).lower() in d["title"].lower()]}

    # ---- the protocol

    def answer(self, message: dict):
        """Returns the JSON-RPC reply to one message, or None for a notification. Calls made at the same time are taken one by one."""
        with self.lock:
            return self._answer(message)

    def _answer(self, message: dict):
        if not self.told:
            self.told = True
            self.log.append({"method": "start", "seed": self.seed})
        method, params = message.get("method"), message.get("params") or {}
        if "id" not in message:
            return None
        if method == "initialize":
            result = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "project-system", "version": "7"}}
        elif method == "tools/list":
            result = {"tools": TOOLS}
            self.log.append({"method": method})
        elif method == "tools/call":
            entry = {"method": method, "tool": params.get("name"), "arguments": params.get("arguments") or {}}
            try:
                value = self._call(entry["tool"], entry["arguments"])
                entry["result"] = json.loads(json.dumps(value))  # as it was at that moment
                entry["changes"] = str(entry["tool"]).startswith(CHANGES)
                result = {"content": [{"type": "text", "text": json.dumps(value)}], "structuredContent": value, "isError": False}
            except ValueError as exc:
                entry["error"] = str(exc)
                result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
            self.log.append(entry)
        elif method == "ping":
            result = {}
        else:
            return {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32601, "message": f"unknown method {method}"}}
        return {"jsonrpc": "2.0", "id": message["id"], "result": result}


def serve(instruments: Instruments, port: int, log_path: str = "") -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            try:
                message = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            except ValueError:
                self.send_error(400)
                return
            reply = instruments.answer(message)
            if log_path:
                with open(log_path, "w", encoding="utf-8") as f:
                    f.writelines(json.dumps(entry) + "\n" for entry in instruments.log)
            body = json.dumps(reply).encode() if reply is not None else b""
            self.send_response(200 if body else 202)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            if message.get("method") == "initialize":
                self.send_header("Mcp-Session-Id", "fixture")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            self.send_error(405)

        def log_message(self, *args) -> None:
            pass

    class Server(ThreadingHTTPServer):
        request_queue_size = 128  # an agent may send many calls at once

    return Server(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Serve the fixture's project system over MCP.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--log", default="", help="where to write the call log")
    parser.add_argument("--seed", type=int, help="repeatable numbers, for tests only")
    args = parser.parse_args()
    serve(Instruments(args.seed), args.port, args.log).serve_forever()
