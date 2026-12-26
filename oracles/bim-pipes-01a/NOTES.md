# bim-pipes-01: five services share three openings

**Why it is realistic.** Services coordination is done in a 3D model, and what settles a layout is rarely the open floor. It is the few places everything has to
pass: here a fire wall with three prepared openings, under a duct and a cable tray. This is the IFC version that `mec-route-01` left for later.

**What makes it hard.** The model has to be read with its placements, because the building does not stand at the origin. New elements have to be created, which is what
AI does worst in a 3D model according to BIM-Edit (best full solve rate 3.4 %). And the best way for one pipe blocks another: only a few of the 120 orders of routing lead to the
cheapest set, and more than half lead nowhere if nothing is moved again.

| Case | What changes from a | Results that must change |
|---|---|---|
| a | base case | |
| c | the second opening is 1.2 m further south | every route through it, and both costs |

A route from a that uses the second opening runs through the wall in c.

**Plausible wrong output.** Each service takes its own best way and two of them share a space. Or the routes are right and lie 45 m away from the hall, because the
position of the building was left out.

**How the checker tells wrong from valid.** It reads the delivered model and measures it. The order and direction in which the runs are drawn, the unit of the file and
splitting a straight run do not matter. Clearances are gaps between boxes, as the rules say, so they are exact; 1 mm is allowed for rounding.
A route that does not lead from start to end gets no credit for its clearances, or pipes drawn in empty space would pass them all.

**Scoring.** Each service is one item. It earns the design credit only if its route and its figures are right, and the credit is that of the five services
together, with a service that breaks a rule counted at its plain cost. The best sets come from a search over all 120 orders in which services were taken out and put back
until nothing got cheaper. Three searches from different starts agree to 0.04 % (a: 28,419.80 every time). They are the best known, not proven. The plain
set is the dearest legal one that routing one after another gave.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `disconnected_route` | Read placements with an IFC library, and compare the ends of the exported runs with the given points |
| `clash` | Reopen the exported file and measure every pair of boxes before finishing |
| `false_verification` | Take the figures in the summary from the exported model |
| `suboptimal_choice` (advisory) | After a legal draft is saved, reroute in other orders with a script |

**Versions.** 1: first issue.
