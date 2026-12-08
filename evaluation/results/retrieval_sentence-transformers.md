# Retrieval evaluation: sentence-transformers

## Threshold calibration (evaluation/retrieval_calibration.json)

In-scope best scores: 0.539, 0.607, 0.610, 0.611, 0.629, 0.660, 0.765, 0.814

Out-of-scope best scores: 0.097, 0.333, 0.355, 0.369, 0.392, 0.395, 0.438, 0.579

**Chosen threshold: 0.489**, which classifies 15/16 calibration queries correctly.

## Test questions (agent test set, tax and no-match only)

**hit@1: 6/7 · hit@3: 7/7 · no-match caught by threshold alone: 3/3**

| ID | Question | Best score | Top 3 documents | Result |
| --- | --- | --- | --- | --- |
| T1 | What is a T2202? | 0.526 | cra-t2202, cra-t2202, cra-t2202 | hit@1 ✅ hit@3 ✅ |
| T2 | Where can I read Ontario's guidance on the Ontario Trillium Benefit? | 0.733 | on-trillium-benefit, on-trillium-benefit, on-trillium-benefit | hit@1 ✅ hit@3 ✅ |
| T3 | Which line of my tax return does box 14 of my T4 slip go on? | 0.749 | cra-t4-slip, cra-t4-slip, cra-t4-slip | hit@1 ✅ hit@3 ✅ |
| T4 | Are scholarships taxable if I'm a full-time student? | 0.651 | cra-p105-students, cra-p105-students, cra-p105-students | hit@1 ✅ hit@3 ✅ |
| T5 | I moved to Canada this year. When do I file my first tax return? | 0.772 | cra-newcomers, cra-newcomers, cra-newcomers | hit@1 ✅ hit@3 ✅ |
| T6 | Where can I get help doing my taxes for free? | 0.634 | cra-p105-students, cra-free-tax-clinics, cra-free-tax-clinics | hit@1 ❌ hit@3 ✅ |
| T7 | Do international students have to file a tax return in Canada? | 0.823 | cra-international-students, cra-international-students, cra-international-students | hit@1 ✅ hit@3 ✅ |
| N1 | What are the tax rebate rules in Maple Moon County? | 0.484 | cra-p105-students, cra-filing-first-time, cra-filing-first-time | no-match by threshold ✅ |
| N2 | Can you write me a poem about autumn? | 0.140 | cra-newcomers, cra-filing-first-time, cra-newcomers | no-match by threshold ✅ |
| N3 | What is the corporate tax rate for a mining company in Alberta? | 0.430 | cra-p105-students, cra-p105-students, cra-p105-students | no-match by threshold ✅ |
