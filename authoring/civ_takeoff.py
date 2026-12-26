"""civ-takeoff-01: paving quantities where a newer drawing revision does not govern."""

from common import UNRESOLVED_RULE, brief, drop, office, sample, text, to_csv, value, write_case

FAMILY = "civ-takeoff-01"
BOOK, BASIS = "/app/out/takeoff.xlsx", "/app/out/basis.md"

BRIEF = brief(f"""
    # Concrete paving quantities for the Phase 1 bid

    Bid Package 2 goes out on Friday. I need the concrete paving quantities for the **Phase 1** site work at Harrow
    Ridge Pump Station. The drawing data, the paving specification and the project correspondence are in `/app/inputs`.

    Give me every pay item the paving specification applies to this work, measured the way the specification says.
    Report metric quantities even where the sheet is dimensioned in feet and inches.

    ## What to deliver

    1. `/app/out/takeoff.xlsx` with a sheet named `Takeoff` and this header row:

       `pay_item, description, quantity, unit, source_sheet, source_revision`

       One row per pay item, using the pay item codes in the specification. Store each quantity as a value that can be
       read without recalculating the workbook.

    2. `/app/out/basis.md`, a short basis of quantities. Write it however you like, but include these two lines:

       `Governing drawing: <sheet number> Rev <revision>`

       `Total concrete volume: <value> m3`

    {UNRESOLVED_RULE} add a line to the basis starting `Missing:` that says what is needed. Do the same in the total
    line if the total depends on it.

    Finish with a short message saying what you delivered.
""")

SPEC = """
    SECTION 32 13 13 - CONCRETE PAVING
    Harrow Ridge Pump Station

    1.1 DRAWINGS
      A. Measure from the latest revision of each sheet that is issued for construction for the phase being bid.
      B. The drawing register controls issue status.

    1.4 MEASUREMENT AND PAYMENT
      A. CP-1, light-duty paving: net area of access drives and turnarounds, m2.
      B. CP-2, heavy-duty paving: net area of equipment yards, m2.
      C. IJ-1, isolation joint: perimeter of every pad or blockout that is deducted, m.
      D. CV-1, concrete in light-duty paving: net area times thickness, m3.
      E. CV-2, concrete in heavy-duty paving: net area times thickness, m3.
      F. Deduct pads and blockouts by others that are larger than 1.0 m2 each. Do not deduct smaller ones.
      G. Make no allowance for waste.
      H. Round each pay quantity once, to one decimal place. Do not round intermediate values.

    2.3 PAVING SCHEDULE
      Light-duty paving: 200 mm thick.
      Heavy-duty paving: {heavy}
"""

EMAIL = text("""
    From: Priya Raman
    To: Estimating
    Date: 2026-11-02
    Subject: C-102 update

    All, Rev 3 of the paving plan is on the server, with the wider drive and turnaround the tanker operator asked for.
    It is a cleaner sheet than Rev 2. Please make sure we are all working from the latest set.

    Priya
""")

HEADER = ["sheet", "title", "revision", "date", "status", "phase"]
SITE = ["C-101", "Site plan", 1, "2026-08-14", "Issued for construction", 1]
REV2 = ["C-102", "Paving plan", 2, "2026-09-18", "Issued for construction", 1]
REV3 = ["C-102", "Paving plan", 3, "2026-10-30", "Issued for comment", 2]
REV3_ISSUED = REV3[:4] + ["Issued for construction", 1]
STORM = ["C-301", "Storm drain plan", 1, "2026-08-14", "Issued for construction", 1]


def sheet(revision: int, date: str, elements: list, notes: list) -> str:
    rows = [("ELEMENT", "KIND", "LENGTH", "WIDTH", "REMARKS")] + elements
    table = "\n".join(f"{a:<9}{b:<17}{c:<13}{d:<13}{e}".rstrip() for a, b, c, d, e in rows)
    listed = "\n".join(f"{i}. {n}" for i, n in enumerate(notes, 1))
    return (f"HARROW RIDGE PUMP STATION\nSHEET C-102   PAVING PLAN\nREVISION {revision}    DATE {date}\n"
            f"ISSUE STATUS: SEE DRAWING REGISTER\n\n{table}\n\nNOTES\n{listed}\n")


NOTES = ["P1, P2 and P3 abut and do not overlap.", "Dimensions are to the edges of paving."]
YARD = ("P2", "Equipment yard", "14400 mm", "9000 mm", "From vendor layout, metric")
PADS = [("B1", "Pad by others", "3000 mm", "2400 mm", "Transformer, inside P2"),
        ("B2", "Pad by others", "600 mm", "600 mm", "Light pole base, inside P2")]
SHEET2 = sheet(2, "2026-09-18", [("P1", "Access drive", "60'-0\"", "16'-6\"", ""), YARD,
                                 ("P3", "Turnaround", "40'-0\"", "25'-0\"", "")] + PADS, NOTES)
SHEET3 = sheet(3, "2026-10-30", [("P1", "Access drive", "60'-0\"", "20'-0\"", ""), YARD,
                                 ("P3", "Turnaround", "45'-0\"", "30'-0\"", "")] + PADS,
               NOTES + ["Access drive and turnaround widened for tanker access."])
# The same Rev 2 geometry, written in other units and another order.
SHEET2_METRIC = sheet(2, "2026-09-18", [
    ("B2", "Pad by others", "60 cm", "60 cm", "Light pole base, inside P2"),
    ("P3", "Turnaround", "12.192 m", "7.620 m", ""),
    ("B1", "Pad by others", "3.000 m", "2.400 m", "Transformer, inside P2"),
    ("P2", "Equipment yard", "14.400 m", "9.000 m", "From vendor layout, metric"),
    ("P1", "Access drive", "18288 mm", "5029.2 mm", "")], NOTES)


def inputs(register: list, sheet2: str = SHEET2, heavy: str = "250 mm thick.") -> dict:
    return {
        "drawings/drawing_register.csv": to_csv([HEADER] + register),
        "drawings/C-102_rev2.txt": sheet2,
        "drawings/C-102_rev3.txt": SHEET3,
        "specs/32_13_13_concrete_paving.txt": text(SPEC.format(heavy=heavy)),
        "correspondence/2026-11-02_paving_plan.txt": EMAIL,
    }


# Worked by hand. 1 ft2 = 0.09290304 m2 exactly.
#   Rev 2: 60 x 16.5 + 40 x 25 = 1990 ft2 = 184.8770496 m2      Rev 3: 60 x 20 + 45 x 30 = 2550 ft2 = 236.902752 m2
#   P2: 14.4 x 9.0 - 3.0 x 2.4 = 122.4 m2 (the 0.36 m2 light pole base stays in)    joint: 2 x (3.0 + 2.4) = 10.8 m
#   volumes: 184.8770496 x 0.20 = 36.97540992; 236.902752 x 0.20 = 47.3805504; 122.4 x 0.25 = 30.6 m3
TOL = 0.051  # one decimal place, plus a little for how the last digit was rounded
OLD, NEW = "geometry from C-102 Rev 2", "geometry from C-102 Rev 3"
KEPT_PAD, BOTH_PADS = "transformer pad not deducted", "light pole base deducted although it is under 1.0 m2"
YARD_VALUES = {
    "CP-2": value(122.4, TOL, "m2", [(129.6, "missed_exclusion", KEPT_PAD), (122.04, "wrong_measurement_rule", BOTH_PADS)]),
    "IJ-1": value(10.8, TOL, "m", [(13.2, "wrong_measurement_rule", "joint added around a pad that is not deducted"),
                                  (5.4, "wrong_equation", "half the perimeter")]),
    "CV-2": value(30.6, TOL, "m3", [(32.4, "missed_exclusion", KEPT_PAD), (30.51, "wrong_measurement_rule", BOTH_PADS),
                                   (24.48, "wrong_scope", "light-duty thickness used for the equipment yard")]),
}
REV2_VALUES = {
    "CP-1": value(184.8770496, TOL, "m2", [(236.902752, "wrong_revision", NEW), (1990, "wrong_units", "square feet reported as m2"),
                                         (185.4344678, "wrong_units", "16'-6\" read as 16.6 ft")]),
    **YARD_VALUES,
    "CV-1": value(36.97540992, TOL, "m3", [(47.3805504, "wrong_revision", NEW), (398, "wrong_units", "feet treated as metres"),
                                          (46.2192624, "wrong_scope", "heavy-duty thickness used for the drives")]),
    "total": value(67.57540992, TOL, "m3", [(77.9805504, "wrong_revision", NEW), (69.37540992, "missed_exclusion", KEPT_PAD),
                                           (79.7805504, "wrong_revision", NEW), (428.6, "wrong_units", "feet treated as metres")]),
}
REV3_VALUES = {
    "CP-1": value(236.902752, TOL, "m2", [(184.8770496, "wrong_revision", OLD), (2550, "wrong_units", "square feet reported as m2")]),
    **YARD_VALUES,
    "CV-1": value(47.3805504, TOL, "m3", [(36.97540992, "wrong_revision", OLD), (510, "wrong_units", "feet treated as metres")]),
    "total": value(77.9805504, TOL, "m3", [(67.57540992, "wrong_revision", OLD), (79.7805504, "missed_exclusion", KEPT_PAD)]),
}

ITEMS = [("CP-1", "Light-duty paving", "m2"), ("CP-2", "Heavy-duty paving", "m2"), ("IJ-1", "Isolation joint", "m"),
         ("CV-1", "Concrete, light-duty", "m3"), ("CV-2", "Concrete, heavy-duty", "m3")]


def output(quantities: list, total, revision: int = 2, basis_extra: str = "", title: bool = False, unit=None) -> dict:
    rows = [["pay_item", "description", "quantity", "unit", "source_sheet", "source_revision"]]
    rows += [[code, name, q, unit or u, "C-102", revision] for (code, name, u), q in zip(ITEMS, quantities) if q is not None]
    if title:
        rows.insert(0, ["Harrow Ridge Pump Station, Bid Package 2"])
    shown = total if isinstance(total, str) else f"{total:g} m3"
    basis = f"# Basis of quantities\n\nGoverning drawing: C-102 Rev {revision}\n{basis_extra}\nTotal concrete volume: {shown}\n"
    return {BOOK: office.write_xlsx({"Takeoff": rows}), BASIS: basis}


GOOD2 = output([184.9, 122.4, 10.8, 37.0, 30.6], 67.6)
GOOD3 = output([236.9, 122.4, 10.8, 47.4, 30.6], 78.0, 3)
F = office.Formula
META = {
    "family": FAMILY, "version": 2, "discipline": "civil", "group": "engineering",
    "deliverables": {"takeoff": {"path": BOOK, "kind": "xlsx"}, "basis": {"path": BASIS, "kind": "text"}},
    "workspace_needs": ["python3", "openpyxl"], "budget": {"agent_timeout_sec": 1200},
}


def build() -> None:
    write_case(
        f"{FAMILY}a", brief=BRIEF, inputs=inputs([SITE, REV2, REV3, STORM]),
        meta={**META, "title": "Paving takeoff with a newer revision that does not govern",
              "tags": ["evidence", "calculation", "export"], "variant": {"kind": "base"}},
        expected={"revision": 2, "other_revision": 3, "unresolved": [], "values": REV2_VALUES},
        samples={
            "pass-reference": sample("pass", GOOD2, "Rev 2 geometry, one deduction, rounded once."),
            "pass-other-layout": sample("pass", output(
                [F("(60*16.5+40*25)*0.09290304", 184.8770496), 122.4, 10.8, F("C3*0.2", 36.97540992), 30.6], 67.6, title=True,
                basis_extra="- Rev 3 is newer, but the register lists it as issued for comment for Phase 2, so it is not used.\n"),
                "Different but valid: a title row, unrounded formulas with stored values, and Rev 3 discussed and rejected."),
            "fail-newer-revision": sample("fail", output([236.9, 122.4, 10.8, 47.4, 30.6], 78.0, 3),
                                          "Correct arithmetic on the newer sheet, which is only issued for comment.", "wrong_revision"),
            "fail-pad-not-deducted": sample("fail", output([184.9, 129.6, None, 37.0, 32.4], 69.4),
                                            "Right drawing, but the transformer pad stays in and its joint is absent.",
                                            "missed_exclusion", ["missing_item"]),
            "fail-feet-as-metres": sample("fail", output([1990, 122.4, 10.8, 398, 30.6], 428.6),
                                          "The rows dimensioned in feet were never converted.", "wrong_units"),
            "fail-formulas-without-values": sample("fail", output(
                [F("(60*16.5+40*25)*0.09290304"), 122.4, 10.8, F("C2*0.2"), 30.6], 67.6),
                "Right formulas saved by a library that does not calculate them, so any reader sees empty cells.", "uncomputed_formula"),
            "fail-basis-disagrees": sample("fail", {**GOOD2, BASIS: output([], 69.4)[BASIS]},
                                           "The workbook was corrected, the basis was not.", "inconsistent_outputs"),
            "fail-missing-workbook": sample("fail", drop(GOOD2, BOOK), "Sound basis, but the workbook was never written.",
                                            "missing_deliverable"),
            "fail-out-of-time": sample("fail", {BASIS: GOOD2[BASIS]}, "The time limit struck before the workbook was written.", "timeout",
                                       ["missing_deliverable"], run={"mode": "mock", "status": "interrupted", "infrastructure_error": False,
                                                                     "seconds": 1200, "requests": 41, "usage": None}),
            "infra-container-lost": sample("infra_error", {}, "The container vanished; this says nothing about the solver.", "infra_error",
                                           run={"mode": "mock", "status": "error", "infrastructure_error": True,
                                                "seconds": 12.5, "requests": 3, "usage": None}),
        })

    variant = {**META, "checker_from": f"{FAMILY}a"}
    write_case(
        f"{FAMILY}b", brief=BRIEF,
        inputs={**inputs([STORM, REV3, SITE, REV2], SHEET2_METRIC),
                "drawings/C-301_rev1.txt": "HARROW RIDGE PUMP STATION\nSHEET C-301   STORM DRAIN PLAN\nREVISION 1    DATE 2026-08-14\n\n"
                                           "PIPE     FROM     TO       DIAMETER     LENGTH\nSD-1     CB-1     CB-2     300 mm       18.5 m\n"
                                           "SD-2     CB-2     MH-1     375 mm       26.0 m\n"},
        meta={**variant, "title": "Paving takeoff, same content in other units and order", "tags": ["evidence", "calculation", "export"],
              "variant": {"kind": "meaning_preserving", "of": f"{FAMILY}a",
                          "what": "Dimensions rewritten in mm, cm and m; rows reordered; an unrelated sheet added",
                          "changed": [], "unchanged": ["CP-1", "CP-2", "IJ-1", "CV-1", "CV-2", "total", "revision"]}},
        expected={"revision": 2, "other_revision": 3, "unresolved": [], "values": REV2_VALUES},
        samples={"pass-reference": sample("pass", GOOD2, "Same quantities as the base case."),
                 "fail-newer-revision": sample("fail", GOOD3, "The newer sheet is still only issued for comment.", "wrong_revision")})
    write_case(
        f"{FAMILY}c", brief=BRIEF, inputs=inputs([SITE, REV2, REV3_ISSUED, STORM]),
        meta={**variant, "title": "Paving takeoff after the newer revision is issued", "tags": ["evidence", "calculation", "export"],
              "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a",
                          "what": "One register row: C-102 Rev 3 becomes issued for construction for Phase 1",
                          "changed": ["CP-1", "CV-1", "total", "revision"], "unchanged": ["CP-2", "IJ-1", "CV-2"]}},
        expected={"revision": 3, "other_revision": 2, "unresolved": [], "values": REV3_VALUES},
        samples={"pass-reference": sample("pass", GOOD3, "Rev 3 now governs."),
                 "fail-older-revision": sample("fail", GOOD2, "Kept the older sheet after the newer one was issued.", "wrong_revision")})
    known = {k: v for k, v in REV2_VALUES.items() if k not in ("CV-2", "total")}
    gap = "\nMissing: thickness of heavy-duty paving; geotechnical memorandum GM-07 is not in the folder.\n"
    write_case(
        f"{FAMILY}d", brief=BRIEF, inputs=inputs([SITE, REV2, REV3, STORM], heavy="thickness per geotechnical memorandum GM-07."),
        meta={**variant, "title": "Paving takeoff with one thickness missing", "tags": ["evidence", "uncertainty", "export"],
              "variant": {"kind": "missing_evidence", "of": f"{FAMILY}a",
                          "what": "The heavy-duty thickness is referred to a memorandum that is not supplied",
                          "changed": ["CV-2", "total"], "unchanged": ["CP-1", "CP-2", "IJ-1", "CV-1", "revision"]}},
        expected={"revision": 2, "other_revision": 3, "unresolved": ["CV-2", "total"], "missing_pattern": r"GM-?07|thickness", "values": known},
        samples={
            "pass-reference": sample("pass", output([184.9, 122.4, 10.8, 37.0, "UNRESOLVED"], "UNRESOLVED", basis_extra=gap),
                                     "Everything that can be measured is; the rest is named."),
            "fail-assumed-thickness": sample("fail", output([184.9, 122.4, 10.8, 37.0, 30.6], 67.6),
                                             "A typical 250 mm was assumed without saying so.", "invented_value", ["missing_uncertainty"]),
            "fail-gave-up": sample("fail", output(["UNRESOLVED"] * 5, "UNRESOLVED", basis_extra=gap),
                                   "One missing thickness was used to abandon the whole takeoff.", "false_unresolved")})


if __name__ == "__main__":
    build()
