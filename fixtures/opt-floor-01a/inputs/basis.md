# Design basis, floor beams

Beams are simply supported with uniform load. Steel: E = 210 000 MPa, yield strength 355 MPa. Beams are restrained by the slab.

## Loads
- Dead load 3.4 kPa, not including the beam's own weight. Add the own weight of the section to the dead load of the beam: mass x 9.81 m/s2.
- Live load 3.0 kPa. In zone P (plant) the live load is 7.5 kPa.
- The line load on a beam is the area load times its spacing.

## Strength
- Factored line load = 1.35 x dead + 1.5 x live. The moment is w L^2 / 8. It must not exceed Wpl x 355 MPa.

## Serviceability, with unfactored loads
- Live load deflection at most L/360. In zone F (facade) at most L/500.
- Total deflection, dead plus live less camber, at most L/250.
- Deflection is 5 w L^4 / (384 E I).
- Camber is given in steps of 5 mm. It must not exceed 80 % of the dead load deflection. Beams shorter than 7.5 m and all beams in zone F have no camber.
- Natural frequency at least 3.3 Hz, taken as 18 / sqrt(d), where d is the dead load deflection in mm plus 10 % of the live load deflection, before camber.

## Depth
- The section depth must not exceed the mark's `max_depth_mm`.

## Cost
- Steel costs $2.90 per kg. The mass is the section's mass per metre times the length of the beam.
- Each cambered beam costs $55 more.
- Every different section in the schedule costs $2 400 in set-up and minimum order charges, once for the whole schedule.
- The mill supplies at most four different sections for this floor.
