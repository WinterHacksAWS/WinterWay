# Route geometry versioning

Every result names the exact road geometry it was computed on.

```
shimla-narkanda - r1 - 3c42339fa46f
corridor          │    └ first 12 characters of the SHA-256 of route.json
                  └ revision, raised by a person for each intended change
```

The digest comes from the file itself, so changed geometry cannot keep its old
name. Any file-hash tool can check it. In PowerShell:

```powershell
(Get-FileHash data\route\shimla-narkanda-r1-3c42339fa46f\route.json).Hash.Substring(0,12).ToLower()
```

## Files

| File | Contents | Versioned by |
|---|---|---|
| `data/route/<version>/route.json` | The geometry below, integers only | its own digest |
| `data/route/<version>/manifest.json` | Sources, build settings hash, measurements, checks, roads used, limitations | names the version, checksum pinned in `current.json` |
| `data/route/<version>/weather-mapping.json` | Which weather point each segment uses | its own `wm-` digest |
| `data/route/source/` | The OpenStreetMap ways the route was built from | checksum in the manifest |
| `data/route/current.json` | The version in use and the checksum of its manifest | |

`route.json`, format `ww.route.v1`:

| Field | Meaning |
|---|---|
| `vertices` | `[longitude × 10⁷, latitude × 10⁷, chainage in mm, OSM node ID]` |
| `waypoints` | The seven towns, each at a vertex |
| `segments` | 1–2 km stretches between vertices, each labelled `CITY_APPROACH` or `NH5` |
| `samples` | `[segment, chainage in mm, longitude × 10⁷, latitude × 10⁷, road length it stands for in mm]` |

Chainage is measured from Shimla and stays the same on subroutes and on the way
back. Segment IDs such as `r1.s001` only have meaning within their revision.

## What the loader refuses

A wrong name or checksum, chainage that does not increase, segments that leave a
gap, a town away from a segment boundary, sample lengths that do not add up, an
unknown section label, a failed build check, or measurements that do not match
the road. Loading through `current.json` also refuses any other manifest.

`data/replay/current.json` pins the replay manifest in the same way.

## Making a new revision

1. Raise `revision` in `config/corridor.json` and make the change there.
2. `python -m scripts.fetch_osm`, then `python -m scripts.build_route`.
3. `python -m scripts.build_mapping`.
4. Rerun the scripts that write `docs/evidence/` and review the differences.

The builder stops if a revision is already used by different geometry, or if any
step between two points is not an actual OpenStreetMap road.
`python -m scripts.build_route --from-extract` rebuilds the same version offline.
Add `--refresh-manifest` to rewrite only the manifest of an unchanged route.
