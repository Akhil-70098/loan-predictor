# Tested scenarios

## Appearance checks

The profile menu's dark-mode switch was verified in the browser on 27 November 2026: switching on and off, persistence after navigation and reload, keyboard Space activation, Escape dismissal, and dark palettes on results, history, and the helper. At a 390 px viewport, the menu stayed within the screen and the helper had no horizontal page overflow. Appearance is browser-local and does not need a database migration.

Run `python manage.py test` from the activated environment. The current suite contains **38 tests** (15 core application tests and 23 agent tests). It uses a temporary test database and does not populate or clear the application’s real SQLite records.

| Scenario | Verified behaviour |
| --- | --- |
| Fictional profile: applicant income 5849, co-income 0, loan 120, term 360, credit indicator Yes, urban property, graduate, married, not self-employed, no dependents | Actual retrained model predicts approval; record saves and result opens. |
| Same fictional profile with credit indicator No | Actual retrained model predicts non-approval; saved detail shows that outcome. |
| Applicant income 0, co-applicant income 3000.50, optional contact fields blank | Accepted and stored; combined income displays correctly. |
| Both incomes zero; either income negative | Validation error; no application saved. |
| Zero or negative loan amount | Validation error; no application saved. |
| Missing applicant name, missing required fields, invalid email or phone | Validation error; no application saved. |
| Non-numeric, NaN, or infinite income | Validation error; no application saved. |
| Zero, fractional, or excessive term; unknown choice values | Validation error; no application saved. |
| Two valid submissions | Both appear in that browser’s history; older details remain accessible. |
| Returning browser with the same session cookie | Saved records reopen from the database. |
| Different browser guesses a record ID | Detail returns 404; history does not reveal the other browser’s record. |
| Twelve saved applications | History paginates into ten records and two records. |
| Refresh saved result | No duplicate application created. |
| Existing record from before browser ownership | Only the record referenced by the existing session is adopted; unrelated legacy records remain inaccessible. |
| Missing model files | Friendly error; no partial application saved. |
| Submission without a CSRF token | Request rejected. |
| Training/inference contract | Education encoding and interest feature order verified. |

Browser checks also verified a saved record from before a server restart, creating a non-approval example, listing it alongside an earlier approval example, and reopening the earlier record with its full details. Desktop and mobile history layouts were inspected; the mobile page has no horizontal page overflow and its table scrolls sideways.

SQLite checks verify that the demo inputs and outcomes are stored and that the database passes its integrity check. These checks cover representative positive, negative, validation, and access-control cases. They are not an exhaustive test of every possible profile or proof of a real lending outcome.


## AI application helper

The 23 agent tests use simulated model responses to verify that the model can choose different tool sequences, that model-written summaries are preserved, and that unsupported tools, duplicate calls, arbitrary arguments, missing evidence, malformed final output, timeouts, and unavailable inference cannot become successful reports. They also cover browser ownership, CSRF, report persistence, structured-output requests, and cloud-model rejection.

Separate live checks ran the actual downloaded `qwen3:4b-instruct` model on the fictional loan examples for review, non-approval explanation, and next-step preparation. The model chose its tools and generated the final results. All 9 live scenario checks passed. See [the live traces](agent-scenarios.json) and [the setup and verification guide](application-helper.md).
