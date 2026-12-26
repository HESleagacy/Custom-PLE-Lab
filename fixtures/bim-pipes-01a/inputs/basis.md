# Plant hall P-2, basis of routing

`services.csv` gives the start and end of each service in metres, in the project coordinates of the model. The floor is at z = 0.

1. Every run is parallel to the x, y or z axis. The first run begins at the start point, each run begins where the one before it ends, and the last one ends at the
   end point.
2. Clearances are measured between boxes. The box of a run is its centreline, extended by half the insulated diameter in every direction, ends included. The objects in
   the model are boxes already. The clearance between two boxes is the largest of the gaps between them along x, along y and along z.
3. Keep at least 100 mm from walls, columns, beams and ducts, and at least 150 mm from cable trays.
4. No run passes above a cable tray. Where the box of a run overlaps a tray in plan, the run is below the tray.
5. Keep at least 75 mm between runs of different services.
6. No run enters an access zone. The zones are the objects named `Access zone`. Touching the face of a zone is allowed.
7. The box of a run is at least 2.5 m above the floor and stays below 4.6 m. A run may be lower than 2.5 m if both of its ends are within 0.6 m in plan of the start of its
   service, or both are within 0.6 m in plan of its end.
8. Every run is at least as long as `least_run_m` in the services list.
9. The fire wall W-5 is modelled in pieces around its three prepared openings. No other openings can be made.
10. The cost of a service is its length times the price per metre, plus the price of its bends. Every change of direction is one bend.
