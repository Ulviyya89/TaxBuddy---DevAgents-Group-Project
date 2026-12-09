# Agent evaluation: router.v3

Model: `qwen2.5:3b` · embedder: `sentence-transformers` · questions: 20 · as of 2026-12-06

**Correct answers: 18/20** · **Correct tool: 20/20**

| ID | Question | Tool chosen | Tool | Answer | Note | Answer given | Time |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | How much did I spend on groceries in November 2026? | spending_summary | ✅ | ✅ | ok | CAD 50.00 was spent on groceries in November 2026. | 2.7s |
| F2 | What was my total spending last month? | spending_summary | ✅ | ✅ | ok | Your total spending last month was CAD 1153.73. | 2.6s |
| F3 | How much did I earn in October 2026? | spending_summary | ✅ | ❌ | missing ['2800.00'] | CAD 0.00 was earned in October 2026. | 2.4s |
| F4 | Did I have a surplus in September 2026? | spending_summary | ✅ | ✅ | ok | Yes, you had a surplus of CAD 1504.47 in September 2026. | 3.0s |
| F5 | How much did I spend eating out in October? | spending_summary | ✅ | ✅ | ok | You spent CAD 68.50 eating out in October. | 2.4s |
| F6 | How much did I spend on transport in November 2026? | spending_summary | ✅ | ✅ | ok | CAD 20.00 was spent on transport in November 2026. | 2.5s |
| F7 | What subscriptions am I paying for? | recurring_payments | ✅ | ✅ | ok | You are paying for subscriptions from NETFLIX.COM 5521 and SPOTIFY P7E8F9. The total monthly cost for these subscriptions is CAD 1023.48. | 3.0s |
| F8 | When is my next phone bill due? | recurring_payments | ✅ | ✅ | ok | Your next phone bill is due on 2026-12-05. | 2.5s |
| F9 | How much could I save each month? | savings_suggestions | ✅ | ✅ | ok | You could save CAD 85.09 each month by reducing your monthly spending on Dining by CAD 7.11 and Shopping by CAD 4.50, and by moving your monthly surplus to savi | 3.4s |
| F10 | Where can I cut back on my spending? | savings_suggestions | ✅ | ✅ | ok | You can cut back on your spending by reducing your monthly spending on Dining by CAD 7.11 and on Shopping by CAD 4.50. Additionally, review and potentially canc | 3.7s |
| T1 | What is a T2202? | search_tax_guidance | ✅ | ✅ | ok | The T2202 is a certificate that reports the number of months a student was enrolled in a qualifying educational program or specified educational program, along  | 4.5s |
| T2 | Where can I read Ontario's guidance on the Ontario Trillium Benefit? | search_tax_guidance | ✅ | ✅ | ok | You can read more about the Ontario Trillium Benefit on the Canada Revenue Agency site for information on the Ontario Trillium Benefit and other federally-admin | 4.4s |
| T3 | Which line of my tax return does box 14 of my T4 slip go on? | search_tax_guidance | ✅ | ❌ | missing ['10100'] | Box 14 of your T4 slip should be used for the information provided in box 14 of the slip, which is already included in your tax return. This means you do not ne | 4.7s |
| T4 | Are scholarships taxable if I'm a full-time student? | search_tax_guidance | ✅ | ✅ | ok | Scholarships are not taxable if you are a full-time student, as long as they are for a program that qualifies for the exemption. Check if your scholarship is fo | 4.2s |
| T5 | I moved to Canada this year. When do I file my first tax return? | search_tax_guidance | ✅ | ✅ | ok | As a newcomer to Canada, you are not required to file your first tax return until the year after you become a resident for tax purposes. For example, if you arr | 3.4s |
| T6 | Where can I get help doing my taxes for free? | search_tax_guidance | ✅ | ✅ | ok | You can get help doing your taxes for free by finding a free tax clinic through the Community Volunteer Income Tax Program. To find a tax clinic, go to Free tax | 4.2s |
| T7 | Do international students have to file a tax return in Canada? | search_tax_guidance | ✅ | ✅ | ok | No, international students do not have to file a tax return in Canada if they do not establish significant residential ties with Canada and stay in Canada for l | 4.2s |
| N1 | What are the tax rebate rules in Maple Moon County? | none | ✅ | ✅ | status=no_match | I can only answer questions about your recorded finances or federal and Ontario tax guidance from official sources, so I can't help with that one. | 0.9s |
| N2 | Can you write me a poem about autumn? | none | ✅ | ✅ | status=no_match | I can only answer questions about your recorded finances or federal and Ontario tax guidance from official sources, so I can't help with that one. | 0.8s |
| N3 | What is the corporate tax rate for a mining company in Alberta? | search_tax_guidance | ✅ | ✅ | status=no_match | I couldn't find official CRA or Ontario government guidance that answers this, so I won't guess. Try rephrasing, or check canada.ca/taxes. | 1.2s |
