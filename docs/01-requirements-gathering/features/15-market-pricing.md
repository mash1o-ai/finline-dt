# Automatic equity and REIT pricing

**BR-15 · Milestone 2 · Frozen planning baseline v0.6**

**Local pilot · 24 December 2026.** [My money pricing](../../04-develop/m2-api.md#stock-and-reit-pricing) supports manually entered prices and optional local feed polling for confirmed stocks and REITs. The provisional visible-session interval is 15 minutes and stale threshold is 24 hours. Yahoo access and FX sourcing remain open.

## Requirements

- Offer optional Yahoo Finance quotes for a confirmed listed equity or REIT. Enable automated retrieval, storage and display only after verifying the access method and terms.
- Match the listing, exchange and currency. Send only public listing identifiers. Refresh automatically at the agreed cadence and show quote source, timestamp, currency and freshness.
- Calculate value from eligible recorded units and quote. Preserve cost basis and transactions. If currency conversion is unavailable, show the native value and flag the INR total as incomplete.
- Retain the last valid timestamped quote offline or offer manual valuation. Use offline fixtures for test runs.

## Acceptance criteria

- Refresh the quote for 20 listed REIT units from ₹350 to ₹360. Change the value from ₹7,000 to ₹7,200 and preserve units and cost basis.
- Refresh a confirmed exchange listing, then disable networking. Exclude same-symbol alternatives and retain the last quote with its age or allow manual valuation.

## Open decisions

Confirm Yahoo Finance terms, supported exchanges, cadence, stale thresholds and FX sourcing.
