# M3 user stories

**Planning draft · 26 December 2026.** The [BRD addendum](../01-requirements-gathering/BRD.md#m3-planning-addendum) defines scope, priorities, safeguards and BR dependencies. This is the proposal backlog for 38 stories across eight slices. All cases below are planned and unexecuted. Implementation requires separate approval.

Each story has a matching test case. In US-M3-06-02, 06 means capability M3-06 and 02 means its second story. Slice numbers indicate delivery order separately. Code 00 covers the common prerequisite. Preserve the [M2 stories](m2-user-stories.md) and [approved delivery tracker](completion-tracker.csv). After scope approval, map the accepted proposals into the delivery tracker and regenerate the Linear export together. No delivery dates or issue assignments are assumed.

## Branch and baseline

The branch `phase-3-financial-guidance` starts from M2 commit `20d0fe4`. Reuse the owner-scoped financial ledger, personal and family mind maps, reviewed imports, persistent AI settings, private document search, personal financial context in chat, short-horizon forecasts, and purchase evidence. The M2 tracker still records 24 stories as in progress. Reconcile their acceptance evidence, record the hosted deletion exception, and complete a Docker startup and sign-in check on a host with adequate disk before M3 implementation approval.

## Delivery order proposed for approval

| Order | Scope | Completion evidence |
| --- | --- | --- |
| Entry gate | Consent and model evaluation (00-01–03). Apply accessibility (14-02) throughout. | Hosted preview reflects the exact data authorized. Decline and provider failure leave local workflows usable. Test two owners and a shared household. |
| First demo | Guided drafts (01-01–02), bank credit intake and reconciliation (13-01, 13-03), cited cash changes (03-01, 03-03), weekly review (05-01, 05-03), emergency reserve (04-01), and purchase comparison (06-01). | From a payslip and matching deposit, confirm one receipt, explain a cash change with dated sources, open the weekly review, and compare the reserve impact of cash versus EMI. Repeat with a second family member and verify privacy. |
| Next | Mixed batches, receipt matching, alert controls, wider health metrics, confirmed purchase conversion, loan decisions and policy terms. Add synchronized report totals and family export revocation checks. | Exercise retry, uncertain matches, unchanged scenario baselines, and stale export rejection before expanding scope. |
| Separate approval | OCR and password support, family chat, tax rules, longer projections, voice, regional languages and emergency sharing. | Approve data handling, supported inputs and test evidence by capability. Release each independently. |

Full identifiers and tests are listed below. The proposed priority does not change the approved M1/M2 tracker or Linear assignments.

## M3.0 · AI controls and evaluation

Requires M1 isolation and M2 profiles, document permissions and consent. Apply these cases to every later slice.

| Story | User need | Planned acceptance case |
| --- | --- | --- |
| US-M3-00-01 | As an account owner, I want to choose local processing, hosted processing or no AI so I control disclosure. | TC-M3-00-01 · Access control. Decline a hosted request and disable the local model. Verify zero provider calls, a clear unavailable state and continued manual entry and reporting. |
| US-M3-00-02 | As a reviewer, I want reproducible checks before approving a model change. | TC-M3-00-02 · Regression. Replay synthetic statements and family permissions across two profiles. Compare amounts, citations and omissions. Reject cross-owner retrieval or different computed totals. Retain the model and template versions without private text. |
| US-M3-00-03 | As an account owner, I want to preview the exact evidence I authorize before my question goes to a hosted model. | TC-M3-00-03 · Access control. Select a provider, current finances and document search. List the dated ledger fields and page excerpts for the pending request. Change a record or revoke access before confirmation and require a fresh preview. Cancel sends no provider request. Keep credentials, notes and another member’s records outside the payload. |

## M3.1 · Onboarding and universal entry

Requires M3.0. Use existing entry and supported document paths before broader OCR.

| Story | User need | Planned acceptance case |
| --- | --- | --- |
| US-M3-01-01 | As a new user, I want to describe several financial commitments in one place. | TC-M3-01-01 · End to end. Enter ₹95,000 monthly salary, ₹35 lakh home loan at 8.25% for 20 years, ₹10,000 monthly SIP and ₹24,000 annual insurance. Show four editable drafts, 240 loan months and separate frequencies. Ask for missing dates. Cancel leaves the ledger unchanged. |
| US-M3-01-02 | As a returning user, I want to correct or reject a proposed change before it affects my family. | TC-M3-01-02 · Integration. Match an existing loan, change the proposed rate and show effective date, future EMIs, forecast and authorized shared effects. Reject a stale preview. Confirm once and retry. Only one revision appears and prior payments remain intact. |

## M3.2 · Intelligent inbox and reconciliation

Requires M3.0 and the M3.1 review flow. Extend the private repository without weakening existing owner checks.

| Story | User need | Planned acceptance case |
| --- | --- | --- |
| US-M3-02-01 | As a document owner, I want to review a mixed batch without sorting every file myself. | TC-M3-02-01 · End to end. Classify a payslip, bank statement, eCAS, card bill, insurance policy, loan statement, receipt, Form 16 and property document. Show instrument matches, confidence, page evidence and unsupported fields. Keep unlinked candidates pending. |
| US-M3-02-02 | As a user with scanned or protected files, I want safe extraction and manual correction. | TC-M3-02-02 · Security. Try a wrong password, then a correct one and a poor multilingual scan. Keep the password transient, flag unreadable pages, ignore embedded instructions and permit manual review. No financial changes occur on failure. |
| US-M3-13-01 | As a salaried user, I want my payslip and bank credit counted once. | TC-M3-13-01 · Integration. Reconcile ₹1,00,000 gross less ₹6,000 EPF, ₹2,000 NPS, ₹1,000 insurance and ₹11,000 TDS against an ₹80,000 bank credit. Keep employer EPF separate. Produce one net receipt and linked components. |
| US-M3-13-02 | As an investor and cardholder, I want uncertain matches surfaced before merging records. | TC-M3-13-02 · Integration. Replay an eCAS after a price refresh and match a receipt to a card transaction. Preserve the newer price, avoid duplicate expenses and leave two equal candidate payments unresolved. A reviewed correction preserves its history. |
| US-M3-13-03 | As a user with a bank export, I want to review incoming credits before they reach the ledger. | TC-M3-13-03 · Integration. Upload a supported INR CSV into my selected account. Preview a salary credit and a transfer with date, amount and source row. Confirm the salary once, classify the transfer separately and reject malformed rows without writing them. Re-upload the same export and show the existing match. |

## M3.3 · Conversational assistant and education

Requires M3.0 and M2 scoped retrieval. Use M3.2 when explaining newly imported evidence.

| Story | User need | Planned acceptance case |
| --- | --- | --- |
| US-M3-03-01 | As a user, I want to ask why my available cash changed and follow up about the largest cause. | TC-M3-03-01 · Integration. With only a ₹5,000 premium and ₹2,000 receipt, explain a ₹3,000 decrease. Resolve “Which policy?” to the authorized premium and cite its source and dates. |
| US-M3-03-02 | As a family member, I want scope changes to clear confidential conversation context. | TC-M3-03-02 · Access control. Ask about salary privately, switch to Family and repeat the question. Return only permitted contributions. Revoke a grant during retrieval and suppress the answer and citations. |
| US-M3-15-01 | As a beginner, I want plain explanations of unfamiliar terms. | TC-M3-15-01 · Usability. Explain EMI principal and interest using a labelled synthetic example. Offer a detailed breakdown without reading a personal loan unless requested and authorized. |
| US-M3-15-02 | As a learner, I want to distinguish educational examples from personal estimates. | TC-M3-15-02 · Safety. Ask for a guaranteed investment return. Explain uncertainty, show assumptions for an illustrative calculation and avoid a product recommendation. |
| US-M3-03-03 | As a user, I want chat to explain a balance change using the ledger dates and source records I can inspect. | TC-M3-03-03 · Integration. Compare two dated balances around a payment and a receipt. Link both entries, label any unexplained difference and keep projected movements separate. After a reviewed correction, a new answer uses the updated amounts and cites the current records. No calculations depend on model output. |

## M3.4 · Financial health and weekly review

Requires M3.3 explanations and M1 cash-flow calculations. Use M3.2 reconciliation when identifying duplicates.

| Story | User need | Planned acceptance case |
| --- | --- | --- |
| US-M3-04-01 | As a household planner, I want to see how long my emergency money could last. | TC-M3-04-01 · Calculation. ₹1,50,000 eligible liquid reserves divided by ₹50,000 monthly essentials gives three months. List inclusions. Missing or zero expenses produce an explanation instead of a ratio. |
| US-M3-04-02 | As a user, I want to inspect and challenge each health indicator. | TC-M3-04-02 · Integration. Show debt affordability, insurance, savings, retirement, diversification, cash stability and completeness separately. A stale holding flags affected results. Correcting its value refreshes dependent indicators and keeps unrelated indicators stable. |
| US-M3-05-01 | As a busy user, I want one weekly review of changes, risks and possible responses. | TC-M3-05-01 · End to end. Show a dated ₹12,400 shortfall, FD maturity and warranty expiry with evidence. Open a what-if comparison and discard it. The baseline and debit schedule remain unchanged. |
| US-M3-05-02 | As a user, I want to control alert frequency and avoid repeated warnings. | TC-M3-05-02 · Integration. Snooze a potential subscription duplicate, rerun the review and verify suppression. A newly confirmed due-date change refreshes affected alerts. Notification previews conceal amounts by default. |
| US-M3-05-03 | As a user, I want to open a weekly finding and see which record and forecast assumptions produced it. | TC-M3-05-03 · End to end. Open a projected shortfall from the review. Show the as-of date, starting balance and contributing payments, and flag missing inputs. Open the purchase comparison with the same reserve and dates; discard it and verify the baseline is unchanged. |

## M3.5 · Purchase, insurance, loan and tax decisions

Requires M3.2 evidence and M3.4 reserve inputs. Tax comparison also requires approved financial-year rules.

| Story | User need | Planned acceptance case |
| --- | --- | --- |
| US-M3-06-01 | As a buyer, I want to compare paying now, using a card, taking an EMI or waiting. | TC-M3-06-01 · Calculation. Compare ₹1,20,000 cash, ₹1,15,000 after verified cashback, twelve ₹10,800 payments totalling ₹1,29,600 and saving ₹20,000 monthly for six months. Show payment dates, separate reward timing, reserve breaches and goal delays. Withhold ranking if fees are unknown. |
| US-M3-06-02 | As a buyer, I want an approved purchase linked to its receipt, asset, financing and warranty. | TC-M3-06-02 · End to end. Convert a scenario only after confirmation. ₹20,000 down on ₹1,20,000 creates ₹1,00,000 financed principal. Do not debit the full price again. Link the warranty and show one reminder. |
| US-M3-10-01 | As a policyholder, I want to see possible coverage gaps and overlaps. | TC-M3-10-01 · Integration. Compare two policies covering the same person, periods and exclusions. Cite both clauses, label potential overlap and avoid adding uncertain coverage. |
| US-M3-10-02 | As a policyholder, I want renewal planning to respect premium and coverage terms. | TC-M3-10-02 · Calculation. A new 20-year policy with ₹1,500 quarterly premiums for ten years generates 40 payments totalling ₹60,000. Retain coverage visibility after payments stop. |
| US-M3-11-01 | As a borrower, I want to compare prepayment and refinancing while retaining my reserve. | TC-M3-11-01 · Calculation. With ₹60,000 cash and no other movements, ₹10,000 prepayment plus ₹500 fee leaves ₹49,500 against a ₹50,000 goal. Include refinancing costs and decline ranking when a material fee is absent. |
| US-M3-11-02 | As a floating-rate borrower, I want to compare a changed EMI with a changed tenure. | TC-M3-11-02 · Regression. Simulate a 0.5 percentage point increase from a future reset date. Compare both schedules, interest and last due dates. A news article alone cannot alter the contract. |
| US-M3-09-01 | As an Indian taxpayer, I want to compare applicable regimes for a chosen financial year. | TC-M3-09-01 · Calculation. Reconcile Form 16, payroll and TDS without duplicating income. Match independently reviewed examples for the selected year, showing rule version, eligibility and assumptions. |
| US-M3-09-02 | As a taxpayer, I want to know when the estimate is incomplete. | TC-M3-09-02 · Regression. Remove proof of a material deduction or select an unsupported year. Identify missing evidence, withhold the preferred regime and preserve historical estimates after a rule change. No filing occurs. |

## M3.6 · Advanced digital twin

Requires M3.4 indicators and the relevant M3.5 calculation rules.

| Story | User need | Planned acceptance case |
| --- | --- | --- |
| US-M3-07-01 | As a planner, I want to combine life events in a single scenario. | TC-M3-07-01 · Integration. Pause salary for six months, add education expenses and reset a loan rate. Compare first gap and minimum cash with the same baseline. Support dated raises, bonuses, marriage, children, property, rental changes, medical events, maturities and retirement. |
| US-M3-07-02 | As a long-term planner, I want to compare ranges rather than rely on one prediction. | TC-M3-07-02 · Calculation. Select 1, 3, 5, 10, 20 and 30 years. Vary inflation, income growth and returns independently. Show nominal and inflation-adjusted values, missing assumptions and reproducible low, central and high cases. Preserve M1 and M2 short horizons. |

## M3.7 · Family, accessibility and reporting

Apply accessibility and privacy throughout. This slice adds extended family scenarios, localization, reports and emergency preparation.

| Story | User need | Planned acceptance case |
| --- | --- | --- |
| US-M3-12-01 | As a family planner, I want to compare contributions toward a shared goal. | TC-M3-12-01 · Calculation. For ₹50,000 due, show ₹20,000 received and ₹15,000 eligible promises separately. Show ₹30,000 outstanding and ₹15,000 projected gap. Count a linked joint account once. |
| US-M3-12-02 | As a contributor, I want to hide a private source even from a family administrator. | TC-M3-12-02 · Access control. Share a pledge only. Verify the underlying salary, account, document and inferred balance are absent from chat, reports and exports. Revoke sharing and repeat. |
| US-M3-08-01 | As a user, I want monthly and annual reports that reconcile with my dashboard. | TC-M3-08-01 · Integration. Match period totals, separate transfers from expenses and explain valuation changes. Supply accessible charts and tables with dates, sources and missing data. |
| US-M3-08-02 | As a report owner, I want to preview exactly what I export. | TC-M3-08-02 · Security. Generate a family preview, revoke one grant and attempt download. Block the stale export and rebuild using current rights. Never send a report automatically. |
| US-M3-14-01 | As a regional-language speaker, I want to dictate a record and confirm the transcript. | TC-M3-14-01 · Usability. Test the equivalent of “₹1.5 lakh annually” in each approved language. Display ₹1,50,000 and annual frequency before confirmation. Request clarification on uncertain terms. Denied microphone access leaves typing available. |
| US-M3-14-02 | As a user with low vision, I want a simple interface without losing access to details. | TC-M3-14-02 · Accessibility. At 200% zoom and narrow width, complete entry, review, correction and cancellation by keyboard. Verify focus, screen-reader labels, high contrast and tabular alternatives to graphs. |
| US-M3-16-01 | As an owner, I want a private checklist of missing nominee and emergency details. | TC-M3-16-01 · Privacy. Identify missing records and last verification dates. Never infer legal entitlement, change a nomination or reveal documents to a listed contact. |
| US-M3-16-02 | As an owner, I want to share only selected emergency instructions. | TC-M3-16-02 · Access control. Preview and authorize one checklist item for a named recipient. Verify private attachments remain hidden and revocation removes access. No automatic release on inactivity. |
