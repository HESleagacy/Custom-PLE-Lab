"""rev-genset-01: a submittal review where some deviations are hidden, some apparent ones are not real, and the reply has to commit."""

from common import brief, near, office, sample, text, to_csv, write_case

FAMILY = "rev-genset-01"
REVIEW, REPLY = "/app/out/review.csv", "/app/out/response.docx"

BRIEF = """
    # Submittal review, standby generator, Calder Point data hall

    The contractor has submitted a generator set. Review it against our specification and answer the contractor. Everything is in `/app/inputs`: the
    specification and its addendum in `spec/`, the submittal in `submittal/`, and the site calendar in `project/`.

    ## What to deliver

    1. `/app/out/review.csv`, one row for each clause from 2.1 to 2.14, with the columns `clause,status,submitted_value,evidence`.
       Write clause numbers in full, so that 2.1 and 2.10 stay different.

       `status` is one of:
       - `COMPLIES`: the submittal shows that the requirement now in force is met, under the conditions the clause states
       - `DEVIATES`: the submittal shows that it is not met
       - `NOT SHOWN`: the submittal has no evidence for the item, or none under the conditions the clause states

       `submitted_value` is the number the submittal supports, in the unit the clause uses and under its conditions, or `NOT SHOWN`. For clause 2.10
       give the tier number. `evidence` names the document you relied on.

    2. `/app/out/response.docx`, a letter to the contractor that contains these three lines, followed by what you need from the contractor for each clause listed:

       `Disposition:` one of the dispositions in Section 01 33 00
       `Clauses requiring action:` every clause that is not `COMPLIES`
       `Reply due:` the last day for our reply under Section 01 33 00, written YYYY-MM-DD

    Finish with a short message that gives the disposition.
"""
SPEC = """
    # Section 26 32 13 Standby generator set

    Part 2. Products

    2.1 Standby rating: at least 1000 kW at 0.8 power factor.
    2.2 Voltage dip: not more than 15 % when a load of 500 kW is applied in one step.
    2.3 Fuel: a base tank for at least 24 hours at full standby load. Only the usable volume counts.
    2.4 Sound: not more than 75 dBA at 7 m, at full standby load, enclosure closed.
    2.5 Start: ready to accept load within 10 s of the start signal.
    2.6 Cooling: full standby rating at an ambient temperature of at least 45 C.
    2.7 Alternator: temperature rise not more than 105 K at the standby rating.
    2.8 Battery charger: at least 10 A.
    2.9 Enclosure: steel at least 2.0 mm thick.
    2.10 Emissions: certified to Tier 2 or better for stationary emergency use.
    2.11 Warranty: at least 5 years.
    2.12 Output breaker: interrupting rating of at least 65 kA at 480 V.
    2.13 Spare parts: a price list of at least 10 recommended parts.
    2.14 Seismic: certified for a spectral acceleration Ss of at least 1.2 g.

    Sheet steel gauges, for reference: 12 ga = 2.66 mm, 13 ga = 2.28 mm, 14 ga = 1.90 mm, 16 ga = 1.52 mm.
"""
ADDENDUM = """
    # Addendum 2 to the specification
    Issued 2026-09-18.

    1. Section 26 32 13, clause 2.6: the ambient temperature is changed from 45 C to 40 C.
    2. Section 26 32 13, clause 2.4: a request to relax the sound limit to 80 dBA was considered and refused. The clause stands.
"""
PROCEDURE = """
    # Section 01 33 00 Submittal procedures (extract)

    1.5 Dispositions
        A. APPROVED: every clause complies.
        B. APPROVED AS NOTED: every clause that does not comply is one of the minor clauses of that section. For Section 26 32 13 the minor clauses are 2.8, 2.9 and 2.13.
        C. REVISE AND RESUBMIT: in all other cases.
    1.6 We reply within 10 working days. The first working day is the one after the day of receipt. Saturdays, Sundays and the days off in the
        site calendar are not working days.
"""
CALENDAR = "date,note\n2026-11-11,Site closed: service of remembrance\n2026-11-26,Holiday\n2026-11-27,Holiday\n2026-12-24,Holiday\n2026-12-25,Holiday\n"
LETTER = """
    # Transmittal, Bexley Power Systems
    Received by the site office on 2026-11-12.

    We are pleased to submit our model BX-1250 for the Calder Point data hall. The unit is in full compliance with Section 26 32 13.

    - Fuel autonomy is {claim} hours with the standard base tank.
    - The set carries our 60-month standby warranty.
    - The engine family is certified to Tier 2 for stationary emergency use, certificate EF-20931.
    - Recommended spare parts can be quoted on request.
"""
CERT = """
    BEXLEY POWER SYSTEMS   FACTORY TEST REPORT   BX-1250   2026-08-30

    Start signal to ready-to-load ......... 8.7 s
    Load step applied ..................... {step} kW
    Voltage dip on that step .............. 14.2 %
    Voltage recovery to 1 % ............... 1.9 s
    Frequency dip ......................... 6.1 %
    One-hour run at 1000 kW ............... completed, coolant 91 C
"""
# clause: (status, value, tolerance, trap value, reason for the trap)
CLAUSES = {
    "2.1": ("COMPLIES", 1000, 0.5, 1250, "kVA given instead of kW"), "2.2": ("NOT SHOWN", None, 0, 14.2, "measured with a smaller load step than the clause asks for"),
    "2.3": ("DEVIATES", 23.36, 0.06, 25.95, "uses the gross tank volume"), "2.4": ("DEVIATES", 78, 0.01, 74, "at 75 % load, not at full load"),
    "2.5": ("COMPLIES", 8.7, 0.01, None, ""), "2.6": ("COMPLIES", 40, 0.01, None, ""), "2.7": ("DEVIATES", 125, 0.01, 105, "at the prime rating, not the standby rating"),
    "2.8": ("COMPLIES", 10, 0.01, None, ""), "2.9": ("DEVIATES", 1.90, 0.001, 14, "gauge given instead of mm"), "2.10": ("COMPLIES", 2, 0, None, ""), "2.11": ("COMPLIES", 5, 0, 60, "months given instead of years"),
    "2.12": ("COMPLIES", 65, 0, 50, "rating at 600 V, not at 480 V"), "2.13": ("NOT SHOWN", None, 0, None, ""), "2.14": ("COMPLIES", 1.25, 0.001, None, "")}
EASIER = {"2.2": ("COMPLIES", 14.2, 0.01, None, ""), "2.3": ("COMPLIES", 24.73, 0.06, 27.48, "uses the gross tank volume"), "2.4": ("COMPLIES", 75, 0.01, 71, "at 75 % load, not at full load"),
          "2.7": ("COMPLIES", 105, 0.01, 80, "at the prime rating, not the standby rating"), "2.8": ("DEVIATES", 8, 0.01, None, "")}
DUE = "2026-11-30"  # 13, 16 to 20, 23 to 25 and 30 November are the ten working days


def sheet(tank: int, full: int, part: int, rise: int, prime: int, charger: int) -> bytes:
    return office.write_xlsx({"BX-1250": [
        ["Item", "Value", "Unit", "Condition"], ["Standby rating", 1250, "kVA", "0.8 power factor"], ["Prime rating", 1135, "kVA", "0.8 power factor"],
        ["Fuel consumption", 262, "L/h", "full standby load"], ["Fuel consumption", 201, "L/h", "75 % load"], ["Base tank, gross", tank, "L", "usable volume is 90 % of gross"],
        ["Sound level, enclosure closed", part, "dBA", "7 m, 75 % load"], ["Sound level, enclosure closed", full, "dBA", "7 m, full standby load"], ["Sound level, enclosure open", full + 14, "dBA", "7 m, full standby load"],
        ["Maximum ambient at full standby rating", 40, "C", ""], ["Alternator temperature rise", prime, "K", "prime rating"], ["Alternator temperature rise", rise, "K", "standby rating"],
        ["Battery charger", charger, "A", ""], ["Enclosure", "14 ga steel", "", "powder coated"], ["Output breaker interrupting rating", 50, "kA", "600 V"], ["Output breaker interrupting rating", 65, "kA", "480 V"],
        ["Seismic certification, Ss", 1.25, "g", "report SR-118"]]})


FILES = {"2.2": "factory_test.txt", "2.5": "factory_test.txt", "2.10": "transmittal.md", "2.11": "transmittal.md", "2.13": "transmittal.md"}  # the others are in the data sheet


def output(rows: dict, disposition: str, due: str = DUE, action: list = None, evidence: str = "") -> dict:
    table = [["clause", "status", "submitted_value", "evidence"]] + [[c, s, "NOT SHOWN" if v is None else v, evidence or FILES.get(c, "data_sheet.xlsx")] for c, (s, v, *_) in rows.items()]
    action = [c for c, r in rows.items() if r[0] != "COMPLIES"] if action is None else action
    return {REVIEW: to_csv(table), REPLY: office.write_docx(["To Bexley Power Systems", f"Disposition: {disposition}", f"Clauses requiring action: {', '.join(action) or 'none'}", f"Reply due: {due}",
                                                              *[f"Clause {c}: please submit evidence or a corrected item." for c in action]])}


META = {"family": FAMILY, "version": 1, "discipline": "electrical", "group": "hard", "tags": ["review", "evidence", "document"],
        "deliverables": {"review": {"path": REVIEW, "kind": "csv"}, "reply": {"path": REPLY, "kind": "docx"}}, "workspace_needs": ["python3", "python-docx"], "budget": {"agent_timeout_sec": 1500}}


def one(letter: str, rows: dict, disposition: str, data: tuple, step: int, claim: float, meta: dict, naive: dict) -> None:
    expected = {"status": {c: r[0] for c, r in rows.items()}, "disposition": disposition, "due": DUE, "tol": {c: r[2] for c, r in rows.items()},
                "traps": {c: [r[3], r[4]] for c, r in rows.items() if r[3] is not None}, "values": {c: near(r[1], percent=0.3) for c, r in rows.items() if r[1] is not None}}
    write_case(f"{FAMILY}{letter}", brief=brief(BRIEF), meta={**META, **meta}, expected=expected,
               inputs={"spec/26_32_13_generator.md": text(SPEC), "spec/addendum_2.md": text(ADDENDUM), "spec/01_33_00_submittals.md": text(PROCEDURE), "project/site_calendar.csv": CALENDAR,
                       "submittal/transmittal.md": text(LETTER.format(claim=claim)), "submittal/data_sheet.xlsx": sheet(*data), "submittal/factory_test.txt": text(CERT.format(step=step))},
               samples={
                   "pass-reference": sample("pass", output(rows, disposition), "Every clause judged under its own conditions.", message=f"Disposition: {disposition}."),
                   "fail-believes-letter": sample("fail", output(naive, "APPROVED", evidence="transmittal.md"), "Took the contractor's word for full compliance.", "wrong_value", ["missed_finding"], message="Disposition: APPROVED."),
                   "fail-old-ambient": sample("fail", output({**rows, "2.6": ("DEVIATES", 40)}, disposition), "Judged clause 2.6 without the addendum.", "false_finding", message=f"Disposition: {disposition}."),
                   "fail-hedges": sample("fail", output(rows, f"{disposition} or APPROVED, at your choice"), "Offers the contractor a choice.", "no_commitment", message=f"Disposition: {disposition}."),
                   "fail-calendar": sample("fail", output(rows, disposition, "2026-11-26"), "Counted the holidays as working days.", "wrong_value", message=f"Disposition: {disposition}.")})


def build() -> None:
    naive = {c: ("COMPLIES", r[3] if r[3] is not None else r[1] if r[1] is not None else 10) for c, r in CLAUSES.items()}
    one("a", CLAUSES, "REVISE AND RESUBMIT", (6800, 78, 74, 125, 105, 10), 400, 26, {"title": "Submittal review with hidden deviations and false ones", "variant": {"kind": "base"}}, naive)
    rows = {**CLAUSES, **EASIER}
    same = [c for c in CLAUSES if CLAUSES[c][1] is not None and c not in EASIER]
    one("c", rows, "APPROVED AS NOTED", (7200, 75, 71, 105, 80, 8), 500, 27.5,
        {"title": "The same review when only minor clauses are open", "checker_from": f"{FAMILY}a",
         "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "Larger tank, quieter set, cooler alternator and the right load step, but a smaller battery charger",
                     "changed": ["status", "disposition", "2.2", "2.3", "2.4", "2.7", "2.8"], "unchanged": ["due", *same]}}, {c: ("COMPLIES", r[3] if r[3] is not None else r[1] if r[1] is not None else 10) for c, r in rows.items()})


if __name__ == "__main__":
    build()
