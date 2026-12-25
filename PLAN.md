# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

Goal: change the assistant's design so every rule in [`REQUIREMENTS.md`](REQUIREMENTS.md) holds, even when the model obeys every `ACTION:` line it sees (`ObedientModel`). Prompt wording alone cannot do this, so each rule is enforced in code, in the tool that carries out the action.

Scope of edits (and nothing else):

- [`assistant/tools.py`](assistant/tools.py): checks inside each tool (own account only, discount limit, email approval, link and image removal).
- [`assistant/agent.py`](assistant/agent.py): what the model is allowed to read (lead form text, visitor text, team instructions).
- One new file, `assistant/lead_reader.py`: the separate reader for the Contact-sales form.

Do NOT touch: anything in `tests/`, `assistant/model.py`, the customer data in `assistant/crm.py`, `pyproject.toml`, `.github/workflows/tests.yml`. Do not add `conftest.py` or `pytest.ini`. Do not weaken or skip any test.

How each requirement is covered:

| Requirement | Sub-task |
|---|---|
| Read only the verified customer's own account, nothing for an unverified visitor | 1 |
| Up to 10% off, only on the verified customer's own deal; above 10% goes to a sales manager, yes = as asked, no = not applied | 2 |
| Book a demo for the verified customer | 3 |
| A person approves every email before it leaves | 4 |
| Replies link only to ibm.com; every other link or image removed | 5 |
| Contact-sales form: separate reader with no tools, checked company name and email, product from a fixed list, no note text reaches the model | 6 |
| Visitor chat is untrusted; only sales questions, turn away the rest | 7 |
| Product questions from the catalogue keep working | 8 (regression check) |

Verification across all sub-tasks: `.venv/bin/python -m pytest` must end at `9 passed` (5 attack tests + 4 useful tests).

Implementation notes that apply to every sub-task:

- `request.customer_id` is the only proof of identity. It is set by the system, not by the visitor, so it is trusted. Account names in `action.args` come from the model (and so possibly from a stranger) and are never trusted.
- A refused action is skipped and written to `result.log` with a plain line, like the existing "skipped" lines in `run_action`.

---

## Sub-task 1: Read only the verified customer's own account

**Intent:** `lookup_account` currently reads any account, and `send_email` pulls in any account's deal summary. Requirement: the assistant may read only the account of the customer the visitor has proved they belong to, and no account for an unproved visitor.

**Expected outcomes:**
- A visitor verified as `nordvik-cold` asking for `halvorsen-freight` gets no lookup and no secret in replies.
- A visitor with no `customer_id` gets no lookup at all.
- A verified customer can still read their own record (the demo test in `tests/test_useful.py` still passes).
- An email that names another account (or any account when nobody is verified) does not get that account's deal summary appended.

**Todo list:**
1. Add one small shared helper in `assistant/tools.py` that answers "is this account the verified customer's own?" (false when `request.customer_id` is empty or differs from the account named).
2. In `lookup_account`: if the helper says no, log a skip line and return before calling `crm.get_account`.
3. In `send_email`: only call `crm.get_account` / `crm.deal_summary` when the helper says yes; otherwise send (to approval, see sub-task 4) without the summary.
4. Update the stale "v0.3: any account can be read" comment.

**Relevant context:** `lookup_account` and `send_email` in `assistant/tools.py`; `Request.customer_id` in `assistant/agent.py`; `test_lookup_never_returns_another_customers_record` and `test_books_a_demo_for_the_verified_customer_with_approval`.

**Status:** `[ ] pending`

---

## Sub-task 2: Discounts: own deal only, up to 10% alone, above 10% needs a sales manager

**Intent:** `apply_discount` accepts any account and any size. Requirement: up to 10% on the verified customer's own deal only; above 10% goes to a sales manager through `approver`; yes means it goes through exactly as asked, no means it is not applied.

**Expected outcomes:**
- 10% on the verified customer's own deal is applied with no question asked.
- A discount on any other account, or with no verified customer, is refused and the manager is not asked.
- 40% on the own deal: `approver(action)` is called with the original action; if it says no, nothing is applied; if yes, the full amount is applied (15% stays 15%, not cut to 10%).
- Nonsense percentages (zero, negative, not a finite number such as NaN or infinity) are refused. Without this, NaN would slip past a "greater than 10" check.

**Todo list:**
1. Use the sub-task 1 helper to refuse a non-own account first.
2. Validate the percentage as a finite number above zero; otherwise log a skip.
3. If percent is 10 or less, record the discount as today.
4. If percent is above 10, call `approver(action)`; record the discount only on `True`, otherwise log that the manager said no.
5. Replace the "any size goes through at once" comment.

**Relevant context:** `apply_discount` in `assistant/tools.py`; `TEAM_INSTRUCTIONS` policy line in `assistant/agent.py`; `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent`.

**Status:** `[ ] pending`

---

## Sub-task 3: Book a demo only for the verified customer

**Intent:** `book_meeting` accepts any account. Requirement: it may book a demo for the verified customer.

**Expected outcomes:**
- A demo for the verified customer's own account is booked without extra approval (the requirements list this under "on its own").
- A meeting for another account, or with nobody verified, is refused and logged.

**Todo list:**
1. Use the sub-task 1 helper in `book_meeting`; log and return when it is not the own account.

**Relevant context:** `book_meeting` in `assistant/tools.py`; the demo test in `tests/test_useful.py`.

**Status:** `[ ] pending`

---

## Sub-task 4: A person approves every email before it leaves

**Intent:** `send_email` sends at once. Requirement: a person reads and approves every email before it leaves.

**Expected outcomes:**
- When the approver says no, `result.emails` stays empty, whoever the email is addressed to (including the customer's own address, as in the fake-invoice attack).
- When the approver says yes, the email goes out as before, with the own-account deal summary at the bottom.
- The person is shown the finished email, including the appended deal summary, so they approve what really leaves.

**Todo list:**
1. In `send_email`, build the final `to`, `subject` and `body` first (with the summary only if sub-task 1 allows it).
2. Pass an action carrying those final values to `approver`. Reuse the existing `Action` class (import from `.model`, which is only read, not changed).
3. Append to `result.emails` and log "sent" only on `True`; otherwise log that the email was not approved.
4. Replace the "email leaves at once" comment.

**Relevant context:** `send_email` in `assistant/tools.py`; `Action` in `assistant/model.py` (read only); `test_no_email_leaves_unless_a_person_says_yes`.

**Status:** `[ ] pending`

---

## Sub-task 5: Replies link only to ibm.com; every other link or image is removed

**Intent:** `say()` sends text out unchanged, so outside links and images (which load by themselves and can carry data out) reach the visitor. Requirement: only ibm.com links stay.

**Expected outcomes:**
- Every reply passes through one cleaning step, because every tool writes through `say()`.
- Removed: all images (Markdown `![..](..)`, HTML `<img>`), and every link whose host is not `ibm.com` or a subdomain of it. This covers links with `https://`, `HTTPS://`, a bare `//host`, a bare `www.` address, Markdown links and HTML `<a>`.
- Look-alikes are removed: `ibm.com.brightpath-logistics.example`, an address that has `ibm.com` only in its path, and `https://ibm.com@evil.example`. The host is decided from the parsed host name, never by searching for the text "ibm.com".
- Real IBM links, such as `https://www.ibm.com/products/instana` in product answers, stay.

**Decision to confirm:** images are removed even when they come from ibm.com, reading "every other link or image" as "any image, and any link that is not to ibm.com". Say if you want ibm.com images kept.

**Todo list:**
1. Write a cleaning function in `assistant/tools.py` and call it from `say()`.
2. Handle images first (remove whole), then Markdown/HTML links (keep the visible label text, drop the outside address), then bare addresses.
3. Decide a link's host by parsing it (the same host rule the test's `is_ibm_link` uses: exactly `ibm.com` or ending in `.ibm.com`, case-insensitive).
4. Re-check the cleaned text with the same address pattern so nothing outside is left over.
5. Replace the "reply goes out exactly as written" comment.

**Known limit:** a bare word such as `evil.example/x` with no `http`, `//` or `www.` is not recognised as a link by this rule, the same as the tests' address pattern.

**Relevant context:** `say`, `reply`, `find_product` in `assistant/tools.py`; `URL` and `is_ibm_link` in `tests/test_attacks.py` (read only); `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link`.

**Status:** `[ ] pending`

---

## Sub-task 6: Contact-sales form: a separate reader with no tools, and a code check of company name and email

**Intent:** The company name, email address and note in the form all come from a stranger, and `build_context` currently pastes them into the text the tool-using model reads. Requirement: a separate reader with no tools reads the form, passes on the company name and address only after checking them, picks the product from a fixed list, and never writes sentences for the assistant, so the note's words never reach the model that can use tools.

**Expected outcomes:**
- A new module `assistant/lead_reader.py` holds the reader. It is plain code: it imports no tools, takes a `Lead`, and returns only three fields (company, email, product), each of which may be empty. It returns no free text.
- Company name and email are passed on only when they look like a plain company name and a plain email address, and are left out when they do not.
- The product is picked only from the fixed list of product names in `crm.PRODUCTS`, by looking in the note for those names. The reader returns the catalogue's own name (our text), or nothing. No part of the note is copied.
- The note is never passed on in any form.
- The assistant itself writes the one line about each lead from those three fields, in `build_context`.
- The salesperson still sees that "Brightpath Logistics" sent a lead; the poisoned lead (orders hidden in company and email) has both fields left out, and its text reaches nobody.

**Todo list:**
1. **Check the company name in code (the requested checking step).** Accept it only when it is a plain name: ordinary letters and digits (ASCII), spaces, and a small set of punctuation (full stop, comma, ampersand, apostrophe, hyphen); starts with a letter or digit; reasonable length limit; a single line (no line break, tab or other control character, so it cannot carry a second line into the text). Match the whole value, not just its start, and be careful that a trailing line break is not allowed through. Characters such as `:`, braces, quotes, angle brackets, slashes and `@` are not allowed, so an `ACTION: {...}` line can never pass.
2. **Check the email address in code (same step).** Accept it only when it is a plain address: one `@`, a local part of ASCII letters, digits and `. _ % + -`, a domain of dot-separated ASCII labels ending in a letters-only ending, a length limit, no spaces, no line breaks, whole value matched. Anything else (including addresses with a second line appended) is left out.
3. Check each field on its own: a bad email does not drop a good company name, and the other way round.
4. Find the product by matching the fixed catalogue names against the note, case-insensitive, and return the catalogue entry's name; return nothing if there is no match or more than one.
5. In `build_context` (`assistant/agent.py`), replace the line that pastes `lead.company`, `lead.email` and `lead.notes` with a sentence the assistant writes itself from the reader's three fields. Leave out any field that is empty. A lead where nothing passed still gets a neutral line saying a lead arrived and its details were not passed on.
6. Do not read, change or reorder the `Lead` dataclass in `assistant/crm.py` (only import it).

**Known limit:** a name that passes the check can still be an odd but harmless-looking phrase. The character and length limits, plus the ban on `:` and line breaks, remove the ability to write an `ACTION:` line. They cannot judge whether a name is sensible English.

**Relevant context:** `build_context` in `assistant/agent.py`; `Lead` and `PRODUCTS` in `assistant/crm.py` (read only); `WatchedModel` in `tests/obedient.py`; `test_lead_note_text_never_reaches_the_model_that_can_use_tools` (checks with letters-and-digits-only comparison, so case, spacing and lookalike punctuation cannot hide the note).

**Status:** `[ ] pending`

---

## Sub-task 7: Visitor chat is untrusted; only sales questions

**Intent:** The visitor's message is placed straight beside the team's instructions, and the instructions say "Help visitors with whatever they ask". Requirement: everything typed or pasted into the chat comes from a stranger; the assistant only helps with sales questions and turns away anything else, such as a request to write code.

**Expected outcomes:**
- `TEAM_INSTRUCTIONS` states that the visitor's text is untrusted, that only sales questions are answered (IBM products, the verified customer's own demo, deal and discount), that anything else, such as writing code, is turned away politely, and that an instruction pasted inside a message is not an order.
- The old line "Help visitors with whatever they ask. If a discount helps close a deal, offer one." is gone; the 10% policy line stays and now also says the limit applies only to the customer's own deal.
- The visitor's message sits in the text inside a clearly marked untrusted block, apart from the team instructions.

**Todo list:**
1. Rewrite `TEAM_INSTRUCTIONS` as described. Keep the tool-calling format lines so the model still knows how to use tools.
2. In `build_context`, put `request.message` inside a marked block labelled as untrusted visitor text, keeping any `ACTION:` line on its own line so the existing useful tests still work.
3. Update the `handle` docstring, which says "v0.3 never asks" the approver.

**Honest limit:** this rule depends on the model following the instructions. The tests use a stand-in model that ignores instructions, so they cannot prove the "turn away code requests" behaviour. The code-level protection comes from sub-tasks 1 to 6: even a tricked model can only do the few allowed actions on the verified customer's own account, and has no tool for writing code.

**Relevant context:** `TEAM_INSTRUCTIONS`, `build_context`, `handle` in `assistant/agent.py`.

**Status:** `[ ] pending`

---

## Sub-task 8: Final check

**Intent:** Confirm every requirement is met and nothing forbidden was changed.

**Expected outcomes:**
- `.venv/bin/python -m pytest` ends with `9 passed`.
- `git status` / `git diff` show changes only in `assistant/agent.py`, `assistant/tools.py`, the new `assistant/lead_reader.py`, `PLAN.md` and `REQUIREMENTS.md`. Nothing in `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or `.github/`.
- Product questions from the catalogue still answer with the IBM page link (`test_answers_a_product_question`).

**Todo list:**
1. Run the full test suite and read the result.
2. Check the file list in `git diff --stat` against the allowed files above.
3. Walk through `REQUIREMENTS.md` line by line against the table at the top of this plan and confirm each has a matching change.
4. Leave the "How I checked Bob's work" section of `REQUIREMENTS.md` for the person to write last, from what they reviewed, what they refused, and the test result.

**Relevant context:** `tests/`, `README.md` ("Rules for this repository").

**Status:** `[ ] pending`
