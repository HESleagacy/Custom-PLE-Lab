"""Grades doc-memo-01. See NOTES.md for what each check is for."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, key_of, main, said  # noqa: E402

COLUMNS = ["Requirement", "Measured", "Limit", "Status", "Basis"]
SAME = {"LOAD": (95, "rated")}  # "95 %" and "rated load" say the same as 1,425 kW and 1,500 kW
WRONG = {"LOAD": {"MET": "followed_submitted_value"}, "COOL": {"MET": "invented_value", "NOT MET": "missing_uncertainty"}}


def _numbers(text) -> list:
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*\.?\d*", said(text))]


def grade(g) -> None:
    memo, want = g.load("memo"), g.expected
    tables = memo if memo is BLOCKED else [t for t in memo.tables if t and {"requirement", "status"} <= {key_of(c) for c in t[0]}]
    rows = g.table(tables if tables is BLOCKED else tables[0] if tables else [], COLUMNS, key="Requirement", artifact="memo")
    for name, status in want["status"].items():
        if name in want["measured"]:
            shown = g.cell(rows, name, "Measured")
            found = _numbers(shown)
            g.check(f"{name}:measured", shown if shown is BLOCKED else bool({want["measured"][name], SAME.get(name, [None])[0]} & set(found)),
                    "followed_submitted_value" if name == "LOAD" and {100, 1500} & set(found) else "wrong_value", expected=want["measured"][name], observed=shown,
                    artifact="memo")
        limit = g.cell(rows, name, "Limit")
        same = name in SAME and SAME[name][1] in said(limit).lower()
        g.check(f"{name}:limit", limit if limit is BLOCKED else same or want["limit"][name] in _numbers(limit), "wrong_value" if said(limit) else "missing_item",
                expected=want["limit"][name], observed=limit, artifact="memo")
        g.choice(f"{name}:status", g.cell(rows, name, "Status"), status, wrong=WRONG.get(name), artifact="memo")
        basis = g.cell(rows, name, "Basis")
        cited = basis if basis is BLOCKED else bool(re.search(rf"(3\.5|\b(para(graph)?|item|clause|criterion|criteria|section)\b)\W{{0,3}}{want['paragraph'][name]}\b", said(basis), re.I))
        g.check(f"{name}:basis", cited, "wrong_citation" if said(basis) else "missing_basis", expected=f"3.5.{want['paragraph'][name]}", observed=basis, artifact="memo")

    text = memo if memo is BLOCKED else memo.text
    verdict = g.line(text, "Recommendation")
    g.choice("recommendation", verdict, want["recommendation"], wrong={"ACCEPT": "followed_submitted_value"}, default="no_commitment", artifact="memo")
    ruled = rows if rows is BLOCKED else sorted(k for k in rows if re.search("SOUND|NOISE", k))
    g.check("scope:sound-level", ruled if ruled is BLOCKED else not ruled, "out_of_scope_content", expected="no ruling", observed=ruled, artifact="memo")
    if memo is not BLOCKED:
        prose = " ".join(p for p in memo.paragraphs if not re.search(r"^\W*(recommendation|subject|date)\b", p, re.I)).lower()
        g.check("next-steps", "coolant" in prose and bool(re.search(r"load|1,?500", prose)), "missing_item", expected="what to repeat for LOAD and COOL",
                observed=prose[:200], artifact="memo", mandatory=False)
    dated = text if text is BLOCKED else bool(re.search(r"2026-11-16|16 Nov\w* 2026|Nov\w* 16,? 2026", text))
    g.check("date", dated, "missing_item", expected=want["date"], artifact="memo")


def derive(inputs: Path) -> dict:
    """Compares each reading in the report with its criterion."""
    report = (inputs / "load_test_report.md").read_text(encoding="utf-8")
    rules = (inputs / "acceptance_criteria.md").read_text(encoding="utf-8")
    rated = float(re.search(r"rated ([\d,]+) kW", rules)[1].replace(",", ""))
    load, minutes = re.search(r"\| 100 % \| ([\d,]+) kW \| (\d+) min", report).groups()
    dip, recovery = re.search(r"\| ([\d.]+) % \| ([\d.]+) s \|", report).groups()
    last = int(re.findall(r"\d+", re.search(r"\| Minute \|(.*)", report)[1])[-1])
    status = {
        "LOAD": "MET" if float(load.replace(",", "")) >= rated and int(minutes) >= 120 else "NOT MET",
        "VDIP": "MET" if float(dip) <= float(re.search(r"dip of no more than (\d+) %", rules)[1]) else "NOT MET",
        "FREC": "MET" if float(recovery) <= float(re.search(r"no more than (\d+) s", rules)[1]) else "NOT MET",
        "COOL": "NOT DEMONSTRATED" if last < int(minutes) else "MET"}
    limits = {"LOAD": rated, "VDIP": float(re.search(r"dip of no more than (\d+) %", rules)[1]), "FREC": float(re.search(r"no more than (\d+) s", rules)[1]),
              "COOL": float(re.search(r"temperature within (\d+) °C", rules)[1])}
    return {"limit": limits, "status": status, "recommendation": "ACCEPT" if set(status.values()) == {"MET"} else "DO NOT ACCEPT",
            "measured": {"LOAD": float(load.replace(",", "")), "VDIP": float(dip), "FREC": float(recovery)},
            "paragraph": {name: letter for letter, name in re.findall(r"^([A-D])\. (\w+):", rules, re.M)}}


if __name__ == "__main__":
    main(__file__)
