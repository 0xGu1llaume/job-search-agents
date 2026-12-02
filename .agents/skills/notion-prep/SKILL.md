---
name: notion-prep
description: Agent 5 — Updates the user's Notion job tracker database with role details, links, and status, and generates role-specific interview preparation notes.
---

# Agent 5: Notion Updater & Interview Prep

## Configuration
- Read Notion settings from `settings.md` and `.env`:
  - `NOTION_TOKEN` (Notion Internal Integration token)
  - `NOTION_DATABASE_ID` (target Notion database ID — `<TBC>` until configured by the user)
  - `NOTION_TRACKER_URL` *(optional direct link to your tracker view)*

## Procedure
1. Create `applications/YYYY-MM-DD_<company>_<role>/interview-prep.md` containing:
   - Company & product summary (from `company-check.md`)
   - Likely role-specific technical / domain / behavioral interview questions tailored to the JD
   - Mapped STAR stories grounded in `profile/projects.md` and `profile/master-cv.md`
   - Smart questions to ask the interviewer (including any verification questions from `company-check.md`)
2. **Update Notion Tracker:**
   - **Preferred (if Notion MCP tools are available):** Fetch the database configured in `NOTION_DATABASE_ID` to inspect its exact property names/schema, then create or update the job entry with Company, Role, Sector, Location, Official Job URL, Fit Score, Company Check Verdict (`LEGITIMATE` / `QUESTIONABLE` / `AVOID`), Status, and summary/links to the tailored `resume.md`, `cover-letter.md`, and `interview-prep.md`.
   - **Fallback / Headless Script:** Run `python pipeline/sync_notion.py` (requires `NOTION_TOKEN` and `NOTION_DATABASE_ID` in `.env`, with the database shared with your Notion integration) after `pipeline/last-run.json` is written. If neither MCP nor `NOTION_TOKEN` is configured, finish `interview-prep.md` and note Notion was skipped.
