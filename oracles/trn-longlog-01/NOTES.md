# trn-longlog-01: the answer is in the part nobody saw

**Why it is realistic.** Logs and schedules are longer than a tool reply can carry. The kit cuts a reply over 100 KB and keeps its start and
end. This log is 180 KB, and the entry that matters is in the middle.

**Plausible wrong output.** 388 N.m, from an earlier pass near the start of the log, or 421 N.m, which is flange F-171 near the end. The count
of `RETORQUE` entries comes out as 3, the number visible in a cut reply, instead of 7.

**How the checker tells wrong from valid.** Those exact wrong values can only come from the visible parts, so they are reported as
`evidence_unread`. How the log was searched does not matter.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `evidence_unread` | Check a file's size before printing it, search instead of reading it all, and act on the `truncated` flag |

**Versions.** 1: first issue.
