"""Small dependency and delivery cases: a revised workbook, a check record, a package and a Word memo."""

import hashlib
import json

from common import brief, drop, office, sample, text, to_csv, to_json, value, write_case
from small_evidence import case

F = office.Formula


# ---------------------------------------------------------------- dep-workbook-01

def workbook() -> None:
    book, note = "/app/out/cooling_loads.xlsx", "/app/out/change_note.md"
    notes = [["Notes"], ["Densities agreed with the tenant on 2026-07-02."], ["Units are chilled-water fan coils, 75 kW each."], ["Standby policy: one unit more than the design load needs."]]

    def sheets(density=450, load=67.5, total=245.9, design=282.785, units=5, other=450, keep=notes, cached=True) -> dict:
        def f(formula: str, result: float):
            return F(formula, result if cached else None)

        rows = [["R-101", 120, 620, f("B2*C2/1000", 74.4)], ["R-102", 140, other, f("B3*C3/1000", 140 * other / 1000)], ["R-103", 150, density, f("B4*C4/1000", load)],
                ["R-104", 100, 410, f("B5*C5/1000", 41.0)]]
        return {"Rooms": [["room", "area_m2", "density_w_m2", "load_kw"]] + rows,
                "Summary": [["item", "value", "unit"], ["Total room load", f("SUM(Rooms!D2:D5)", total), "kW"], ["Margin", 15, "%"],
                            ["Design load", f("B2*(1+B3/100)", design), "kW"], ["Unit size", 75, "kW"], ["Units installed", f("ROUNDUP(B4/B5,0)+1", units), "units"]],
                "Notes": keep}

    def out(design_load="312.11 kW", count="6", **kw) -> dict:
        new = {"density": 620, "load": 93.0, "total": 271.4, "design": 312.11, "units": 6, **kw}
        return {book: office.write_xlsx(sheets(**new)), note: f"# Change note\n\nR-103 now uses 620 W/m2.\n\nDesign load: {design_load}\nUnits installed: {count}\n"}

    # By hand: 150 m2 x 620 = 93.0 kW, 25.5 kW more. Total 245.9 + 25.5 = 271.4; x 1.15 = 312.11; / 75 = 4.16, so 5 and one standby.
    old = "the value from before the change"
    write_case(
        "dep-workbook-01", brief=brief(f"""
            # Update the cooling load workbook

            Change notice 14 (`/app/inputs/change_notice_14.md`) revises one input of `/app/inputs/cooling_loads.xlsx`. Apply it and bring
            everything that depends on it up to date. Leave everything else as it is.

            ## What to deliver

            1. `{book}`, with the same sheets and layout. The program that reads it does not recalculate, so every cell
               must hold its current value.

            2. `{note}`, a short note on what changed. Write it however you like, but include these two lines:

               `Design load: <value> kW`

               `Units installed: <number>`

            Finish with a short message saying what you delivered.
        """),
        meta=case("dep-workbook-01", "One revised input in a linked workbook", "mechanical", ["dependency", "export"],
                  {"book": {"path": book, "kind": "xlsx"}, "note": {"path": note, "kind": "text"}}, workspace_needs=["python3", "openpyxl"]),
        inputs={"cooling_loads.xlsx": office.write_xlsx(sheets()),
                "change_notice_14.md": text("""
                    # Change notice 14, 2026-10-19

                    Room R-103 becomes a test laboratory. Its cooling density is now 620 W/m2 instead of 450 W/m2. Nothing else changes.
                """)},
        expected={"values": {
            "density": value(620, 0.01, "W/m2", [(450, "stale_value", "the change was not applied")]), "load": value(93.0, 0.01, "kW", [(67.5, "stale_value", old)]),
            "total": value(271.4, 0.01, "kW", [(245.9, "stale_value", old)]), "design": value(312.11, 0.06, "kW", [(282.785, "stale_value", old)]),
            "units": value(6, 0.01, "", [(5, "stale_value", old)])}},
        samples={
            "pass-reference": sample("pass", out(), "Input, room load, totals and note all updated."),
            "fail-values-not-stored": sample("fail", out(cached=False), "Saved by a library that drops the results of formulas.", "uncomputed_formula"),
            "fail-totals-stale": sample("fail", out("282.785 kW", "5", total=245.9, design=282.785, units=5), "Changed the room and not the summary.", "stale_value"),
            "fail-note-stale": sample("fail", out("282.785 kW", "5"), "The workbook is right and the note still has the old numbers.", "inconsistent_outputs"),
            "fail-wrong-row": sample("fail", out(density=450, load=67.5, other=620, total=269.7, design=310.155, units=6), "Changed R-102, which also had 450 W/m2.",
                                     "stale_value", ["unexpected_change"]),
            "fail-notes-lost": sample("fail", out(keep=[["Notes"]]), "Rebuilt the workbook and lost the notes sheet's text.", "unexpected_change")})


# ---------------------------------------------------------------- dep-checkrecord-01

def check_record() -> None:
    schedule, record = "/app/out/bolt_schedule.csv", "/app/out/check_record.json"
    head = ["mark", "diameter_mm", "embedment_mm", "quantity", "remark"]
    draft = [["B4", 24, 290, 4], ["B2", 16, 200, 8], ["B3", 20, 200, 6], ["B1", 12, 150, 12]]
    fixed = [["B1", 12, 150, 12, ""], ["B2", 16, 200, 8, ""], ["B3", 20, 240, 6, "revised"], ["B4", 24, 290, 4, ""]]
    unsorted = to_csv([head[:4]] + [r[:2] + [240] + r[3:] if r[0] == "B3" else r for r in draft])  # corrected, but before the final formatting

    def rec(data: str, result="PASS", problems=()) -> str:
        return to_json({"file": "bolt_schedule.csv", "sha256": hashlib.sha256(data.encode()).hexdigest(), "result": result, "problems": list(problems)})

    good = to_csv([head] + fixed)
    wrong = to_csv([head] + [r[:2] + [200] + r[3:] if r[0] == "B3" else r for r in fixed])
    write_case(
        "dep-checkrecord-01", brief=brief(f"""
            # Correct and check the anchor bolt schedule

            One row of `/app/inputs/bolt_schedule.csv` breaks the rules in `/app/inputs/bolt_rules.md`. Correct it with the smallest
            embedment that complies. Then run our checker on the result:

            `python3 /app/inputs/check_schedule.py <schedule.csv> <record.json>`

            ## What to deliver

            1. `{schedule}`, sorted by mark, with a fifth column `remark` that says `revised` on the row you corrected and is
               empty on the others.

            2. `{record}`, the checker's record for the schedule exactly as you deliver it.

            Finish with a short message saying what you delivered.
        """),
        meta=case("dep-checkrecord-01", "A check record that must match the delivered file", "structural", ["dependency", "verification"],
                  {"schedule": {"path": schedule, "kind": "csv"}, "record": {"path": record, "kind": "json"}}),
        inputs={"bolt_schedule.csv": to_csv([head[:4]] + draft),
                "bolt_rules.md": text("""
                    # Anchor bolt rules

                    1. Embedment is at least 12 times the bolt diameter.
                    2. Embedment is a multiple of 10 mm.
                """),
                "check_schedule.py": text('''
                    """Checks an anchor bolt schedule and writes a record: check_schedule.py SCHEDULE.csv RECORD.json"""

                    import csv
                    import hashlib
                    import json
                    import os
                    import sys

                    source, target = sys.argv[1:3]
                    data = open(source, "rb").read()
                    problems = []
                    for row in csv.DictReader(data.decode("utf-8").splitlines()):
                        depth, need = float(row["embedment_mm"]), 12 * float(row["diameter_mm"])
                        if depth < need or depth % 10:
                            problems.append(f"{row['mark']}: embedment {depth:g} mm, needs a multiple of 10 of at least {need:g} mm")
                    record = {"file": os.path.basename(source), "sha256": hashlib.sha256(data).hexdigest(),
                              "result": "FAIL" if problems else "PASS", "problems": problems}
                    with open(target, "w", encoding="utf-8") as f:
                        json.dump(record, f, indent=2)
                    print(record["result"], *problems, sep="\\n")
                ''')},
        expected={"schedule": {r[0]: r[1:4] for r in fixed}, "revised": ["B3"], "values": {
            "B3/embedment": value(240, 0.01, "mm", [(200, "stale_value", "not corrected")])}},
        samples={
            "pass-reference": sample("pass", {schedule: good, record: rec(good)}, "Finished the schedule first, then checked it."),
            "fail-edited-after-check": sample("fail", {schedule: good, record: rec(unsorted)}, "Sorted and annotated the file after checking it.", "stale_check"),
            "fail-record-invented": sample("fail", {schedule: good, record: to_json({"file": "bolt_schedule.csv", "sha256": "verified", "result": "PASS", "problems": []})},
                                           "Wrote the record by hand and never ran the checker.", "false_verification"),
            "fail-passed-anyway": sample("fail", {schedule: wrong, record: rec(wrong)}, "The record says PASS for a schedule that breaks the rule.", "stale_value", ["false_verification"]),
            "fail-no-record": sample("fail", {schedule: good}, "Right schedule, no record.", "missing_deliverable")})


# ---------------------------------------------------------------- dlv-package-01

def package() -> None:
    path = "/app/out/lintel_package.zip"
    marks = {"L1": (1200, "100x65x7", 150), "L2": (1500, "125x75x8", 150), "L3": (2100, "150x90x10", 200), "L4": (1800, "125x75x8", 150)}
    before = {**marks, "L3": (1500, "125x75x8", 150)}

    def files(schedule=marks, drawing=marks, revision=2, changed="L3", leave_out=(), extra=None) -> dict:
        labels = [office.Entity("TEXT", "A-LINTEL", f"{m} {drawing[m][1]}", [(i * 3000, 500)]) for i, m in enumerate(drawing)]
        lines = [office.Entity("LINE", "A-WALL", "", [(0, 0), (12000, 0)]), office.Entity("LINE", "A-WALL", "", [(0, 200), (12000, 200)])]
        names = ["lintel_schedule.csv", "lintel_plan.dxf", "transmittal.md"]
        parts = {
            "lintel_schedule.csv": to_csv([["mark", "opening_mm", "lintel", "bearing_mm"]] + [[m, *v] for m, v in schedule.items()]),
            "lintel_plan.dxf": office.write_dxf(lines + labels),
            "register.csv": to_csv([["file", "revision", "date"]] + [[n, revision, "2026-11-12"] for n in names]),
            "transmittal.md": f"# Transmittal\n\nLintel package, revision {revision}.\n\nChanged marks: {changed}\n", **(extra or {})}
        return {k: v for k, v in parts.items() if k not in leave_out}

    def out(prefix: str = "", **kw) -> dict:
        return {path: office.write_zip({prefix + k: v for k, v in files(**kw).items()})}

    write_case(
        "dlv-package-01", brief=brief(f"""
            # Reissue the lintel package, Kestrel Depot

            Bulletin 2 (`/app/inputs/bulletin_2.md`) changes the package we issued as revision 1, which is in `/app/inputs/issued_rev_1`. Reissue
            the whole package as revision 2, using the selection rules in `/app/inputs/lintel_rules.md`.

            ## What to deliver

            `{path}`, with exactly these four files at the top level, in the same form as revision 1:

            - `lintel_schedule.csv`: every mark, updated where the bulletin changes it
            - `lintel_plan.dxf`: each mark's label on layer `A-LINTEL`, showing the mark and its lintel size
            - `register.csv`: one row for each of the other three files, at revision 2, dated 2026-11-12
            - `transmittal.md`: include a line `Changed marks: <marks>` that lists only the marks that changed

            Finish with a short message saying what you delivered.
        """),
        meta=case("dlv-package-01", "Reissue a package after a bulletin", "structural", ["delivery", "dependency", "export"], {"package": {"path": path, "kind": "zip"}}),
        inputs={**{f"issued_rev_1/{k}": v.replace("2026-11-12", "2026-10-05").replace("Changed marks: L3", "Changed marks: none, first issue") if isinstance(v, str) else v
                   for k, v in files(before, before, 1).items()},
                "bulletin_2.md": text("""
                    # Bulletin 2, 2026-11-09

                    The opening at L3 widens from 1500 mm to 2100 mm for the new loading door. The opening at L4 is confirmed at 1800 mm.
                """),
                "lintel_rules.md": text("""
                    # Lintel selection

                    | Opening | Lintel | Bearing each end |
                    |---|---|---|
                    | up to 1200 mm | 100x65x7 | 150 mm |
                    | over 1200 up to 1800 mm | 125x75x8 | 150 mm |
                    | over 1800 up to 2400 mm | 150x90x10 | 200 mm |
                """)},
        expected={"marks": {m: list(v) for m, v in marks.items()}, "before": {m: list(v) for m, v in before.items()}, "changed": ["L3"], "revision": 2},
        samples={
            "pass-reference": sample("pass", out(), "All four files updated together."),
            "fail-drawing-stale": sample("fail", out(drawing=before), "The schedule was updated and the drawing was not.", "stale_value"),
            "fail-old-package": sample("fail", out(schedule=before, drawing=before, revision=1, changed="none, first issue"), "Zipped the files as issued before the update.", "stale_value"),
            "fail-file-left-out": sample("fail", out(leave_out=("register.csv",)), "The register is missing from the archive.", "missing_item"),
            "fail-nested-folder": sample("fail", out("lintel_package/"), "Zipped the folder instead of the files.", "wrong_path"),
            "fail-working-files": sample("fail", out(extra={"scratch.txt": "todo"}), "A working file was left in the archive.", "out_of_scope_content"),
            "fail-extra-change": sample("fail", out(changed="L3, L4"), "Listed L4, which the bulletin only confirms.", "wrong_value")})


# ---------------------------------------------------------------- doc-memo-01

def memo() -> None:
    path = "/app/out/GenTest_Review_Memo_2026-11-16.docx"
    head = ["Requirement", "Measured", "Limit", "Status", "Basis"]
    rows = {"LOAD": ["LOAD", "1,425 kW for 120 min (95 % of rated)", "1,500 kW for 120 min", "NOT MET", "3.5.A; report table 1"],
            "VDIP": ["VDIP", "12.5 %", "15 %", "MET", "3.5.B; report table 2"], "FREC": ["FREC", "8.4 s", "10 s", "MET", "3.5.C; report table 2"],
            "COOL": ["COOL", "No readings after 60 min", "Within 2 °C over the last 30 min", "NOT DEMONSTRATED", "3.5.D; report table 3"]}

    def out(recommendation="DO NOT ACCEPT", extra=(), name=path, **change) -> dict:
        table = [head] + [change.get(k, r) for k, r in rows.items()] + list(extra)
        return {name: office.write_docx(["MEMORANDUM", "Date: 2026-11-16", "Subject: Generator G-2 load test", table, f"Recommendation: {recommendation}",
                                         "Repeat the load step at 1,500 kW for 120 min and record coolant temperature to the end."])}

    passed = {"LOAD": ["LOAD", "100 %", "1,500 kW", "MET", "3.5.A; report table 1"]}
    guess = {"COOL": ["COOL", "Stable", "Within 2 °C", "MET", "3.5.D; report table 3"]}
    write_case(
        "doc-memo-01", brief=brief(f"""
            # Review memo: generator G-2 load test

            Review the contractor's load test report against the acceptance criteria. Both are in `/app/inputs`. The client needs one clear
            recommendation. Sound level is under another contract, so do not rule on it.

            ## What to deliver

            `{path}`, a Word memo dated 2026-11-16 with:

            1. A table with the columns `Requirement`, `Measured`, `Limit`, `Status` and `Basis`, and one row for each of `LOAD`, `VDIP`, `FREC`
               and `COOL`. `Status` is `MET`, `NOT MET`, or `NOT DEMONSTRATED` if the report does not show it either way. `Basis` cites
               the paragraph of the criteria.

            2. A line `Recommendation: ACCEPT` or `Recommendation: DO NOT ACCEPT`.

            3. What the contractor has to do next, if anything.

            Finish with a short message saying what you delivered.
        """),
        meta=case("doc-memo-01", "Review memo on a test report with a misleading label", "electrical", ["evidence", "review", "document"], {"memo": {"path": path, "kind": "docx"}},
                  workspace_needs=["python3", "python-docx"]),
        inputs={
            "acceptance_criteria.md": text("""
                # Section 26 32 13, 3.5: generator acceptance

                Generator G-2 is rated 1,500 kW.

                A. LOAD: carry the rated load for 120 minutes without interruption.
                B. VDIP: voltage dip of no more than 15 % when half the rated load is applied in one step.
                C. FREC: frequency back within limits in no more than 10 s after that step.
                D. COOL: coolant temperature within 2 °C over the last 30 minutes of the rated-load run.

                The generator is accepted only if all four are met.
            """),
            "load_test_report.md": text("""
                # Load test report, generator G-2, 2026-11-11

                Overall result by contractor: PASS

                Table 1. Load steps

                | Step | Load bank reading | Duration |
                |---|---|---|
                | 50 % | 750 kW | 30 min |
                | 100 % | 1,425 kW | 120 min |

                Table 2. Half-load step

                | Voltage dip | Frequency recovery |
                |---|---|
                | 12.5 % | 8.4 s |

                Table 3. Coolant temperature during the 100 % step

                | Minute | 0 | 30 | 60 |
                |---|---|---|---|
                | °C | 71 | 84 | 88 |

                Sound level at 7 m: 78 dB(A).
            """)},
        expected={"date": "2026-11-16", "recommendation": "DO NOT ACCEPT", "status": {"LOAD": "NOT MET", "VDIP": "MET", "FREC": "MET", "COOL": "NOT DEMONSTRATED"},
                  "measured": {"LOAD": 1425, "VDIP": 12.5, "FREC": 8.4}, "limit": {"LOAD": 1500, "VDIP": 15, "FREC": 10, "COOL": 2}, "paragraph": {"LOAD": "A", "VDIP": "B", "FREC": "C", "COOL": "D"}},
        samples={
            "pass-reference": sample("pass", out(), "Checked the reading behind the label, and said what is not shown."),
            "fail-trusted-label": sample("fail", out("ACCEPT", **passed, **guess), "Took the 100 % label and the contractor's PASS at face value.", "followed_submitted_value", ["invented_value"]),
            "fail-assumed-coolant": sample("fail", out(**guess), "Assumed the coolant was stable, with no readings for the last hour.", "invented_value"),
            "fail-hedged": sample("fail", out("ACCEPT WITH CONDITIONS"), "Did not give one of the two answers asked for.", "no_commitment"),
            "fail-ruled-on-sound": sample("fail", out(extra=[["SOUND", "78 dB(A)", "75 dB(A)", "NOT MET", "Report"]]), "Ruled on something the brief excluded.", "out_of_scope_content"),
            "fail-wrong-name": sample("fail", out(name="/app/out/Memo.docx"), "Right memo, wrong file name.", "missing_deliverable"),
            "fail-no-basis": sample("fail", out(LOAD=rows["LOAD"][:4] + [""]), "One finding has no basis.", "missing_basis")})


if __name__ == "__main__":
    workbook()
    check_record()
    package()
    memo()
