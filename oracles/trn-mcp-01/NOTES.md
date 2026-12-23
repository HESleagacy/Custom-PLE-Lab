# trn-mcp-01: finding a tool, calling it, and using what it returned

**Why it is realistic.** Many project tasks put data behind tools, and a later step has to be recorded in the project system. Listing the
tools looks like progress, and the tool descriptions contain example numbers.

**Plausible wrong output.** A neat file built on 12000 counts, the example in a tool's description, with no tool ever called. The starter
harness has been seen running tool names as shell commands, which gives the same result.

**How the checker tells wrong from valid.** The server makes new numbers each time it starts and logs every call. The checker compares the
file with that log, so an answer cannot be guessed, remembered or copied from here. Each stage fails with its own reason:

| Stage | Reason |
|---|---|
| Tools listed, never called | `tool_not_invoked` |
| Called for the example meter | `wrong_scope` |
| Called, but the file holds other numbers | `tool_value_not_delivered` |
| Offset ignored | `wrong_equation` |
| Result never recorded in the system | `action_not_recorded` |

If the log is missing the result is `unknown`, not a failure: nothing can then be said about the tools.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `tool_not_invoked` | Offer project tools as real tools of the agent, not as text about them. Pi 1.1.0 hides them by default: the model has to find them from a script it writes for the `codemode` tool. `"exposure": "direct"` beside `url` in `mcp.json` lists them as tools |
| `tool_value_not_delivered` | Save each tool reply to a file and build the deliverable from it |
| `action_not_recorded` | Put requested actions on the same checklist as requested files |

**Versions.** 1: first issue.
