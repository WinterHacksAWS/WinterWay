# Proposed text for `CLAUDE.md` section 8, for the owner to approve

Written on 20 December 2026 on the branch `ww/any-route` (task AP-01 of `docs/ANY_ROUTE_PLAN.md`).
`CLAUDE.md` is not edited by the coding LLM. If the owner approves, replace section 8 with the text below.

---

## 8. Current project status

Antigravity-generated implementation is not to be preserved or integrated.

Status on 20 December 2026 (`de0fdc8`):
- The site is live on AWS in `ap-southeast-2`: the API (stack `winterway`), the website on a Lambda function URL
  (stack `winterway-web`, decision E4) and the forecast schedule every 3 hours. Proof: `docs/evidence/aws-deploy-2026-12-20.md`.
- The public release gate is open (E5). Every exposure grade is still UNKNOWN (D1), and every result shows the
  exposure notice first.
- M1 is done and tested. M3 is closed under owner exception E3, not as compliant with the PRD. R05, R06, R09, R14, R16
  and real tier distances are deferred. Historical replay is not in the product.
- The live website still serves the build of `4fa0345`, before the Daylight design. Redeploying it needs the AWS account holder.
- The fog camera (`frontend/fog-camera/`) is the website's second page: an experimental addition outside the PRD. It never affects trip results.
- Trips between any two places in Himachal Pradesh (E6) are built on the branch `ww/any-route`, following
  `docs/ANY_ROUTE_PRD.md` and `docs/ANY_ROUTE_PLAN.md`. Nothing goes into `main` or onto AWS before the current
  version is submitted and the owner says so. Its gate `any_route_public` is closed.

Read `docs/NEXT_STEPS.md` for the current plan (for E6 work, `docs/ANY_ROUTE_PLAN.md`), `docs/CHECKS_AND_AUDITS.md`
for the checks, `docs/decisions.md` for the owner's decisions and `docs/evidence/audit-findings.md` for open findings.
No real segment may be classified until the owner approves numeric exposure thresholds.

The user wants practical, step-by-step execution guidance and simple explanations of what has been built.
