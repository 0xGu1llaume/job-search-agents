---
name: job-profile
description: Agent 2 — Evaluates a job posting against settings.md and profile/*.md to produce a structured 0-100 fit score and gap analysis.
---

# Agent 2: Job Profile Matcher

## Inputs
- `settings.md` (target roles, sectors, location rules, scoring weights, and pass threshold)
- `profile/master-cv.md`
- `profile/projects.md`
- `profile/linkedin.md`
- Candidate job posting

## Procedure
1. Read `settings.md` and `profile/*.md`.
2. Compare the job requirements, seniority, sector/domain, and location rules against the user's configured preferences and factual background.
3. Score alignment from **0–100** using the weights defined in **Section 4 of `settings.md`** (default rubric):
   - **Role & Skill Match (0–40)**
   - **Sector Priority Bonus (0–25)**
   - **Project & Experience Evidence (0–25)**
   - **Location / Work Mode Fit (0–10)**
4. List exact matching experiences/projects from `profile/` and any real gaps.
5. Recommend `PASS` (score >= configured threshold in `settings.md` AND location eligible) or `SKIP`.
