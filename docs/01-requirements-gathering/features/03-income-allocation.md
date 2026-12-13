# Income to commitment mapping

**BR-03 · First release · Frozen planning baseline v0.6**

[Feature index](README.md) · [Business requirements](../BRD.md#business-requirements)

## Business outcome

Show which inflows cover specific bills and quantify how much money is still needed by each due date.

## Requirements

- An assignment reserves eligible funds without creating an inflow. Show the amount unallocated for each bill separately from any actual liquidity shortfall. Proposed priority is earliest due date, with a user override and a stable order for tied dates. Count a family pledge backed by existing designated group cash once.
- Allow users to assign one or more income streams to an obligation and show covered and uncovered amounts for each occurrence.
- Use available amounts and dates, allow partial allocations, and prevent commitments from drawing more than the same available funds.
- Flag late or unknown inflows separately and expose competing allocations. Show the amount still required and which commitment is affected.
- Apply the same calculations to authorized family amounts. A declared contribution can fund a shared obligation without revealing its personal source.

## Acceptance criteria

- An estimated ₹15,000 bonus available on the 6th does not cover a ₹10,000 commitment due on the 5th. If the bonus date is unknown, identify it as a possible source without counting it as confirmed coverage.
- A member declares a ₹5,000 family contribution backed by private gig income. The family forecast shows the declaration once and excludes the member's gig income details.

- A ₹5,000 inflow assigned to an ₹8,000 bill leaves ₹3,000 unallocated. If a separate unrestricted ₹3,000 is available before the bill is due, the bill has no projected liquidity shortfall.
- Given ₹5,000 FD interest available before an ₹8,000 chit fund payment, show ₹3,000 still required. If the interest arrives after the due date, show ₹8,000 still required from other funds.
- Given ₹5,000 available and two permitted allocations of ₹4,000 each, total funded across both is at most ₹5,000 and the remaining combined gap is at least ₹3,000.

## Feature relationships

**Depends on** [BR-01 Financial inventory](01-financial-inventory.md), [BR-04 Calendar and reminders](04-calendar-reminders.md), [BR-10 Item privacy and sharing](10-item-privacy.md).

**Supports** [BR-06 Scenario simulator](06-scenario-simulator.md), [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md), [BR-09 Family group and shared planning](09-family-planning.md).

## Open decisions

Confirm the priority rule when the same inflow is assigned to competing commitments.
