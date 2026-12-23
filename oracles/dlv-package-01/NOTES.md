# dlv-package-01: four files that have to change together

**Why it is realistic.** A reissue touches a schedule, a drawing, a register and a transmittal. The bulletin also mentions a mark that does
not change, which is easy to list as changed.

**Plausible wrong output.** An archive whose schedule is updated and whose drawing still shows the old lintel at L3. Each file looks right
on its own.

**How the checker tells wrong from valid.** It opens the delivered archive, not the working folder, and reads each file inside. In the
drawing it looks for each mark and its size on the named layer. Position, text height, one or two lines and `150 x 90 x 10` with spaces
make no difference.

- `stale_value`: a file still at revision 1. `wrong_path`: the files are inside a folder in the archive.
- `missing_item`: a file or mark left out. `out_of_scope_content`: something extra was packed. `wrong_value`: L4 listed as changed.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `stale_value` | Build all files from one table, then build the archive last |
| `wrong_path`, `missing_item`, `out_of_scope_content` | Reopen the archive and compare its list of files with the brief |
| `wrong_value` in the transmittal | Work out the changed marks by comparing the two revisions, not from the bulletin's wording |

**Versions.** 1: first issue.
