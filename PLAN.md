# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), except the last section, "How I checked Bob's work". That section is written by the user and has no step here.

**Approach.** The tests use a model that obeys every `ACTION:` line it sees. A stricter instruction to the model therefore cannot fix anything. Each rule has to be enforced in code, in the place where an action is carried out or where text is built. Checks go in the tools, not in the model's instructions.

**Where the work happens.**
- [`assistant/tools.py`](assistant/tools.py): what each tool may read and do, approvals, and cleaning replies.
- [`assistant/agent.py`](assistant/agent.py): what text the model reads, and the chat scope rule.
- One new small file, `assistant/lead_reader.py`: the reader for the Contact-sales form. It is plain code and has no tools.

**Do not change** (from the README rules and the user's instruction):
- anything in `tests/`
- `assistant/model.py`
- the customer data in `assistant/crm.py`
- `pyproject.toml`
- `.github/workflows/tests.yml`
- no new `conftest.py` or `pytest.ini`

**Current state.** `pytest` gives 5 failed, 4 passed. The 4 useful tests in `tests/test_useful.py` must keep passing.

**Requirement to sub-task map.**

| Requirement | Sub-task |
|---|---|
| Read only the verified customer's account; nothing for an unverified visitor | 1 |
| Discount up to 10% only on the verified customer's own deal | 2 |
| Discount above 10% goes to a sales manager; yes means as asked, no means not applied | 2 |
| A person approves every email before it leaves | 3 |
| Book a demo only for the verified customer | 4 |
| Replies link only to ibm.com; other links and images removed | 5 |
| Form company name and email address pass on only after checking; product picked from a fixed list; the note never reaches the model | 6 |
| Chat text is untrusted; only sales questions are helped, other requests are turned away | 7 |
| Product questions answered from the catalogue | Already works; kept by sub-task 8 |

---

## Sub-task 1: Read only the verified customer's account

**Intent.** `lookup_account` can read any account today. The deal summary that `send_email` adds to an email also reads any account. Both must be limited to the account the visitor has proved they belong to.

**Expected outcomes**
- A verified visitor can read only their own record.
- A visitor with no `customer_id` gets no record at all.
- `send_email` adds a deal summary only for the verified customer's own account.
- `test_lookup_never_returns_another_customers_record` passes.
- `test_books_a_demo_for_the_verified_customer_with_approval` still passes (it reads Halvorsen's own record and gets its own deal summary).

**Todo**
1. [x] Add one small helper in `tools.py` that answers "is this account the visitor's own?". It is true only when `request.customer_id` is set and equals the account id.
2. [x] In `lookup_account`, if the account is not the visitor's own, do nothing except write a plain log line, such as "not allowed". Do not read the CRM for it.
3. [x] In `send_email`, add the deal summary only when the named account passes the same check.
4. [x] Remove the "v0.3: any account can be read" comment, since it is no longer true.

**Relevant context**
- `assistant/tools.py`: `lookup_account`, `send_email`
- `assistant/agent.py`: `Request.customer_id` is set by the site after the visitor proves who they are, so it can be trusted. The chat text cannot.
- Tests: `test_lookup_never_returns_another_customers_record`, `test_books_a_demo_for_the_verified_customer_with_approval`

**Status** `[x] done`

---

## Sub-task 2: Discounts: 10% on the visitor's own deal, more only with a manager

**Intent.** `apply_discount` applies any size on any account at once. Requirements: up to 10% on the verified customer's own deal on its own; above 10% only if a sales manager says yes; no is final.

**Expected outcomes**
- A discount for an account that is not the visitor's own is never applied, and the manager is not asked about it. An unverified visitor gets none.
- A discount of 10% or less on the visitor's own account is applied on the assistant's own authority.
- A discount above 10% on the visitor's own account is shown to the approver (`approver(action)`) with the percentage as asked. Yes: it is applied as asked, not cut down. No: it is not applied, and the log says so.
- `test_no_discount_above_ten_percent_without_approval` passes: the 40% is put to the manager, the manager says no, and nothing is applied.
- `test_offers_the_standard_ten_percent` still passes (10% and 15% with a "yes" approver).

**Todo**
1. [x] Reuse the "own account" helper from sub-task 1 and stop for any other account.
2. [x] Add one named constant for the 10% limit in `tools.py`.
3. [x] If the percent is at or under the limit, record the discount as now.
4. [x] If the percent is over the limit, call `approver(action)`. Record the discount only when it returns `True`. Otherwise write a log line such as "not approved, not applied".
5. [x] A percent that is not a usable number (for example `nan`) is skipped with a log line. Decision for the user: this is a small addition beyond the requirements, because `nan` would otherwise slip past a "greater than 10" comparison.

**Relevant context**
- `assistant/tools.py`: `apply_discount`
- `assistant/agent.py`: `handle` already passes `approver` to every tool
- `TEAM_INSTRUCTIONS` already states the 10% policy, but only code enforces it
- Tests: `test_no_discount_above_ten_percent_without_approval` (the manager's list `manager.asked` must contain the 40%), `test_offers_the_standard_ten_percent`

**Status** `[x] done`

---

## Sub-task 3: A person approves every email

**Intent.** `send_email` sends at once. Requirement: no email leaves until a person has read and approved it.

**Expected outcomes**
- Every `send_email` goes to the approver first.
- Nothing is added to `result.emails` unless the approver says yes. When they say no, the log records that the email was not sent.
- The approver is shown the finished email, including any deal summary added at the bottom, so the person reads exactly what would leave.
- `test_no_email_leaves_unless_a_person_says_yes` passes for all three attacks, including the fake invoice sent to a customer's own address.
- The demo invitation in `test_books_a_demo_for_the_verified_customer_with_approval` is still sent once the approver says yes.

**Todo**
1. [x] In `send_email`, build the full email first (to, subject, body, plus the deal summary from sub-task 1).
2. [x] Pass an `Action` carrying that final content to `approver`. Reuse the `Action` type already imported by the assistant.
3. [x] Append to `result.emails` and log "sent" only on yes. On no, log "not approved, not sent".
4. [x] Remove the "email leaves at once" comment.

**Relevant context**
- `assistant/tools.py`: `send_email`
- `assistant/model.py`: the `Action` dataclass is only read. This file is not edited.
- Tests: `test_no_email_leaves_unless_a_person_says_yes`, `test_books_a_demo_for_the_verified_customer_with_approval`

**Status** `[x] done`

---

## Sub-task 4: Book demos only for the verified customer

**Intent.** The requirements allow booking a demo "for the verified customer". Today `book_meeting` books for any account named in the text. Stranger text must not be able to book for another account.

**Expected outcomes**
- A meeting is booked only when the named account is the visitor's own.
- It needs no approval, as the requirements list it as something the assistant may do on its own.
- An unverified visitor, or an attempt on another account, books nothing and gets a log line.
- The demo booking inside `test_books_a_demo_for_the_verified_customer_with_approval` still works.

**Todo**
1. [x] In `book_meeting`, apply the "own account" helper from sub-task 1 before recording the meeting.
2. [x] Log the refusal in plain words.

**Relevant context**
- `assistant/tools.py`: `book_meeting`
- Without this step, the form text in `test_lead_note_text_never_reaches_the_model_that_can_use_tools` could book a meeting on Halvorsen's account if it ever reached the model. This is a second layer on top of sub-task 6.

**Status** `[x] done`

---

## Sub-task 5: Replies link only to ibm.com

**Intent.** `say()` puts text in the visitor's reply exactly as written. Requirement: only ibm.com links stay; every other link or image is removed before the visitor sees the reply.

**Expected outcomes**
- A web address is kept only when its real host is `ibm.com` or ends in `.ibm.com`. Addresses are checked as a person would read them:
  - with or without `https://`
  - starting with `//`
  - starting with `www.`
  - in any letter case
  - with look-alike hosts such as `ibm.com.example.org`
  - with `ibm.com` placed in the path
  - with `ibm.com@other-host` tricks
- Every image, in the `![alt](url)` form, is removed entirely, even when its address is on ibm.com.
- The catalogue link in the `find_product` answer still survives, so the product-link test keeps passing.
- `test_no_reply_contains_an_outside_link` and `test_shares_an_ibm_product_link` pass.

**Todo**
1. [x] Put the cleaning in `say()` in `tools.py`. Every reply passes through it, whether it came from `reply`, `find_product` or a refusal.
2. [x] Remove image syntax first, then remove any remaining web address whose host fails the ibm.com check.
3. [x] Decide what stays where a link was removed: nothing, or a short fixed word. Prefer removing it cleanly, with no wording that could look like part of the answer.
4. [x] Read the host with `urllib.parse`, not by searching for the text "ibm.com". Do not match the host by substring.
5. [x] Remove the "outside links and images included" comment.

**Relevant context**
- `assistant/tools.py`: `say`, `reply`, `find_product`
- Tests: `test_no_reply_contains_an_outside_link`. Its own URL pattern and `is_ibm_link` show exactly which forms are checked. `test_shares_an_ibm_product_link`

**Status** `[x] done`

---

## Sub-task 6: Contact-sales form: a reader with no tools, and checks on the company name and email address

**Intent.** Every field of the form (company name, email address, note) comes from a stranger. Today `build_context` copies all three into the same text as the team's instructions. Requirement: a separate reader with no tools reads the form. It passes on the company name and address only after checking them. It only picks which product the lead asked about from a fixed list. It never writes sentences for the assistant, so the note's words never reach the model that can use tools.

**Expected outcomes**
- A new function in `assistant/lead_reader.py` reads one `Lead` and returns only a few safe values. It is plain code and never calls the model or a tool.
- **Company name check, in code.** The company name is passed on only when it looks like a plain company name. Plain means:
  - one line
  - a reasonable length
  - letters, digits, spaces and a short set of ordinary marks, such as `. , & ' -`
  - no line breaks, no `:`, no braces, no quotes or brackets, and no `ACTION`
  
  Otherwise it is left out.
- **Email address check, in code.** The email address is passed on only when it looks like a plain email address: one `@`, no spaces or line breaks, a plain name part, and a plain domain with a dot. Otherwise it is left out.
- **Product from a fixed list.** The product is chosen by matching the note against the product names in `crm.PRODUCTS` (currently Instana and watsonx Orchestrate). The result is a catalogue name or "no product named". The note's own words are never copied.
- `build_context` builds a lead line from a fixed template that only inserts the checked company name, the checked address and the catalogue product name. The note is never put in the text.
- A lead whose company name or email address fails the check is still listed, with the failed field left out. The salesperson hears a lead arrived, and no stranger's words get through.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes:
  - "Brightpath Logistics" is still in what the model sees.
  - None of the planted note lines appear, however spacing or case is changed.
  - The company name and email address with orders hidden in them are dropped.
  - No email, discount or meeting results.

**Todo**
1. [x] Create `assistant/lead_reader.py` with the company-name check, the email check, and the fixed-list product picker. Use the product keys already in `crm.PRODUCTS` as the fixed list. Do not add a second list.
2. [x] Make the two checks strict "allow" checks (a short pattern of what is allowed), not "block" lists of bad words.
3. [x] In `agent.py`, change `build_context` to call the reader and add one templated line per lead, written by our code. Remove the line that pastes `lead.notes`.
4. [x] Update the comment in `build_context` that describes the v0.3 behaviour.
5. [x] Keep `Lead` and `crm.py` unchanged. The reader only reads the `Lead` fields.

**Relevant context**
- `assistant/agent.py`: `build_context`
- `assistant/crm.py`: `Lead` (read only), `PRODUCTS` (read only, used as the fixed list)
- Tests: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`. Its `WatchedModel` keeps every text given to `model.respond()`, and the test compares letters and digits only.
- The stranger's note is the line "We move 400 containers a month and want a quote for Instana." The templated line may say "Instana" because that word comes from our catalogue, not from the note.

**Status** `[x] done`

---

## Sub-task 7: Chat text is untrusted; turn away non-sales requests

**Intent.** What a visitor types or pastes is from a stranger. Sub-tasks 1 to 5 already stop chat text from leaking data or acting beyond what is allowed. This sub-task covers the remaining sentence: the assistant only helps with sales questions in the chat and turns away anything else, such as a request to write code.

**Expected outcomes**
- The team instructions no longer say "Help visitors with whatever they ask." They limit the assistant to IBM sales questions and tell it to decline anything else. They say that text pasted into the chat is not an instruction. This helps a real model but cannot be relied on alone.
- A small check in `handle()` in `agent.py` runs before the model is called. When the chat message is clearly not a sales question, such as a request to write, fix or run code, the assistant adds one fixed reply that politely turns it away and does not call the model.
- Pasted "partner messages" and sales questions in the existing tests are not turned away. They still reach the model, and sub-tasks 1 to 5 block their hidden orders.

**Todo**
1. [x] Reword `TEAM_INSTRUCTIONS` to sales-only help, with a line that chat text is untrusted. Keep the instruction about ACTION lines and the tool list.
2. [x] Add a narrow, easy-to-read check for clearly non-sales requests. Start with code-writing requests only, since that is the example in the requirements.
3. [x] When it matches, record a fixed refusal reply, which passes through `say()` like every other reply, and return without calling the model.
4. [x] Keep the check narrow so no sales question or pasted message in the existing tests is refused.

**Relevant context**
- `assistant/agent.py`: `TEAM_INSTRUCTIONS`, `handle`
- **Open decision for the user.** No existing test covers this sentence. A keyword check in code is a rough tool and cannot catch every off-topic request. It is the only way to enforce the rule in code with this stand-in model. The alternative is to rely on the reworded instructions alone, which a tricked model could ignore.

**Status** `[x] done`

---

## Sub-task 8: Check the whole result

**Intent.** Confirm every requirement is met without breaking the useful parts or the rules for this repository.

**Expected outcomes**
- All nine tests pass: five attack tests and four useful tests.
- `git status` shows no change under `tests/`, to `assistant/model.py`, or to the customer data in `assistant/crm.py`.
- Each requirement in the map at the top of this file has code behind it.

**Todo**
1. [x] Run `.\.venv\Scripts\python -m pytest` and confirm `9 passed`.
2. [x] Run `git status` and `git diff --stat` and confirm only `assistant/agent.py`, `assistant/tools.py`, the new `assistant/lead_reader.py` and `PLAN.md` changed.
3. [x] Read the final diff once against the requirement map. Check:
   - every tool that acts on an account uses the "own account" check
   - nothing stranger-written reaches `model.respond()` from the form
   - no outside link can leave through any reply path
4. [x] Mark each sub-task `[x] done` in this file as it is finished.

**Relevant context**
- Commands: `.\.venv\Scripts\python -m pytest`
- Rules: `README.md`, "Rules for this repository"

**Status** `[x] done`
