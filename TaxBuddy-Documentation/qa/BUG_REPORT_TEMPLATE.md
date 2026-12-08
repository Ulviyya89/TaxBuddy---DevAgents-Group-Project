# TaxBuddy bug report template

Use one report per observed problem. Paste the fields below into a GitHub issue or a new report file. Link the matching [manual QA scenario](TEST_CHECKLIST.md) and use synthetic data in screenshots.

**Title:** [Screen or feature] Describe the observable problem in one sentence.

| Field | Details to complete |
| --- | --- |
| Reporter and date | |
| Test ID | |
| Branch, commit and tested build | |
| Browser, device and screen size | |
| Starting state and synthetic input | |
| Impact | Who is affected? Does it block a task, produce a wrong result, or cause a visual problem? |
| Frequency | How often did it happen, e.g., two of three attempts? |

## Steps to reproduce

1. Open the affected screen from a stated starting point.
2. Enter the exact synthetic value, select the file or follow the link that triggered the issue.
3. Describe the final action and where the problem appears.

**Expected:** Write the observable result from the test scenario.

**Actual:** Record exactly what happened. Include the amount, error text or URL when relevant.

**Evidence:** Attach a screenshot of the affected screen. For a citation issue, capture the answer with its link and record the destination page title, final URL and relevant section.

## Resolution and retest

| Fix pull request or commit | Retested by and date | Result and evidence | Status |
| --- | --- | --- | --- |
| | | | Open |

Repeat the original steps on the fix build. Record the observed result before closing the report. If the issue persists, reopen it and attach the new evidence.
