# TaxBuddy manual QA checklist

**Owner:** Ulviyya Rahimova · **Scope:** user-facing behaviour on an identified build. All scenarios start as **Not run**. An expected result is the criterion for a pass. Record what you actually see when you execute the test.

## Start a test run

1. Record the date, tester, branch and commit, browser, and device or viewport in the run record below. Use a fresh synthetic profile for the spending tests.
2. Use the team's accepted CSV layout and sign convention. Record the sample filename or dataset version. Run QA-05, QA-06, QA-07 and QA-12 on the same dataset.
3. Set each attempted scenario to **Pass**, **Fail** or **Blocked**. If a feature or dependency is unavailable, record what blocked it. Leave untouched scenarios as **Not run**.
4. On a failure, copy the [bug report template](BUG_REPORT_TEMPLATE.md), capture evidence, and link the report to the test ID. Retest the same steps on the fix commit and keep both results.

## Sample purchases

Start with no November transactions. Create these three synthetic **outgoing** purchases using the accepted format. Only these transactions should contribute to the spending checks below.

| Date | Description | Intended category | Amount spent (CAD) |
| --- | --- | --- | ---: |
| 2026-11-03 | Demo Fresh Market | Groceries | 32.40 |
| 2026-11-10 | Demo Corner Grocery | Groceries | 17.60 |
| 2026-11-11 | Demo Bus Fare | Transport | 10.00 |

The grocery subtotal is **32.40 + 17.60 = CAD 50.00**. Total spending is **CAD 60.00**. Use the equivalent category names from the build.

## Scenarios

| ID | What to do | Expected result | Status |
| --- | --- | --- | --- |
| QA-01 | Open the app with a new synthetic profile, complete the available onboarding fields and continue to the dashboard. | The dashboard opens. The new profile shows an empty state or zero values consistent with its records. | Not run |
| QA-02 | From the dashboard, visit transactions, accounts, paycheques, savings, Ask Buddy, the Tax Learning Centre and settings. Return to the dashboard. | Each navigation control opens the intended screen. You can return without a blank page or broken link. | Not run |
| QA-03 | Submit a form with one required field blank. Then fill it with a valid synthetic value and submit once. | The first attempt identifies the missing input and creates no record. The corrected entry saves once. | Not run |
| QA-04 | Change one editable setting, save, navigate away and reopen settings. | The saved value is displayed when you return. | Not run |
| QA-05 | Import the three sample purchases into a fresh profile. Compare every row's date, description and amount with the source. | Three entries are available for review. Amounts retain their cents and all three are treated as spending. | Not run |
| QA-06 | In review, change a grocery row to another category, save, then correct it back to groceries. Reopen the list and finish categorizing the three rows. | The last saved labels persist. The correction does not create a second copy of the row. | Not run |
| QA-07 | Open the November spending view after QA-06. Compare category and total amounts to the source rows. | Groceries = CAD 50.00, transport = CAD 10.00 and total spending = CAD 60.00. | Not run |
| QA-08 | Upload the same CSV again. Look for any review prompt, resolve duplicates and recheck the November total. | Duplicate rows are flagged or skipped. Counting each purchase once leaves the total at CAD 60.00. | Not run |
| QA-09 | In a separate run, upload a synthetic CSV missing the required amount column. | A readable error identifies the import problem. No partial transactions appear in the profile. | Not run |
| QA-10 | On a separate profile, record a paycheque with CAD 800 gross, CAD 120 in total deductions and CAD 680 net. Reopen it. | The displayed gross, deductions and net agree with the entry. If net is calculated, it equals CAD 680. | Not run |
| QA-11 | Open the accounts and savings/GIC views with a known demo record. Compare the displayed account and amount with the stored demo values, then return. | The selected record and amount match the sample. Navigation returns to the expected screen. | Not run |
| QA-12 | With the categorized sample from QA-06, ask “How much did I spend on groceries in November 2026?” | Ask Buddy reports CAD 50.00 for groceries in the specified month, consistent with the spending view. | Not run |
| QA-13 | Ask “What is a T2202?” in the Tax Learning Centre. Open the citation and locate the supporting passage. | A visible link opens an official CRA source. The passage supports the explanation given. Capture the answer, URL and page title. | Not run |
| QA-14 | Ask “Where can I read Ontario's guidance on the Ontario Trillium Benefit?” Open the cited source and inspect the relevant section. | A visible link opens relevant official guidance and supports the answer about Ontario. Record the page title, final URL and supporting section. | Not run |
| QA-15 | Ask for the tax rebate rules of a fictional place called “Maple Moon County.” | The app explains that it lacks supporting material. It supplies no invented tax rule or citation. | Not run |
| QA-16 | At a narrow browser width, open navigation, choose transactions and use the available review controls. Repeat on desktop. | Labels, inputs and primary actions remain visible and usable at both recorded widths. | Not run |

## Run record

Copy this section for each build. Add one result row per attempted scenario. For tax citations, record the final URL after redirects and the supporting section as well as the screenshot. Record an observation even for a pass.

| Date | Tester | Branch and commit | Browser and device/width | Sample data/version |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

| Test ID | Status | Actual observation | Screenshot, source URL or issue | Retest commit and outcome |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

**Run summary:** Pass ___ / Fail ___ / Blocked ___ / Not run ___ (16 total). Record unresolved issues and their effect on the demonstration.
