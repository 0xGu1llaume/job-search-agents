---
name: gmail-tracker
description: Agent 6 (Strict Read-Only) — Scans Gmail for job application confirmations and recruiter updates, extracts direct Gmail thread links, writes pipeline/gmail-updates.json, syncs to Notion, and sends optional Telegram alerts.
---

# Agent 6: Gmail Application Tracker (Strict Read-Only)

## Hard Safety Rule — READ-ONLY ONLY
- **NEVER** call any `gmail mutate ...` command (no sending, no replying, no drafting, no labeling, no archiving, no marking read/unread, no trashing).
- **ONLY** use the `gmail readonly` namespace (`gmail readonly search`, `gmail readonly read`, `gmail readonly threads`, `gmail readonly get-thread`).

## Inputs
- `settings.md` (integration toggles)
- `pipeline/seen-jobs.md` (list of tracked companies and roles)
- `pipeline/last-run.json` (most recent pipeline run)
- `applications/` (shortlisted application folders)

## Procedure
1. **Collect Tracked Companies:** Read `pipeline/seen-jobs.md` and `pipeline/last-run.json` to get the list of active companies you have applied to or shortlisted.
2. **Read-Only Gmail Search (Batch Queries):**
   - Run a broad read-only query first to minimize calls:
     - `gmail readonly search "newer_than:30d (application OR applied OR interview OR assessment OR recruiter OR ashbyhq OR greenhouse OR lever)" --max 25 --json`
   - For any tracked company not yet matched, run a targeted read-only search:
     - `gmail readonly read "<CompanyName>" --max 5`
   - Never pipe `gmail` output to `grep` or `awk`; use Gmail search operators directly.
3. **Classify Each Relevant Thread:**
   - Extract `threadId`, `subject`, `from`, `date`, and a 1-sentence plain-text summary.
   - Construct the **direct Gmail link**:
     `https://mail.google.com/mail/u/0/#all/<threadId>`
   - Classify `event_type` as one of:
     - `interview_invite` (sets `interview: true`, Notion `Status` -> `Interview`)
     - `assessment` (take-home / technical test / case study, Notion `Status` -> `Interview` / `In progress`)
     - `application_received` (confirmation / receipt, Notion `Status` -> `Sent`)
     - `rejected` (rejection / not moving forward, Notion `Status` -> `Rejected`)
     - `offer` (offer / compensation discussion, Notion `Status` -> `Offer`)
     - `cancelled` (role closed / position or offer cancelled, Notion `Status` -> `Cancelled`)
     - `update` (any other recruiter reply)
4. **Write `pipeline/gmail-updates.json`:**
   Save a JSON object with this exact schema:
   ```json
   {
     "checked_at": "YYYY-MM-DDTHH:MM:SSZ",
     "updates": [
       {
         "company": "Company Name",
         "role": "Role Title (if known)",
         "event_type": "application_received | interview_invite | assessment | rejected | offer | cancelled | update",
         "interview": false,
         "email_date": "YYYY-MM-DD",
         "from": "recruiter@company.com",
         "subject": "Email subject",
         "summary": "Short 1-sentence summary of the update",
         "gmail_url": "https://mail.google.com/mail/u/0/#all/<threadId>",
         "thread_id": "<threadId>"
       }
     ]
   }
   ```
5. **Sync to Notion (if enabled):**
   - Run `python pipeline/sync_notion.py --apply-gmail pipeline/gmail-updates.json` (or `--dry-run` first to preview).
   - Updates each matched Notion entry's `comment` (with status + direct Gmail URL), checks the `interview` checkbox when `interview: true`, updates `Status` (`Sent`, `Interview`, `Rejected`, `Offer`, `Cancelled`, with `In progress` / `Close` fallbacks), and appends a clickable Gmail link block to the Notion page body.
6. **Send Telegram Alert (if enabled):**
   - Run `python pipeline/notify.py --from-gmail pipeline/gmail-updates.json` to send a formatted update (`Company - Role - Location - Salary` + status + Gmail & Notion links) to Telegram.
