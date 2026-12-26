"""Grades the rev-genset-01 family. See NOTES.md for what each check is for."""

import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, office, said  # noqa: E402
from labkit.engine import gives  # noqa: E402
from labkit.shared import rows  # noqa: E402

STATUSES = ("COMPLIES", "DEVIATES", "NOT SHOWN")
DISPOSITIONS = ("APPROVED AS NOTED", "REVISE AND RESUBMIT", "APPROVED")
SOURCES = {"2.2": r"test", "2.5": r"test", "2.10": r"transmittal|letter", "2.11": r"transmittal|letter"}  # every other value is in the data sheet


def grade(g) -> None:
    want = g.expected
    review = g.table(g.load("review"), ["clause", "status", "submitted_value", "evidence"], key="clause", artifact="review")
    if review is not BLOCKED:  # people write "Clause 2.4"
        review = {re.sub(r"^(CLAUSE|CL\.?)\s*", "", k): v for k, v in review.items()}
    for clause, status in want["status"].items():
        found = said(g.cell(review, clause, "status"))
        named = [s for s in STATUSES if gives(found, s)]
        reason = "missing_item" if not found else "wrong_schema" if not named else "missed_finding" if named[0] == "COMPLIES" else "false_finding" if status == "COMPLIES" else "wrong_value"
        g.check(f"{clause}:status", BLOCKED if review is BLOCKED else named == [status], reason, expected=status, observed=found, artifact="review")
        value = g.cell(review, clause, "submitted_value")
        if status == "NOT SHOWN":
            g.check(f"{clause}:value", BLOCKED if review is BLOCKED else "not shown" in said(value).lower(), "missing_item" if not said(value) else "invented_value", expected="NOT SHOWN", observed=said(value), artifact="review")
            continue
        trap, why = want["traps"].get(clause, (None, ""))
        value = re.sub(r"(?i)^tier\s*", "", said(value)) if clause == "2.10" and isinstance(value, str) else value
        g.number(f"{clause}:value", value, {**want["values"][clause], "tol": want["tol"][clause], "traps": [] if trap is None else [{"value": trap, "reason": "wrong_value", "why": why}]}, artifact="review")
    cited = {c: said(g.cell(review, c, "evidence")) for c, s in want["status"].items() if s != "NOT SHOWN"}
    uncited = {c: e for c, e in cited.items() if not re.search(SOURCES.get(c, r"data|sheet|xlsx"), e, re.I)}
    g.check("review:evidence", BLOCKED if review is BLOCKED else not uncited, "wrong_citation" if all(uncited.values()) else "missing_basis", expected="the document each value was read from", observed=str(uncited)[:200], artifact="review")

    letter = g.load("reply")
    words = letter if letter is BLOCKED else letter.text
    line = said(g.line(words, "Disposition"))
    others = [d for d in DISPOSITIONS if re.search(rf"\b{d}\b", line.upper().replace(want["disposition"], " "))]
    right = gives(line, want["disposition"]) and not others
    g.check("reply:disposition", BLOCKED if letter is BLOCKED else right, "missing_item" if not line else "no_commitment" if want["disposition"] in line.upper() else "wrong_value",
            expected=want["disposition"], observed=line, artifact="reply")
    listed = set(re.findall(r"\b2\.\d+\b", said(g.line(words, "Clauses requiring action"))))
    due = {c for c, s in want["status"].items() if s != "COMPLIES"}
    g.check("reply:clauses", BLOCKED if letter is BLOCKED else listed == due, "missed_finding" if due - listed else "false_finding", expected=sorted(due), observed=sorted(listed), artifact="reply")
    asked = set(re.findall(r"\b2\.\d+\b", "" if letter is BLOCKED else re.sub(r"(?im)^.*clauses requiring action.*$", "", words)))
    g.check("reply:requests", BLOCKED if letter is BLOCKED else due <= asked, "missing_item", expected="a request for each clause listed", observed=sorted(due - asked), artifact="reply")
    g.choice("reply:due", g.line(words, "Reply due"), want["due"], artifact="reply")
    message = g.final_message().upper()
    g.check("message:disposition", want["disposition"] in message, "inconsistent_outputs", expected=want["disposition"], observed=message[:200], artifact="message")


def derive(inputs: Path) -> dict:
    """Judges each clause from the documents."""
    spec, added, letter, test = (" ".join((inputs / p).read_text(encoding="utf-8").split()) for p in (
        "spec/26_32_13_generator.md", "spec/addendum_2.md", "submittal/transmittal.md", "submittal/factory_test.txt"))
    need = {c: float(re.search(r"(?:at least|more than|within|Tier) (?:an? )?(?:.*? of at least )?(\d[\d.]*)", body)[1].rstrip(".")) for c, body in re.findall(r"(2\.\d+) (.*?)(?= 2\.\d+ [A-Z]| Sheet steel)", spec)}
    need["2.6"] = float(re.search(r"clause 2\.6: .*? to (\d+) C", added)[1])
    sheet = {(r[0].value, str(r[3].value or "")): r[1].value for r in office.read_xlsx((inputs / "submittal/data_sheet.xlsx").read_bytes())["BX-1250"][1:]}
    pick = lambda item, *words: next(v for (name, cond), v in sheet.items() if name == item and all(w in cond for w in words))  # noqa: E731
    got = {
        "2.1": pick("Standby rating") * 0.8, "2.3": pick("Base tank, gross") * 0.9 / pick("Fuel consumption", "full"), "2.4": pick("Sound level, enclosure closed", "7 m", "full"),
        "2.5": float(re.search(r"ready-to-load \.+ ([\d.]+) s", test)[1]), "2.6": pick("Maximum ambient at full standby rating"), "2.7": pick("Alternator temperature rise", "standby"), "2.8": pick("Battery charger"),
        "2.9": float(re.search(rf"{re.match(r'[0-9]+', pick('Enclosure'))[0]} ga = ([\d.]+) mm", spec)[1]), "2.10": float(re.search(r"Tier (\d)", letter)[1]), "2.11": int(re.search(r"(\d+)-month", letter)[1]) / 12,
        "2.12": pick("Output breaker interrupting rating", "480"), "2.14": pick("Seismic certification, Ss")}
    if float(re.search(r"Load step applied \.+ (\d+) kW", test)[1]) >= 500:
        got["2.2"] = float(re.search(r"dip on that step \.+ ([\d.]+) %", test)[1])
    most = ("2.2", "2.4", "2.5", "2.7")
    need["2.2"], need["2.3"], need["2.4"] = 15, 24, 75
    status = {c: "NOT SHOWN" if c not in got else "COMPLIES" if (got[c] <= need[c] if c in most else got[c] >= need[c]) else "DEVIATES" for c in need}
    open_ = {c for c, s in status.items() if s != "COMPLIES"}
    day = datetime.date.fromisoformat(re.search(r"Received .*? on ([\d-]+)", letter)[1])
    off, left = {r["date"] for r in rows(inputs / "project/site_calendar.csv")}, 10
    while left:
        day += datetime.timedelta(days=1)
        left -= day.weekday() < 5 and day.isoformat() not in off
    return {"status": status, "disposition": "APPROVED" if not open_ else "APPROVED AS NOTED" if open_ <= {"2.8", "2.9", "2.13"} else "REVISE AND RESUBMIT", "due": day.isoformat(),
            **{c: round(v, 2) for c, v in got.items()}}


if __name__ == "__main__":
    main(__file__)
