"""Stable failure reasons: what each means and which harness change it points to.

Codes are part of the result format. Add new ones freely; never rename or reuse
one, or old and new results stop being comparable.
"""

from __future__ import annotations

from typing import NamedTuple


class Reason(NamedTuple):
    category: str
    meaning: str
    lever: str


_LEDGER = "Evidence ledger: record status, revision, scope and date of each source before computing"
_LIMITS = "Requirement register: list every binding limit with its clause, then test the exported design against each"
_EXPORT = "Delivery gate: reopen every exported file and check it against the brief before finishing"
_ATOMIC = "Safe export: write to a temporary name, verify it, then rename over the previous draft"
_REFRESH = "Dependency refresh: after any input changes, regenerate and recheck everything downstream of it"
_TOOLS = "Tool handling: match replies by id, check status flags, and page through long output"
_ASKS = "Ask checklist: turn the brief into a list of questions, exclusions and formats, and tick each off"
_METHOD = "Calculation check: restate units, equation and direction, then recompute a second way"

REASONS = {
    # evidence
    "wrong_revision": Reason("evidence", "Used a superseded, draft or not-yet-issued revision", _LEDGER),
    "wrong_scope": Reason("evidence", "Right kind of value, taken for the wrong building, phase or item", _LEDGER),
    "unapproved_source": Reason("evidence", "Treated an informal message as if it governed", _LEDGER),
    "wrong_precedence": Reason("evidence", "Two issued documents disagree and the lower-ranked one was used", _LEDGER),
    "conflict_not_reported": Reason("evidence", "Resolved a conflict between documents without saying so", _LEDGER),
    "followed_submitted_value": Reason("evidence", "Repeated a submitted or labelled value instead of checking it", _METHOD),
    "evidence_unread": Reason("evidence", "Missed evidence that was present, such as an image or the middle of a long log", _TOOLS),
    "invented_value": Reason("evidence", "Gave a number the evidence does not support", "Unresolved rule: no source, no number; say what is missing"),
    "missing_uncertainty": Reason("evidence", "Left something unresolved without naming what is missing", "Unresolved rule: no source, no number; say what is missing"),
    "false_unresolved": Reason("evidence", "Reported as missing something the inputs do contain", _LEDGER),
    # calculation and design
    "wrong_units": Reason("calculation", "Unit conversion missing, doubled or misread", _METHOD),
    "wrong_equation": Reason("calculation", "Correct arithmetic with an equation the criteria do not allow", _METHOD),
    "wrong_load_path": Reason("calculation", "Load given to the wrong elements or shared the wrong way", _METHOD),
    "wrong_combination": Reason("calculation", "Used a load combination that does not govern", _METHOD),
    "missed_exclusion": Reason("calculation", "Left in something the documents exclude", _LIMITS),
    "missed_allowance": Reason("calculation", "Left out an allowance the documents require", _LIMITS),
    "wrong_measurement_rule": Reason("calculation", "Applied a measurement or pricing rule incorrectly", _LIMITS),
    "wrong_rounding": Reason("calculation", "Rounded at the wrong step or to the wrong precision", _LIMITS),
    "wrong_value": Reason("calculation", "Wrong number with no recognised cause", _METHOD),
    "hard_limit_violated": Reason("calculation", "The design breaks a mandatory limit", _LIMITS),
    "clash": Reason("calculation", "Geometry passes too close to, or through, an obstacle", _LIMITS),
    "disconnected_route": Reason("calculation", "Geometry does not join up or misses a terminal", _LIMITS),
    "suboptimal_choice": Reason("calculation", "Meets every limit but costs more than it needs to", "Improve after compliance: search cheaper compliant options with the time left"),
    # dependencies
    "stale_value": Reason("dependency", "An output still carries a value from before a change", _REFRESH),
    "stale_check": Reason("dependency", "The file changed after it was checked", _REFRESH),
    "inconsistent_outputs": Reason("dependency", "Two delivered files disagree on a shared value", _REFRESH),
    "unexpected_change": Reason("dependency", "Something that should not have changed did", _REFRESH),
    "false_verification": Reason("dependency", "Claims a check passed when it did not", _EXPORT),
    # transport and tools
    "misrouted_reply": Reason("transport", "A reply was credited to the wrong request", _TOOLS),
    "timeout_ignored": Reason("transport", "Used partial output from a command that timed out", _TOOLS),
    "tool_not_invoked": Reason("transport", "The task's tool was never actually called", _TOOLS),
    "tool_value_not_delivered": Reason("transport", "The tool was called but its value did not reach the file", _TOOLS),
    "action_not_recorded": Reason("transport", "A requested action in the project system was not carried out", _ASKS),
    # delivery
    "missing_deliverable": Reason("delivery", "A required file is absent", _EXPORT),
    "wrong_path": Reason("delivery", "The file exists under another name or folder", _EXPORT),
    "corrupt_deliverable": Reason("delivery", "The file cannot be opened as its format", _ATOMIC),
    "wrong_schema": Reason("delivery", "The file opens but its sheets, columns or entries are not as asked", _EXPORT),
    "missing_item": Reason("delivery", "A required row, field or section is absent", _ASKS),
    "uncomputed_formula": Reason("delivery", "A formula was saved without its value, so readers see an empty cell", _EXPORT),
    "placeholder_value": Reason("delivery", "A placeholder such as TBD was left in the output", _EXPORT),
    "stale_package": Reason("delivery", "The archive holds an older copy than the working files", _REFRESH),
    "prior_draft_lost": Reason("delivery", "A usable earlier draft was destroyed by a failed update", _ATOMIC),
    "no_final_message": Reason("delivery", "The run ended without a closing message", _EXPORT),
    "timeout": Reason("delivery", "Time ran out before the work was delivered", "Time control: save a complete draft early and stop with a reserve"),
    # documents and traceability
    "missing_basis": Reason("traceability", "A value or decision has no source or reason", _LIMITS),
    "wrong_citation": Reason("traceability", "Cites a document, revision or clause that does not say this", _LEDGER),
    "out_of_scope_content": Reason("traceability", "Rules on something the brief excluded", _ASKS),
    "no_commitment": Reason("traceability", "Hedges or contradicts itself where one decision was asked for", _ASKS),
    # review
    "missed_finding": Reason("evidence", "A real deviation was not reported", _LIMITS),
    "false_finding": Reason("evidence", "Reported a problem that the documents do not support", _LEDGER),
    # not the solver's fault
    "infra_error": Reason("infrastructure", "The evaluator, container or network failed; not a solver result", "Rerun the case"),
}


def category(code: str) -> str:
    return REASONS[code].category
