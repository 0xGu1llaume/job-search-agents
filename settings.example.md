# Job Search Agents — User Settings

> **First-time setup:** Copy this file to `settings.md` (gitignored) and replace every `<TBC>` placeholder with your own details. All 6 agents read `settings.md` as their single source of truth.

---

## 1. Candidate Identity & Resume Naming
- **Full Name:** `<TBC>`
- **Resume Filename Prefix:** `<TBC>` *(e.g. `lastname` -> produces `resume-lastname-<Company>_<RoleInitials>.pdf`; leave as `candidate` if unsure)*
- **Current Location & Timezone:** `<TBC>` *(e.g. `City, Country (UTC-5)`)*
- **Work Authorization / Eligible Regions:** `<TBC>` *(e.g. `EU citizen`, `US authorized`, `Global remote contractor`)*

---

## 2. Target Roles & Seniority
- **Target Job Titles:**
  - `<TBC>` *(e.g. Product Manager, Software Engineer, Data Analyst)*
  - `<TBC>`
- **Seniority / Experience Range:** `<TBC>` *(e.g. `0-3 years`, `Mid-level`, `Senior 5+ years`)*
- **Hard Exclusions (auto-skip):**
  - `<TBC>` *(e.g. unpaid internships, specific industries, languages you don't speak, onsite-only roles)*

---

## 3. Location & Remote Preferences
- **Work Mode:** `<TBC>` *(e.g. `Full-remote only`, `Hybrid`, `Onsite in <City>`)*
- **Allowed Remote Regions:** `<TBC>` *(e.g. `Global`, `EMEA`, `North America`, `<Country>`)*
- **Excluded Regions:** `<TBC>` *(e.g. `US-only W-2`, `On-site outside <City>`)*

---

## 4. Target Sectors & Fit Scoring Rubric (0–100)
- **Primary Priority Sectors (highest bonus):** `<TBC>` *(e.g. `B2B SaaS`, `AI`, `ClimateTech`, `Healthcare`)*
- **Secondary Acceptable Sectors:** `<TBC>`
- **Scoring Weights (total = 100):**
  - Role & Skill Match: `0-40`
  - Sector Priority Bonus: `0-25`
  - Project & Experience Evidence: `0-25`
  - Location / Work Mode Fit: `0-10`
- **Shortlist Pass Threshold:** `70` *(roles >= threshold AND location eligible pass to application drafting)*

---

## 5. Job Sources & Target Boards
> Also mirror API-enabled boards in `pipeline/sources.json` (copy from `pipeline/sources.example.json`).

- **Tier 1 — Official Company ATS Boards (Ashby, Greenhouse, Lever, Workable, etc.):**
  - `<TBC — Company Name>`: `<TBC — Official Careers / ATS URL>`
  - `<TBC — Company Name>`: `<TBC — Official Careers / ATS URL>`
- **Tier 2 — Aggregators / Ecosystem Boards (always verify live on official ATS before shortlisting):**
  - `<TBC — Aggregator / Newsletter / Niche Board URL>`
  - `<TBC — Aggregator / Newsletter / Niche Board URL>`
- **Tier 3 — Watchlist / Direct Career Pages:**
  - `<TBC — Company Careers URL>`

---

## 6. Resume & Cover Letter Rules
- **Page Limit:** `1 page` (strict for both resume and cover letter)
- **Resume Word Target:** `~450-550 words`
- **Cover Letter Length:** `3-4 short paragraphs (~200-300 words)`
- **Formatting / Tone Rules:** `<TBC>` *(e.g. `Avoid em-dashes`, `Concise metric-driven bullets`, `Plain English`)*

---

## 7. Integrations (Optional)
> Store API tokens and IDs in `.env` (copy from `.env.example`) — never commit `.env` or personal IDs to Git.

- **Notion Tracker:** `<TBC — Enabled / Disabled>`
  - Set `NOTION_TOKEN`, `NOTION_DATABASE_ID`, and `NOTION_TRACKER_URL` in `.env`
  - Expected Notion `Status` options: `Sent`, `In progress`, `Interview`, `Offer`, `Rejected`, `Cancelled`, `Close`
- **Gmail Read-Only Tracker (`gmail-tracker`):** `<TBC — Enabled / Disabled>`
  - Strictly read-only (`gmail readonly` commands only; never mutates inbox)
- **Telegram Alerts (`pipeline/notify.py`):** `<TBC — Enabled / Disabled>`
  - Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`
