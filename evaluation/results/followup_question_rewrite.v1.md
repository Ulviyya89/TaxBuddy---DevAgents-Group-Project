# Follow-up evaluation: question_rewrite.v1

**8/14** follow-ups routed with the expected tool, category and period.

| ID | Follow-up | Tool | Arguments | Result |
| --- | --- | --- | --- | --- |
| M1 | And in October? | spending_summary | `{"start_date": "2026-10-01", "end_date": "2026-10-31", "category": "Groceries"}` | ❌ category 'Groceries' |
| M2 | and groceries? | spending_summary | `{"start_date": null, "end_date": null, "category": "Groceries"}` | ❌ period none to none |
| M3 | What about shopping? | spending_summary | `{"start_date": null, "end_date": null, "category": "Shopping"}` | ❌ period none to none |
| M4 | and dining? | spending_summary | `{"start_date": "2026-09-01", "end_date": "2026-09-30", "category": "Dining"}` | ✅ ok |
| M5 | And entertainment? | spending_summary | `{"start_date": null, "end_date": null, "category": "Entertainment"}` | ❌ period none to none |
| M6 | and in September? | spending_summary | `{"start_date": "2026-09-01", "end_date": "2026-09-30", "category": "Groceries"}` | ❌ category 'Groceries' |
| M7 | How about November? | spending_summary | `{"start_date": "2026-11-01", "end_date": "2026-11-30", "category": "Groceries"}` | ✅ ok |
| M8 | What subscriptions am I paying for? | recurring_payments | `{}` | ✅ ok |
| M9 | How much could I save each month? | savings_suggestions | `{}` | ✅ ok |
| M10 | Who sends it to me? | search_tax_guidance | `{"query": "Who sends me a T2202"}` | ✅ ok |
| M11 | How much did I spend on transport in September 2026? | spending_summary | `{"start_date": "2026-09-01", "end_date": "2026-09-30", "category": "Transport"}` | ✅ ok |
| M12 | and in November? | spending_summary | `{"start_date": "2026-11-01", "end_date": "2026-11-30", "category": "Entertainment"}` | ❌ category 'Entertainment' |
| M13 | Write me a poem about the ocean | none | `{}` | ✅ ok |
| M14 | What's the weather like in Toronto today? | none | `{}` | ✅ ok |
