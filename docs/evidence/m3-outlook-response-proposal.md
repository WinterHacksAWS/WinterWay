# Proposal: the outlook response (needs owner approval)

**Status: not approved, not in the contract.** D11 left this type out. The
calculation exists and is tested (`backend/domain/outlook.py`); only the shape
sent to the frontend needs your decision. PRD §11.1 asks for "compact hourly
cells, distances and flagged spans", with one expanded trace on focus.

The request type `OutlookRequest` is already approved.

## Proposed `OutlookResponse`

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `engine_version`, `context_id`, `mode` | as in `AssessResponse` | |
| `date_local` | `LocalDate` | the day asked for |
| `route_length_m` | `Metres` | |
| `cells` | array, one per source hour available on that day | |
| `cells[].time_utc` | `UtcInstant` | the source hour, never rounded |
| `cells[].distances` | `TierDistances` | kilometres per tier; adds up to the route length |
| `cells[].flagged` | array of `TierRange` | neighbouring segments sharing a tier above LOW |
| `focus` | `Trace` or null | only when a segment and hour were asked for |
| `source_limitations` | array of strings | |

An outlook shows exposure only. It has no access fields, so it can never be read
as saying the road is open.

## Choices for you

1. Approve this shape, or change it.
2. `focus`: a `Trace` needs a `leg` and `direction`, which an outlook does not
   have. Either allow them to be null in a separate `OutlookTrace` type
   (recommended), or pretend a direction (not recommended).
