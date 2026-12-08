# TaxBuddy user guide

This walkthrough follows the screens in [Nhat’s December 8 application snapshot](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/tree/cbf1cbfa4263c85da188595622bf0bff44a5f6e6). See the [project README](../README.md) for branch setup. Use synthetic financial information throughout.

## Choose how to start

| At the welcome screen | What happens next |
| --- | --- |
| **Explore with demo data** | Loads Alex’s accounts, paycheques, budgets and transactions, then opens **Overview**. Use this for a quick demonstration. [Demo profile](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/data/demo/profile.json) |
| **Set up my own** | Lets you name a synthetic account and enter its balance. **Continue to import** opens the transaction importer. Choose this on a fresh test installation for the three-purchase exercise below. |

Alex’s November history contains other purchases. The **CAD 60.00** total below applies only to a profile containing just the three sample purchases. [Demo transaction history](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/evaluation/transactions.csv).

## Import and check the three November purchases

1. Download Emmanuel’s [November QA sample CSV](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/a19bc2f2a45487a6c591e5121aca809adabf15d7/data/samples/qa_sample_november_2026.csv) using GitHub’s **Download raw file** control. The header is `date,description,amount,category`. All three amounts are negative to indicate purchases.
2. In **Transactions**, choose **Import CSV** if the importer is not already open. Under **Into account**, select your synthetic chequing account, select the file, and click **Import**.
3. On **Import finished**, check the number added, duplicates and rows needing review. For the supplied labelled file, expect **3 added**, **0 duplicates** and **0 needing review** on the first import. The app recognizes the supplied categories directly.
4. Choose **Done**, then find the rows under **All**. To test a correction, open **Demo Fresh Market**, choose a different category and click **Save category**. Reopen it, restore **Groceries** and save again. For an actual low-confidence suggestion on an unlabelled import, use **Needs review** to confirm or correct it.
5. Open **Overview** and select **November 2026** using the month selector. Expect **CAD 60.00** in spending, including **CAD 50.00** in groceries and **CAD 10.00** in transport. Import the same file again into the same account to check that the total stays at **CAD 60.00**.

## Ask Buddy about spending

In **Ask Buddy**, enter **“How much did I spend on groceries in November 2026?”** For the three-purchase profile, expect **CAD 50.00**. Expand **How I got this** to check which tool supplied the figures. If the answer differs, compare November dates, account data and saved categories. Rows awaiting confirmation count as uncategorized in the calculations. [Example answer screen](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/TaxBuddy-Documentation/screenshots/ask-buddy.png).

## Find and check a tax source

In **Tax Learning Centre**, ask **“What is a T2202?”** Open the citation attached to the answer and locate the passage on the official page that supports it. Repeat with **“Where can I read Ontario’s guidance on the Ontario Trillium Benefit?”** The **Official sources** panel lists the available collection. For QA, record the link that actually supported each answer, the final URL and the page section. Log a missing, broken or unrelated citation using the [bug report template](qa/BUG_REPORT_TEMPLATE.md).

## Try the other screens

| Screen | Example task |
| --- | --- |
| **Accounts** | Use **Add account** to enter a synthetic savings or GIC balance. After saving, compare the displayed balance to the entry. |
| **Paycheques** | Use **Add paycheque**. With CAD 800 gross and CAD 120 total deductions, **Net pay (computed)** should show CAD 680. |
| **Savings & goals** | Open **Goals**, choose **Add** and set a synthetic target and saved amount. **Monthly budgets** holds category limits. |
| **Transactions → Scan receipt** | With receipt scanning enabled and an eligible account, select a synthetic receipt image. On **Check the receipt**, review the date, store, total and category. **Cancel** discards the draft. **Save transaction** records it. |
| **Settings** | Inspect the configured language model, category model, review threshold and receipt-scanning availability under **How the AI is set up**. |

## If something goes wrong

For an import error, check the date, description and signed amount headers. If an upload partially succeeds, use the import report to identify skipped rows before trying again. If a button, amount or source link looks wrong, note the build commit, input, expected result and actual result in the [manual QA record](qa/TEST_CHECKLIST.md). Include a screenshot from the synthetic profile.
