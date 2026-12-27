# Salaried employee acceptance checks

Run the [payslip review scenario](../../frontend/tests/documents.spec.ts) with the browser harness from the frontend directory. Use a fresh synthetic account. Use today's date for salary receipt and the statement so the current reporting period includes both.

```sh
npm run build
npm run test:browser -- --grep 'payslip review'
```

| Step | User action | Expected result |
| --- | --- | --- |
| 1 | Sign in and upload a text payslip with ₹50,000 gross, ₹3,000 EPF, ₹2,000 NPS, ₹500 insurance and ₹44,000 net. | Fields fit at 375, 768, 1072, 1100 and 1440 pixels. Confirmation fails reconciliation and creates no instruments. |
| 2 | Correct net pay to ₹44,500 and confirm. Search the Home mind map for retirement. | One salary appears. EPF and NPS appear under retirement. The filtered view excludes salary. |
| 3 | Record dated EPF and NPS balances of ₹3 lakh and ₹1 lakh. Add a ₹60,000 salary bank balance, ₹50 lakh flat and ₹1.5 lakh PPF balance. | Balances are independent of monthly contributions. Assets total ₹56.1 lakh. |
| 4 | Add a credit card with a ₹1,000 minimum due. Confirm archive, restore, check the minimum and rename the card. | The table shows the archived state, then the active renamed card. The edit form retains the minimum. |
| 5 | Link a text statement to the renamed card. Review and confirm ₹20,000 outstanding. Delete the file and reload. | File removal succeeds. The confirmed liability survives. Local chat returns ₹55,90,000 net worth. The minimum due is not another liability. |
| 6 | Ask local chat to set the flat value to ₹51 lakh. Confirm the proposed change and regenerate the report. | Net worth increases by exactly ₹1 lakh to ₹56,90,000. Reports show the updated flat and only ₹44,500 income. |

The card uses reversible archive. File deletion is a separate action. This scenario does not erase the account or permanently purge financial history.

## Related cases

Run the full browser suite for loan statement review, consolidated holdings, receipt and warranty tracking, offline document questions, AI consent and saved profile citations. Provider previews use intercepted responses. Live provider accuracy, password-protected PDFs and real customer files are outside this exercise.
