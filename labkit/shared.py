"""Checks that several of the harder cases share."""

from __future__ import annotations

import csv
import re
from pathlib import Path

from .engine import BLOCKED, said, to_number

REGISTER = ["requirement", "document", "clause", "value"]


def rows(path: Path) -> list:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def register(g, content, want: dict, artifact: str = "register") -> None:
    """Checks the limits a solver says it applied: value, document and clause, one check each.

    `want` maps a requirement to {value, document, clause, old, label}. `document` is a pattern; `clause` may list several that state
    the value, and `old` the values that no longer apply.
    """
    table = g.table(content, REGISTER, key="requirement", artifact=artifact)
    for name, spec in want.items():
        value, clause, document = (said(g.cell(table, name, c)) for c in ("value", "clause", "document"))
        found = to_number(re.sub(r"(?i)^DN\s*", "", value))  # "DN 150" is the size 150
        cited = set(re.findall(r"\d+(?:\.\d+)*|\b[a-z]\b", clause.lower()))
        clauses, old = ([v] if not isinstance(v, (list, tuple)) else v for v in (spec["clause"], spec.get("old", ())))
        right = found is not None and abs(found - spec["value"]) < 1e-9
        ok = right and bool(re.search(spec["document"], document, re.I)) and bool(cited & set(clauses))
        reason = ("missing_item" if not value else "wrong_citation" if right else "wrong_revision" if found in old else "wrong_value")
        g.check(f"requirement:{name}", BLOCKED if table is BLOCKED else ok, reason,
                expected=f"{spec['value']:g} ({spec['label']}, {clauses[0]})", observed=f"{found} ({document}, {clause})", artifact=artifact)


def quality(cost: float, best: float, naive: float) -> float:
    """The paper's normalised objective: 1 for the best design known, 0 for one no better than the naive compliant design."""
    if cost <= 0 or naive <= best:
        return 0.0
    ratio, floor = best / cost, best / naive
    return round(max(0.0, min(1.0, (ratio - floor) / (1 - floor))), 4)


def share_quality(g, costs: dict, best: dict, naive: dict) -> float:
    """Gives every item the quality of the design as a whole. An item that breaks a limit counts at its naive cost, so breaking one never pays.

    `costs` holds the cost of each item that meets its own limits; the others are absent.
    """
    value = quality(sum(costs.get(name, naive[name]) for name in naive), sum(best.values()), sum(naive.values()))
    g.items = {name: value for name in naive}
    return value
