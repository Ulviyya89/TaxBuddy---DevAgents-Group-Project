# TaxBuddy manual QA checklist

**Owner:** Ulviyya Rahimova · **Scope:** user-facing behaviour on an identified build. The browser scenarios below are **Not run**. A separate component run is recorded below. An expected result is the criterion for a pass. Record what you actually see when you execute the test.

## Component checks completed December 8, 2026

| Evidence | Actual observation |
| --- | --- |
| Emmanuel’s dataset pipeline at [`a19bc2f`](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/commit/a19bc2f2a45487a6c591e5121aca809adabf15d7) | Regenerated the synthetic data and ran the cleaner. 6,060 raw rows became 5,955 clean rows. Ran `python -m pytest -q tests/test_dataset.py` on the regenerated splits. **7 passed.** [Dataset tests](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/a19bc2f2a45487a6c591e5121aca809adabf15d7/tests/test_dataset.py) |
| Emmanuel’s [three-row CSV](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/a19bc2f2a45487a6c591e5121aca809adabf15d7/data/samples/qa_sample_november_2026.csv) with Nhat’s [importer](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/backend/app/imports/csv_import.py) at [`cbf1cbf`](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/commit/cbf1cbfa4263c85da188595622bf0bff44a5f6e6) | In an empty in-memory SQLite database, the first import added 3 rows, with 0 duplicates and 0 rows needing review. A second import into the same account added 0 and identified 3 duplicates. A file missing the amount column was rejected. |
| Stored records passed through the app’s [spending calculation](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/backend/app/finance/spending.py) | November spending was **CAD 60.00**. Groceries totaled **CAD 50.00** and transport **CAD 10.00** after re-import. |

These checks exercised the data and Python components. Browser interactions, AI service responses, and citation destinations still need evidence on a running build. The [branch’s agent evaluation](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/cbf1cbfa4263c85da188595622bf0bff44a5f6e6/evaluation/results/agent_router.v3.md) records a separate run.

## Start a test run

1. Record the date, tester, branch and commit, browser, and device or viewport in the run record below. On a fresh test installation, select **Set up my own** for the spending tests. **Explore with demo data** preloads other November spending.
2. Use the linked November sample. Record its filename and the application commit. Run QA-05, QA-06, QA-07 and QA-12 on the same dataset.
3. Set each attempted scenario to **Pass**, **Fail** or **Blocked**. If a feature or dependency is unavailable, record what blocked it. Leave untouched scenarios as **Not run**.
4. On a failure, copy the [bug report template](BUG_REPORT_TEMPLATE.md), capture evidence, and link the report to the test ID. Retest the same steps on the fix commit and keep both results.

## Sample purchases

Download [`qa_sample_november_2026.csv`](https://github.com/Ulviyya89/TaxBuddy---DevAgents-Group-Project/blob/a19bc2f2a45487a6c591e5121aca809adabf15d7/data/samples/qa_sample_november_2026.csv). Its columns are `date,description,amount,category`. The file records expenses as negative amounts. The table shows the positive spending amounts to compare with the interface. Start with no November transactions and use the same account on both imports.

| Date | Description | Intended category | Amount spent (CAD) |
| --- | --- | --- | ---: |
| 2026-11-03 | Demo Fresh Market | Groceries | 32.40 |
| 2026-11-10 | Demo Corner Grocery | Groceries | 17.60 |
| 2026-11-11 | Demo Bus Fare | Transport | 10.00 |

The grocery subtotal is **32.40 + 17.60 = CAD 50.00**. Total spending is **CAD 60.00**. Use the equivalent category names from the build.

## Scenarios

| ID | What to do | Expected result | Status |
| --- | --- | --- | --- |
| QA-01 | From a fresh installation, choose **Set up my own**, supply a synthetic account, then **Continue to import**. Separately check **Explore with demo data** in a fresh installation. | Own setup opens transaction import for the account. Demo setup opens Overview with Alex’s sample data. | Not run |
| QA-02 | Use navigation to visit Overview, Transactions, Accounts, Paycheques, Savings & goals, Ask Buddy, Tax Learning Centre and Settings. Return to Overview. | Each control opens the intended screen. The app returns to Overview without a blank page or broken link. | Not run |
| QA-03 | Submit a form with one required field blank. Then fill it with a valid synthetic value and submit once. | The first attempt identifies the missing input and creates no record. The corrected entry saves once. | Not run |
| QA-04 | Change one editable setting, save, navigate away and reopen settings. | The saved value is displayed when you return. | Not run |
| QA-05 | In Transactions, import the labelled November CSV into the empty chequing account. Read the import report and inspect the rows under **All**. | 3 rows added, 0 duplicates, 0 needing review. Dates, signed amounts and categories agree with the CSV. | Not run |
| QA-06 | Under **All**, open Demo Fresh Market, change its category to Shopping and save. Reopen it, restore Groceries and save again. | Each saved category appears when reopened. The account still contains three transactions. | Not run |
| QA-07 | After QA-06, select November 2026 on **Overview**. Compare the spending total and category breakdown with the sample. | Groceries = CAD 50.00, transport = CAD 10.00 and total spending = CAD 60.00. | Not run |
| QA-08 | Import the same labelled file into the same account a second time. Inspect the **Import finished** report and recheck November spending. | 0 new rows and 3 already imported. Total spending stays at CAD 60.00. | Not run |
| QA-09 | In a separate run, upload a synthetic CSV missing the required amount column. | A readable error identifies the import problem. No partial transactions appear in the profile. | Not run |
| QA-10 | In Paycheques, select **Add paycheque**. Enter a synthetic employer and date, CAD 800 gross and CAD 120 income tax with all other deductions zero. Observe the computed net and save. | Net pay (computed) shows CAD 680. The saved paycheque row agrees with the entered values. | Not run |
| QA-11 | Open the accounts and savings/GIC views with a known demo record. Compare the displayed account and amount with the stored demo values, then return. | The selected record and amount match the sample. Navigation returns to the expected screen. | Not run |
| QA-12 | Ask Buddy “How much did I spend on groceries in November 2026?” using the QA-06 profile. Open **How I got this**. | Answer shows CAD 50.00 for November groceries and identifies the spending summary tool. Save the response and tool details. | Not run |
| QA-13 | Ask “What is a T2202?” in the Tax Learning Centre. Open the citation and locate the supporting passage. | A visible link opens an official CRA source. The passage supports the explanation given. Capture the answer, URL and page title. | Not run |
| QA-14 | Ask “Where can I read Ontario's guidance on the Ontario Trillium Benefit?” Open the cited source and inspect the relevant section. | A visible link opens relevant official guidance and supports the answer about Ontario. Record the page title, final URL and supporting section. | Not run |
| QA-15 | Ask for the tax rebate rules of a fictional place called “Maple Moon County.” | The app explains that it lacks supporting material. It supplies no invented tax rule or citation. | Not run |
| QA-16 | At a narrow browser width, open navigation, choose transactions and use the available review controls. Repeat on desktop. | Labels, inputs and primary actions remain visible and usable at both recorded widths. | Not run |
| QA-17 | On a separate test profile, import an unlabelled synthetic statement with the model available. Record any row flagged **Needs review**, its suggestion and confidence. Confirm or correct it, then refresh. | A flagged row can be resolved and retains the saved category. If none are flagged, record that the input did not exercise this case and try a different synthetic merchant. | Not run |
| QA-18 | With receipt scanning enabled, choose **Transactions → Scan receipt** and select a synthetic image. Compare the proposed fields with the receipt. Cancel once, then repeat and save after correcting any discrepancy. | Cancel creates no transaction. Saving creates one entry with the reviewed date, merchant, category and amount. Record a blocked result if the vision service is unavailable. | Not run |

## Run record

Copy this section for each build. Add one result row per attempted scenario. For tax citations, record the final URL after redirects and the supporting section as well as the screenshot. Record an observation even for a pass.

| Date | Tester | Branch and commit | Browser and device/width | Sample data/version |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

| Test ID | Status | Actual observation | Screenshot, source URL or issue | Retest commit and outcome |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

**Run summary:** Pass ___ / Fail ___ / Blocked ___ / Not run ___ (18 browser scenarios total). Record unresolved issues and their effect on the demonstration.
