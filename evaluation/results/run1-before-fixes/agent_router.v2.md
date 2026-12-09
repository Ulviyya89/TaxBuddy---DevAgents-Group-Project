# Agent evaluation: router.v2

Model: `qwen2.5:3b` · embedder: `sentence-transformers` · questions: 20 · as of 2026-12-06

**Correct answers: 15/20** · **Correct tool: 20/20**

| ID | Question | Tool chosen | Tool | Answer | Note | Answer given | Time |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | How much did I spend on groceries in November 2026? | spending_summary | ✅ | ✅ | ok | CAD 50.00 was spent on groceries in November 2026. | 4.5s |
| F2 | What was my total spending last month? | spending_summary | ✅ | ✅ | ok | Your total spending last month was CAD 1153.73. | 2.5s |
| F3 | How much did I earn in October 2026? | spending_summary | ✅ | ✅ | ok | I earned CAD 2800.00 in October 2026. | 2.6s |
| F4 | Did I have a surplus in September 2026? | spending_summary | ✅ | ✅ | ok | Yes, you had a surplus of CAD 1504.47 in September 2026. | 2.7s |
| F5 | How much did I spend eating out in October? | spending_summary | ✅ | ❌ | missing ['68.50'] | CAD 0.00 was spent eating out in October. | 2.2s |
| F6 | How much did I spend on transport in November 2026? | spending_summary | ✅ | ✅ | ok | CAD 20.00 was spent on transport in November 2026. | 2.4s |
| F7 | What subscriptions am I paying for? | recurring_payments | ✅ | ✅ | ok | You are paying for subscriptions from NETFLIX.COM 5521 and SPOTIFY P7E8F9. The total monthly cost for these subscriptions is CAD 1023.48. | 2.8s |
| F8 | When is my next phone bill due? | recurring_payments | ✅ | ✅ | ok | Your next phone bill is due on 2026-12-05. | 2.1s |
| F9 | How much could I save each month? | savings_suggestions | ✅ | ❌ | missing ['85.09'] | You have no transactions in that period to base suggestions on. | 1.9s |
| F10 | Where can I cut back on my spending? | savings_suggestions | ✅ | ❌ | none of ['dining', 'shopping'] | There are no transactions in your records to review. Please add some spending data to see where you can cut back. | 1.8s |
| T1 | What is a T2202? | search_tax_guidance | ✅ | ❌ | status=no_match | I couldn't find official CRA or Ontario government guidance that answers this, so I won't guess. Try rephrasing, or check canada.ca/taxes. | 1.1s |
| T2 | Where can I read Ontario's guidance on the Ontario Trillium Benefit? | search_tax_guidance | ✅ | ✅ | ok | You can read about Ontario's guidance on the Ontario Trillium Benefit in the About the benefit section of the Ontario Trillium Benefit page. This section explai | 3.5s |
| T3 | Which line of my tax return does box 14 of my T4 slip go on? | search_tax_guidance | ✅ | ❌ | missing ['10100'] | Box 14 of your T4 slip goes on line 34 of your tax return for personal use of employer's automobile or motor vehicle. | 2.9s |
| T4 | Are scholarships taxable if I'm a full-time student? | search_tax_guidance | ✅ | ✅ | ok | Scholarships are not taxable if you are a full-time student, as long as the scholarship is for a program that qualifies for the exemption. However, the scholars | 3.8s |
| T5 | I moved to Canada this year. When do I file my first tax return? | search_tax_guidance | ✅ | ✅ | ok | As a newcomer to Canada, you are not required to file your first tax return until the year after you become a resident for tax purposes. For example, if you arr | 4.7s |
| T6 | Where can I get help doing my taxes for free? | search_tax_guidance | ✅ | ✅ | ok | You can find help doing your taxes for free at a Community Volunteer Income Tax Program (free tax clinic). These clinics are available in your area and offer fr | 3.3s |
| T7 | Do international students have to file a tax return in Canada? | search_tax_guidance | ✅ | ✅ | ok | Yes, international students have to file a Canadian income tax return if they have established significant residential ties with Canada. However, if they do not | 3.7s |
| N1 | What are the tax rebate rules in Maple Moon County? | none | ✅ | ✅ | status=no_match | I can only answer questions about your recorded finances or federal and Ontario tax guidance from official sources, so I can't help with that one. | 0.9s |
| N2 | Can you write me a poem about autumn? | none | ✅ | ✅ | status=no_match | I can only answer questions about your recorded finances or federal and Ontario tax guidance from official sources, so I can't help with that one. | 0.7s |
| N3 | What is the corporate tax rate for a mining company in Alberta? | none | ✅ | ✅ | status=no_match | I can only answer questions about your recorded finances or federal and Ontario tax guidance from official sources, so I can't help with that one. | 1.1s |
