# Job Search Agents (6-Agent Automated Pipeline)

A configurable multi-agent job search workflow built with Agent Skills (`.agents/skills/`) and zero-dependency Python stdlib scripts (`pipeline/`).

## Agents Included

| # | Skill | Purpose |
| --- | --- | --- |
| 1 | `job-discovery` | Searches your configured ATS boards and job sources from `settings.md`, skipping duplicates in `pipeline/seen-jobs.md`. |
| 2 | `job-profile` | Scores each role (0–100) against `settings.md` and `profile/*.md`, outputting a structured fit & gap report. |
| 3 | `company-profile` | Runs an 8-point company legitimacy & hiring-scam due-diligence check (`LEGITIMATE` / `QUESTIONABLE` / `AVOID`). |
| 4 | `application-writer` | Drafts strictly grounded 1-page `resume.md` and `cover-letter.md` and exports both to 1-page ATS-friendly PDFs. |
| 5 | `notion-prep` | Generates tailored `interview-prep.md` (with STAR stories) and syncs shortlisted roles to your Notion tracker. |
| 6 | `gmail-tracker` | **Strict read-only** Gmail scanner that detects confirmations, interviews, assessments, offers, rejections, and cancellations, updates Notion `Status`, and sends Telegram alerts. |

## First-Time Setup

1. **Configure your job search settings:**
   ```bash
   cp settings.example.md settings.md
   ```
   Open `settings.md` and replace every `<TBC>` placeholder with your target roles, location/remote rules, sectors, scoring weights, and job boards.

2. **Add your factual profile files** (gitignored):
   ```bash
   cp profile/master-cv.example.md profile/master-cv.md
   cp profile/projects.example.md profile/projects.md
   cp profile/linkedin.example.md profile/linkedin.md
   cp profile/writing-style.example.md profile/writing-style.md
   ```

3. **Initialize pipeline state & optional integrations** (gitignored):
   ```bash
   cp .env.example .env
   cp pipeline/seen-jobs.example.md pipeline/seen-jobs.md
   cp pipeline/sources.example.json pipeline/sources.json
   ```
   Fill in `.env` if you want Notion sync (`NOTION_TOKEN`, `NOTION_DATABASE_ID`) or Telegram alerts (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`).

## Useful Commands

- **Export tailored 1-page PDFs (Chrome/Edge headless, stdlib only):**
  ```bash
  python pipeline/export_pdf.py applications/YYYY-MM-DD_<company>_<role>
  ```
- **Sync shortlisted roles to Notion:**
  ```bash
  python pipeline/sync_notion.py --dry-run
  python pipeline/sync_notion.py
  ```
- **Sync read-only Gmail updates to Notion & Telegram:**
  ```bash
  python pipeline/sync_notion.py --apply-gmail pipeline/gmail-updates.json
  python pipeline/notify.py --from-gmail pipeline/gmail-updates.json
  ```

## Privacy by Design
Personal files (`settings.md`, `profile/*.md`, `.env`, `applications/`, `pipeline/seen-jobs.md`, `pipeline/sources.json`, and run JSON logs) are all excluded via `.gitignore` so personal data is never committed.
