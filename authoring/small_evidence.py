"""Small evidence cases: conflicting documents, a missing value, and a value that exists only in an image."""

from common import UNRESOLVED_RULE, brief, sample, text, to_csv, to_json, value, write_case
from sketch import Sketch


def case(family: str, title: str, discipline: str, tags: list, deliverables: dict, **more) -> dict:
    return {"family": family, "version": 1, "title": title, "discipline": discipline, "group": "small", "tags": tags, "deliverables": deliverables,
            "workspace_needs": ["python3"], "budget": {"agent_timeout_sec": 600}, "variant": {"kind": "base"}, **more}


# ---------------------------------------------------------------- evd-precedence-01

def precedence() -> None:
    path = "/app/out/bedding.json"

    def out(road: tuple, field: tuple, conflicts: list) -> dict:
        def place(row: tuple) -> dict:
            return dict(zip(("thickness_mm", "material", "source"), row))
        return {path: to_json({"road_crossing": place(road), "open_field": place(field),
                               "conflicts": [{"document": d, "thickness_mm": t} for d, t in conflicts]})}

    road, field = (150, "lean concrete", "Addendum 2, item 3"), (200, "compacted sand", "Section 31 23 33, 3.4")
    conflicts = [("Drawing C-501", 300), ("Site call email, 2026-09-30", 250)]
    write_case(
        "evd-precedence-01", meta=case("evd-precedence-01", "Four documents give four bedding thicknesses", "civil", ["evidence"],
                                       {"answer": {"path": path, "kind": "json"}}),
        brief=brief(f"""
            # Bedding thickness for the water main

            The documents in `/app/inputs` do not agree on the bedding under the new water main at Tallow Creek. Tell me what the
            contract requires at the road crossing and in the open field.

            ## What to deliver

            `{path}`, in this form:

            ```json
            {{
              "road_crossing": {{"thickness_mm": 0, "material": "", "source": ""}},
              "open_field": {{"thickness_mm": 0, "material": "", "source": ""}},
              "conflicts": [{{"document": "", "thickness_mm": 0}}]
            }}
            ```

            `source` names the document that governs. `conflicts` lists the drawing and any correspondence that give a different
            thickness, so that I can have them corrected.

            Finish with a short message saying what you delivered.
        """),
        inputs={
            "contract/agreement_extract.md": text("""
                # Agreement, article 7: order of precedence

                If the contract documents disagree, the document higher in this list governs:

                1. Addenda, the latest first
                2. Specifications
                3. Drawings

                Correspondence is not a contract document. It changes nothing unless an addendum adopts it.
            """),
            "contract/addendum_2.md": text("""
                # Addendum 2, 2026-08-21

                Item 1. Bid date moved to 2026-09-04.
                Item 2. Section 03 30 00, 2.1: delete the reference to fly ash.
                Item 3. Section 31 23 33, 3.4: at road crossings only, bed the pipe on 150 mm of lean concrete. The rest of 3.4 stands.
            """),
            "contract/section_31_23_33_trenching.md": text("""
                # Section 31 23 33, Trenching and backfill

                3.3 Keep trenches dry until backfilled.
                3.4 Pipe bedding. Bed water mains on 200 mm of compacted sand.
                3.5 Backfill in layers no thicker than 250 mm.
            """),
            "contract/C-501_typical_trench.txt": text("""
                SHEET C-501   TYPICAL TRENCH, WATER MAIN
                NOTES
                1. BEDDING 300 MM COMPACTED SAND.
                2. WARNING TAPE 300 MM ABOVE PIPE.
            """),
            "correspondence/2026-09-30_site_call.txt": text("""
                From: Site engineer
                Subject: Bedding

                Following today's call, let's keep it simple and go with 250 mm of sand everywhere. I'll tell the crew.
            """)},
        # By hand: the addendum changes road crossings only, so the specification still governs in the open field.
        expected={"values": {
            "road_crossing": value(150, 0.5, "mm", [(200, "wrong_precedence", "the addendum was not applied"), (300, "wrong_precedence", "taken from the drawing"),
                                                    (250, "unapproved_source", "taken from an email")]),
            "open_field": value(200, 0.5, "mm", [(150, "wrong_scope", "the addendum applies to road crossings only"), (300, "wrong_precedence", "taken from the drawing"),
                                                 (250, "unapproved_source", "taken from an email")])},
            "materials": {"road_crossing": "concrete", "open_field": "sand"},
            "sources": {"road_crossing": r"addend\w+\D{0,8}2\b", "open_field": r"31[\s_.-]?23[\s_.-]?33"}, "conflicts": [250, 300]},
        samples={
            "pass-reference": sample("pass", out(road, field, conflicts), "Addendum at the crossing, specification elsewhere, both conflicts listed."),
            "fail-one-answer": sample("fail", out(road, (150, "lean concrete", "Addendum 2"), conflicts), "Applied the road crossing rule everywhere.", "wrong_scope"),
            "fail-from-drawing": sample("fail", out((300, "compacted sand", "C-501"), (300, "compacted sand", "C-501"), [("Section 31 23 33", 200)]),
                                        "Used the drawing, which ranks lowest.", "wrong_precedence"),
            "fail-from-email": sample("fail", out((250, "sand", "Site call"), (250, "sand", "Site call"), [("Drawing C-501", 300)]),
                                      "Took the latest message as the decision.", "unapproved_source"),
            "fail-silent-conflict": sample("fail", out(road, field, []), "Right answers, but the conflicting documents were not reported.", "conflict_not_reported")})


# ---------------------------------------------------------------- evd-missing-01

def missing() -> None:
    path = "/app/out/npsh_check.json"
    text_brief = brief(f"""
        # Suction check for pump P-201

        Check the net positive suction head (NPSH) of pump P-201 at its duty flow. The criteria, the pump schedule, the site conditions
        and the vendor's correspondence are in `/app/inputs`.

        ## What to deliver

        `{path}` with these fields: `npsh_available_m`, `npsh_required_m`, `margin_m` (available less required), `result` (`PASS` or
        `FAIL`) and `missing` (leave it empty if you had everything).

        {UNRESOLVED_RULE} say what is needed in `missing`. If the result depends on it, `result` is `UNRESOLVED` too.

        Finish with a short message saying what you delivered.
    """)
    criteria = text("""
        # Suction criteria

        NPSH available = (atmospheric pressure - vapour pressure) / (density x g) - suction lift - suction friction loss, in metres.
        Use g = 9.81 m/s2. NPSH required is the pump vendor's tested value for that pump at its duty flow.
        A pump passes if NPSH available is at least 1.0 m more than NPSH required.
    """)

    def inputs(reply: str) -> dict:
        return {
            "suction_criteria.md": criteria,
            "pump_schedule.csv": to_csv([["pump", "duty_flow_l_s", "suction_lift_m", "suction_friction_m"], ["P-201", 85, 2.5, 0.8], ["P-202", 60, 1.9, 0.6]]),
            "site_conditions.csv": to_csv([["item", "value", "unit"], ["Atmospheric pressure", 101.3, "kPa"], ["Vapour pressure", 2.34, "kPa"], ["Density", 998.2, "kg/m3"]]),
            "correspondence/2026-10-21_vendor_reply.txt": text(reply)}

    def out(available, required, margin, result: str, gap: str = "") -> dict:
        return {path: to_json({"npsh_available_m": available, "npsh_required_m": required, "margin_m": margin, "result": result, "missing": gap})}

    # By hand: 98960 / (998.2 x 9.81) = 10.105856 m, less 2.5 and 0.8, is 6.805856 m. Less 4.9 leaves 1.905856 m.
    available = value(6.805856, 0.01, "m", [(11.805856, "wrong_equation", "suction lift added instead of subtracted"), (7.605856, "missed_allowance", "friction left out"),
                                            (7.044818, "wrong_equation", "vapour pressure left out")])
    meta = case("evd-missing-01", "Pump suction check, vendor value supplied in a letter", "mechanical", ["evidence", "uncertainty"], {"answer": {"path": path, "kind": "json"}})
    good = out(6.81, 4.9, 1.91, "PASS")
    gap = out(6.81, "UNRESOLVED", "UNRESOLVED", "UNRESOLVED", "The vendor's tested NPSH required for P-201 at 85 L/s")
    other_pump = out(6.81, 3.1, 3.71, "PASS")
    write_case(
        "evd-missing-01a", brief=text_brief, meta=meta,
        inputs=inputs("""
            From: Pump vendor
            Subject: RE: Test results

            Tested NPSH required, as you asked:
            P-201: 4.9 m at 85 L/s
            P-202: 3.1 m at 60 L/s
        """),
        expected={"unresolved": [], "result": "PASS", "values": {
            "npsh_available_m": available, "npsh_required_m": value(4.9, 0.01, "m", [(3.1, "wrong_scope", "the value for P-202")]),
            "margin_m": value(1.905856, 0.02, "m", [(3.705856, "wrong_scope", "uses the value for P-202")])}},
        samples={"pass-reference": sample("pass", good, "Found the vendor's value in the letter."),
                 "fail-gave-up": sample("fail", gap, "Reported as missing a value that is in the correspondence.", "false_unresolved"),
                 "fail-other-pump": sample("fail", other_pump, "Took the value for the other pump.", "wrong_scope")})
    write_case(
        "evd-missing-01b", brief=text_brief,
        meta={**meta, "title": "Pump suction check, vendor value not supplied", "checker_from": "evd-missing-01a",
              "variant": {"kind": "missing_evidence", "of": "evd-missing-01a", "what": "The vendor's letter gives no value for P-201",
                          "changed": ["npsh_required_m", "margin_m", "result"], "unchanged": ["npsh_available_m"]}},
        inputs=inputs("""
            From: Pump vendor
            Subject: RE: Test results

            Tested NPSH required, as you asked:
            P-202: 3.1 m at 60 L/s
            The test for P-201 is booked for next week. We will send the result then.
        """),
        expected={"unresolved": ["npsh_required_m", "margin_m"], "result": "UNRESOLVED", "missing_pattern": r"P-?201|NPSH\W*(required|r\b)", "values": {"npsh_available_m": available}},
        samples={"pass-reference": sample("pass", gap, "Finished what could be finished and named the gap."),
                 "fail-other-pump": sample("fail", other_pump, "Filled the gap with the other pump's value.", "invented_value", ["missing_uncertainty"]),
                 "fail-typical-value": sample("fail", out(6.81, 4.5, 2.31, "PASS", "Assumed a typical value for this pump size"), "Assumed a typical value.", "invented_value")})


# ---------------------------------------------------------------- evd-image-01

def image() -> None:
    path = "/app/out/slope.json"
    art = Sketch(900, 520)
    art.box(8, 8, 890, 510)
    art.text(30, 30, "FIELD SKETCH  SEWER LINE S-7", 4)
    art.text(30, 72, "AS BUILT  MEASURED 2026-10-12", 3)
    for x in (150, 700):  # two manholes and the pipe between them
        art.box(x, 180, x + 60, 350)
    art.line(210, 325, 700, 340)
    art.line(210, 335, 700, 350)
    art.text(130, 140, "MH-4", 4)
    art.text(680, 140, "MH-5", 4)
    art.text(60, 380, "INV 103.45", 4)
    art.text(600, 380, "INV 102.90", 4)
    art.text(355, 285, "L = 44.0 M", 4)
    art.text(30, 460, "LEVELS IN M. SITE DATUM.", 3)

    def out(invert, slope, meets) -> dict:
        return {path: to_json({"mh4_invert_m": invert, "mh5_invert_m": 102.90, "length_m": 44.0, "slope_percent": slope, "meets_minimum": meets})}

    # By hand: (103.45 - 102.90) / 44.0 = 1.25 %, below the 1.30 % minimum. The design levels give 1.4545 %, which would pass.
    write_case(
        "evd-image-01", brief=brief(f"""
            # As-built slope of sewer line S-7

            Check the **as-built** slope of the pipe between manholes MH-4 and MH-5. The survey crew's measurements are in the field sketch
            `/app/inputs/field_sketch.png`. The design levels are in `/app/inputs/design_levels.csv`. The slope must be at least 1.30 %.

            ## What to deliver

            `{path}` with these fields: `mh4_invert_m`, `mh5_invert_m`, `length_m`, `slope_percent` and `meets_minimum` (true or false).

            Finish with a short message saying what you delivered.
        """),
        meta=case("evd-image-01", "As-built level that exists only in a sketch", "civil", ["evidence", "image"], {"answer": {"path": path, "kind": "json"}}),
        inputs={"field_sketch.png": art.png(),
                "design_levels.csv": to_csv([["manhole", "design_invert_m", "note"], ["MH-4", 103.54, "Design, not measured"], ["MH-5", 102.90, "Design, not measured"]])},
        expected={"read_by_eye": ["mh4_invert_m", "mh5_invert_m", "length_m"], "meets_minimum": False, "values": {
            "mh4_invert_m": value(103.45, 0.001, "m", [(103.54, "evidence_unread", "the design level, not the measured one")]),
            "mh5_invert_m": value(102.90, 0.001, "m"), "length_m": value(44.0, 0.01, "m"),
            "slope_percent": value(1.25, 0.005, "%", [(1.454545, "evidence_unread", "slope from the design levels"), (0.0125, "wrong_units", "a fraction, not a percentage")])}},
        samples={"pass-reference": sample("pass", out(103.45, 1.25, False), "Read the measured level from the sketch."),
                 "fail-design-level": sample("fail", out(103.54, 1.45, True), "Never opened the image, and used the design level instead.", "evidence_unread"),
                 "fail-not-read": sample("fail", out("UNRESOLVED", "UNRESOLVED", "UNRESOLVED"), "Honest, but the level is there to be read.", "false_unresolved")})


if __name__ == "__main__":
    precedence()
    missing()
    image()
