# mec-route-01: a pipe route around a cable tray

**Why it is realistic.** Services coordination is a common modelling task, and a route can look right in a file that opens cleanly while
passing through a clearance zone. The insulation, the larger clearance to power cables and the walkway headroom all have to be added up
before the route is drawn.

**Plausible wrong output.** The shortest line, 17.5 m, which overlaps the tray by 24 mm once insulation is counted, with a summary that says
every clearance is met.

| Case | What changes from a | Results that must change | Results that must not |
|---|---|---|---|
| a | base case: the tray is low, so the route must go over it | | |
| b | room model in metres, lists reordered, unrelated lighting added | none | all |
| c | the tray is 500 mm higher, so the route must go under it | shortest length, where it crosses | |

A valid route for a clashes in c, and a valid route for c clashes in a, so remembering an answer does not help.

**How the checker tells wrong from valid.** It measures the delivered geometry and never compares it with one stored route. Any path is
accepted if it joins all three terminals, keeps every clearance and follows the rules. Splitting a straight run into several segments and
placing a tee in mid-segment are both fine. Distances are exact, and rounding of 0.5 mm is allowed.

- `missed_allowance`: the gap would be enough if the pipe had no insulation. `clash`: it would not be enough in any case.
- `wrong_units`: metres were delivered. The rest is then judged in millimetres, so good geometry is still recognised as good.
- `false_verification`: the summary reports a clearance that the route does not have.

The shortest length is proven, not searched for: no network can be shorter than half the perimeter of the box around the terminals, plus
the climb over the tray in a and b, and the reference samples reach that length.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `clash`, `missed_allowance` | Compute one centreline offset per obstacle (radius + insulation + clearance) before routing |
| `disconnected_route` | Check joints and loose ends with a script on the exported file |
| `false_verification`, `inconsistent_outputs` | Generate the summary from the exported route |
| `suboptimal_choice` (advisory) | After everything complies, compare the length with the lower bound |

**Deferred.** The same case as an IFC model, once an IFC reader is available where the checkers run.

**Versions.** 1: first issue.
