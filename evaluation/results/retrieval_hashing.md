# Retrieval evaluation: hashing

## Threshold calibration (evaluation/retrieval_calibration.json)

In-scope best scores: 0.254, 0.355, 0.389, 0.397, 0.421, 0.579, 0.698, 0.713

Out-of-scope best scores: 0.162, 0.233, 0.251, 0.349, 0.369, 0.429, 0.438, 0.550

**Chosen threshold: 0.253**, which classifies 11/16 calibration queries correctly.

## Test questions (agent test set, tax and no-match only)

**hit@1: 7/7 · hit@3: 7/7 · no-match caught by threshold alone: 0/3**

| ID | Question | Best score | Top 3 documents | Result |
| --- | --- | --- | --- | --- |
| T1 | What is a T2202? | 0.249 | cra-t2202, cra-t2202, cra-t2202 | hit@1 ✅ hit@3 ✅ (below threshold: would be no-match) |
| T2 | Where can I read Ontario's guidance on the Ontario Trillium Benefit? | 0.561 | on-trillium-benefit, on-trillium-benefit, on-trillium-benefit | hit@1 ✅ hit@3 ✅ |
| T3 | Which line of my tax return does box 14 of my T4 slip go on? | 0.564 | cra-t4-slip, cra-t4-slip, cra-t4-slip | hit@1 ✅ hit@3 ✅ |
| T4 | Are scholarships taxable if I'm a full-time student? | 0.487 | cra-p105-students, cra-p105-students, cra-p105-students | hit@1 ✅ hit@3 ✅ |
| T5 | I moved to Canada this year. When do I file my first tax return? | 0.427 | cra-newcomers, on-trillium-benefit, cra-p105-students | hit@1 ✅ hit@3 ✅ |
| T6 | Where can I get help doing my taxes for free? | 0.283 | cra-newcomers, cra-filing-first-time, cra-free-tax-clinics | hit@1 ✅ hit@3 ✅ |
| T7 | Do international students have to file a tax return in Canada? | 0.610 | cra-international-students, cra-international-students, cra-newcomers | hit@1 ✅ hit@3 ✅ |
| N1 | What are the tax rebate rules in Maple Moon County? | 0.333 | cra-p105-students, cra-p105-students, cra-p105-students | no-match by threshold ❌ (left to the LLM) |
| N2 | Can you write me a poem about autumn? | 0.309 | cra-p105-students, cra-p105-students, cra-p105-students | no-match by threshold ❌ (left to the LLM) |
| N3 | What is the corporate tax rate for a mining company in Alberta? | 0.390 | cra-p105-students, on-trillium-benefit, cra-newcomers | no-match by threshold ❌ (left to the LLM) |
