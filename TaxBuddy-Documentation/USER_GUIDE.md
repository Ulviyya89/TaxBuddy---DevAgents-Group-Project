# TaxBuddy user guide

**Draft for the first team build.** This walkthrough uses the names in the proposal. Ulviyya will confirm the screen labels and capture screenshots while testing. See the [project README](../README.md) for setup once the team publishes the runnable build.

## Review a month of spending

1. Open the dashboard and select the month you want to review. In the walkthrough below, use November 2026.
2. Open transaction import and choose a synthetic CSV prepared for the build. Use the column names and date format specified by the dataset owner.
3. Review the suggested category for each transaction. If a grocery purchase has the wrong category, change it to the grocery category and save it. Check flagged rows before confirming the import.
4. Return to the spending view for November. Use the category breakdown to compare the displayed grocery amount with the imported purchases.

For a quick check, use a fresh demo profile with the [three sample purchases](qa/TEST_CHECKLIST.md#sample-purchases). After all three are categorized, grocery spending should be **CAD 50.00** and total spending **CAD 60.00**.

## Ask Buddy about your own records

Open Ask Buddy and enter **“How much did I spend on groceries in November 2026?”** With the same three purchases and no other transactions in that month, the answer should be **CAD 50.00**. If it differs, check the selected dates, saved categories and duplicate entries.

## Review paycheques and savings

Open the paycheque view and enter a synthetic paycheque with the gross earnings, deductions and net amount requested by the form. Save it, reopen it and compare the displayed values with your entry. Use the accounts or savings view to review a demo savings balance or GIC. The final guide will include the exact fields available in the integrated build.

## Find a source for a tax answer

1. Open the Tax Learning Centre and ask **“What is a T2202?”**
2. Find the source link beside or below the answer. Open it and read the page title and the paragraph that supports the answer. For this question, look for a relevant Canada Revenue Agency source.
3. For an Ontario example, ask **“Where can I read Ontario’s guidance on the Ontario Trillium Benefit?”** Open the cited page and check that it addresses the requested Ontario topic.
4. If the app has insufficient evidence, treat the question as unresolved. During testing, record a missing, broken or unrelated citation using the [bug report template](qa/BUG_REPORT_TEMPLATE.md).

## If something goes wrong

| What you see | What to check |
| --- | --- |
| The CSV import is rejected | Compare the file's headers and date and amount formats with the team's accepted sample. Record the error text if the issue persists. |
| A spending total looks wrong | Compare the date range, categories and transaction count with the source rows. |
| A button or link does nothing | Record the screen, your input, the expected result and what appeared. Include a screenshot from the synthetic profile. |

If you are testing a build, add the checklist ID, build or commit and issue link to the [manual QA record](qa/TEST_CHECKLIST.md).
