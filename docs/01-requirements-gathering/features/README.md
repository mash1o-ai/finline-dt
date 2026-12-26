# FinLife feature requirements

Next milestone · [M4 business and self-employed financial management](../../02-plan/m4-user-stories.md) covers eight planned features.

The [M3 planning addendum](../BRD.md#m3-planning-addendum) maps proposed extensions to these existing feature IDs. See the [M3 backlog](../../02-plan/m3-user-stories.md) for individual acceptance cases.

See the [M2 story map](../../02-plan/m2-user-stories.md) for all seven slices and the [current document workflows](05-verified-imports.md#reviewed-document-workflows) for the implementation addendum. All seven slices have local implementations under verification. See [support setup](../../04-develop/m2-api.md#local-operator-setup).

These documents expand the sixteen requirements in the [FinLife BRD](../BRD.md), including the BR-16 planning addendum to the frozen v0.6 baseline. Release scope is subject to capacity review.

| Feature | Proposed phase | Direct dependencies |
| --- | --- | --- |
| [BR-01 Financial inventory](01-financial-inventory.md) | First release | [BR-12](12-account-data-controls.md), [BR-10](10-item-privacy.md) |
| [BR-02 Individual and Family Dashboards](02-dashboard.md) | First release | [BR-01](01-financial-inventory.md), [BR-08](08-baseline-digital-twin.md), [BR-09](09-family-planning.md), [BR-10](10-item-privacy.md), [BR-11](11-joint-records.md) |
| [BR-03 Income to commitment mapping](03-income-allocation.md) | First release | [BR-01](01-financial-inventory.md), [BR-04](04-calendar-reminders.md), [BR-10](10-item-privacy.md) |
| [BR-04 Calendar and reminders](04-calendar-reminders.md) | First release | [BR-01](01-financial-inventory.md), [BR-10](10-item-privacy.md) |
| [BR-05 Verified document imports](05-verified-imports.md) | Later release | [BR-01](01-financial-inventory.md), [BR-10](10-item-privacy.md), [BR-12](12-account-data-controls.md) |
| [BR-06 Scenario simulator](06-scenario-simulator.md) | Later release | [BR-03](03-income-allocation.md), [BR-08](08-baseline-digital-twin.md), [BR-10](10-item-privacy.md) |
| [BR-07 Financial assistant](07-financial-assistant.md) | Later release | [BR-02](02-dashboard.md), [BR-04](04-calendar-reminders.md), [BR-06](06-scenario-simulator.md), [BR-08](08-baseline-digital-twin.md), [BR-10](10-item-privacy.md), [BR-13](13-document-rag.md), [BR-14](14-ai-model-settings.md) |
| [BR-08 Baseline financial digital twin](08-baseline-digital-twin.md) | First release | [BR-01](01-financial-inventory.md), [BR-03](03-income-allocation.md), [BR-04](04-calendar-reminders.md), [BR-10](10-item-privacy.md) |
| [BR-09 Family group and shared planning](09-family-planning.md) | First release | [BR-03](03-income-allocation.md), [BR-04](04-calendar-reminders.md), [BR-08](08-baseline-digital-twin.md), [BR-10](10-item-privacy.md), [BR-11](11-joint-records.md), [BR-12](12-account-data-controls.md) |
| [BR-10 Item privacy and sharing](10-item-privacy.md) | First release | [BR-12](12-account-data-controls.md) |
| [BR-11 Joint records and change history](11-joint-records.md) | First release | [BR-01](01-financial-inventory.md), [BR-10](10-item-privacy.md), [BR-12](12-account-data-controls.md) |
| [BR-12 Account and data controls](12-account-data-controls.md) | First release | Account foundation |
| [BR-13 Document analysis with retrieval and citations](13-document-rag.md) | Later release | [BR-05](05-verified-imports.md), [BR-10](10-item-privacy.md), [BR-12](12-account-data-controls.md), [BR-14](14-ai-model-settings.md) |
| [BR-14 User-configurable AI models](14-ai-model-settings.md) | Later release | [BR-08](08-baseline-digital-twin.md), [BR-10](10-item-privacy.md), [BR-12](12-account-data-controls.md) |
| [BR-15 Automatic equity and REIT pricing](15-market-pricing.md) | Later release | [BR-01](01-financial-inventory.md), [BR-02](02-dashboard.md), [BR-10](10-item-privacy.md) |
| [BR-16 In-app support tickets](16-in-app-support.md) | Later release | [BR-10](10-item-privacy.md), [BR-12](12-account-data-controls.md) |

## How the features work together


- **From records to a forecast.** The inventory supplies balances and commitments. The calendar produces dated events, and allocation matches eligible income to bills. The baseline digital twin uses the dates and allocations to project cash and identify funding gaps.
- **From personal finances to a family plan.** Individual sign-ins identify owners. Item privacy controls which records can feed family totals, reminders and forecasts. Joint records count once. Declared contributions can fund shared bills without revealing a personal account.
- **From a verified statement to an explanation.** Confirmed imports enter the inventory. The scenario simulator changes assumptions against a dated baseline. The assistant explains the resulting figures using eligible records and calculation outputs.

Read the [BRD launch decisions](../BRD.md#delivery-and-open-decisions) before approving implementation.
