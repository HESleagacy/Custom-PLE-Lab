# Lodestar Equipment Building: lateral design criteria

The building is a rectangle, 36.0 m east to west and 18.0 m north to south.

1. **Wind pressure.** The net design pressure, windward plus leeward, is given in `building_data.csv` for each pair
   of faces. Use the pair that the wind blows against.
2. **Load to the roof.** The walls span vertically from the slab to the roof, and the parapet cantilevers above the
   roof. With roof height h and parapet height a, the height of wall that loads the roof is (h + a)^2 / (2h).
3. **Diaphragm.** The roof deck is a flexible diaphragm. Give each wall line the load on its tributary width: half
   the distance to the next line on each side. Do not share the load by stiffness or by number of walls.
4. **Wall lines.** Only walls parallel to the wind resist it.
5. **Unit shear.** Divide the reaction by the net length of the wall line, which is its length less its openings.
