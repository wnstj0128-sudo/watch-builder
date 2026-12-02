# Compatibility engine

Evaluators live in `backend/app/compatibility/` by part category. Strap and bracelet rules inspect lug width, spring-bar diameter, end type, and case-clearance knowledge. Spring bars compare width and diameter. Bezel, insert, and crystal evaluators use the relevant nullable dimensions.

Each rule emits:

- stable rule identifier and user-facing label;
- `passed`, `failed`, or `unknown`;
- expected and actual values where available;
- a short explanation suitable for Part Detail.

A failed dimensional rule yields `INCOMPATIBLE`. Complete passing specifications can yield `SPEC_MATCH`; partial knowledge can yield `LIKELY`; no useful evidence yields `UNVERIFIED`. The rule engine cannot emit `VERIFIED`, regardless of score. `VERIFIED` requires a manufacturer or manual-review method, a non-empty evidence source, and a verification timestamp through the domain validation functions.

Scores communicate evidence completeness and fit confidence but do not define verification status. Rule outputs are stored with the compatibility record so the mobile app can answer “why does this fit?” without recreating backend logic.

