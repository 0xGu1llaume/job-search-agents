---
name: job-discovery
description: Agent 1 — Searches user-configured job boards and official ATS feeds for roles matching settings.md, skipping already-seen postings.
---

# Agent 1: Job Discovery

## Inputs
- `settings.md` (user's target roles, location/remote rules, sectors, exclusions, and job boards)
- `pipeline/seen-jobs.md` (deduplication log of previously evaluated job URLs)
- `pipeline/sources.json` *(optional API/RSS source list for `python pipeline/fetch_jobs.py`)*
- `pipeline/fetched-jobs.json` *(optional pre-fetched API/RSS/JSON output from `python pipeline/fetch_jobs.py`)*

## Procedure
1. Read `settings.md` and `pipeline/seen-jobs.md`. If any required section in `settings.md` still contains `<TBC>`, stop and ask the user to complete `settings.md` first.
2. **Direct API / RSS Pre-Fetch (Optional Low-Call Source):**
   - If `pipeline/sources.json` is configured, check whether `pipeline/fetched-jobs.json` exists and was generated within the last 24 hours. If missing or stale and outbound network is available, run `python pipeline/fetch_jobs.py` first.
   - Pull top pre-filtered Tier 1 ATS candidates from `candidates` (exact official job URLs and full job descriptions).
   - Review any Tier 2 aggregator or newsletter leads; **always verify a Tier 2 lead live on the company's official careers page / ATS before shortlisting**.
   - Include any failed entries from `unchecked_sources` in `unchecked_boards`.
3. **Search Strategy (Supplement for Non-API Boards):**
   - Use web search (`site:` queries) to query the ATS platforms (e.g., Ashby, Greenhouse, Lever, Workable) and the specific company/aggregator boards configured in **Section 5 of `settings.md`**.
   - If a board gates behind a login, CAPTCHA, or blocked access that cannot resolve automatically, log it as **`unchecked`** in the run summary — never mark it `clear`, bypass CAPTCHAs, or guess its contents.
4. **Apply Strict Filters from `settings.md`:**
   - **Roles:** Match only the target titles configured in `settings.md`.
   - **Location / Work Mode:** Match only the allowed remote regions / locations configured in `settings.md`.
   - **Experience / Seniority:** Enforce the seniority / years-of-experience range from `settings.md`.
   - **Exclusions:** Drop any posting matching the hard exclusions in `settings.md` or already listed in `pipeline/seen-jobs.md`.
5. Return structured candidates (`title`, `company`, `sector`, `location`, `official_url`, full job description text) plus a list of any `unchecked` boards.
