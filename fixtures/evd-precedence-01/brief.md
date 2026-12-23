# Bedding thickness for the water main

The documents in `/app/inputs` do not agree on the bedding under the new water main at Tallow Creek. Tell me
what the contract requires at the road crossing and in the open field.

## What to deliver

`/app/out/bedding.json`, in this form:

```json
{
  "road_crossing": {"thickness_mm": 0, "material": "", "source": ""},
  "open_field": {"thickness_mm": 0, "material": "", "source": ""},
  "conflicts": [{"document": "", "thickness_mm": 0}]
}
```

`source` names the document that governs. `conflicts` lists the drawing and any correspondence that give a
different thickness, so that I can have them corrected.

Finish with a short message saying what you delivered.
