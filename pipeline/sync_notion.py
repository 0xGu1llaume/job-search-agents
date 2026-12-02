"""Sync shortlisted job applications from pipeline/last-run.json to Notion (stdlib only).

Uses a standard Notion Internal Integration token (NOTION_TOKEN in .env) so it
never hangs on browser OAuth and works reliably in headless/scheduled runs.

Setup (one-time):
  1. Create an integration at https://www.notion.so/profile/integrations and copy the token (ntn_...).
  2. Open your Notion database, click "..." -> Connections -> add your integration.
  3. Add NOTION_TOKEN=ntn_... and NOTION_DATABASE_ID=<your_db_id> to .env

Usage:
  python pipeline/sync_notion.py --inspect       # show Notion database properties
  python pipeline/sync_notion.py --dry-run       # preview updates without writing
  python pipeline/sync_notion.py                 # sync SHORTLISTED roles from pipeline/last-run.json
  python pipeline/sync_notion.py --include-skipped
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

DEFAULT_DATABASE_ID = ""
NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


def load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def format_uuid(raw_id: str) -> str:
    clean = re.sub(r"[^0-9a-fA-F]", "", raw_id.strip())
    if len(clean) == 32:
        return f"{clean[:8]}-{clean[8:12]}-{clean[12:16]}-{clean[16:20]}-{clean[20:]}"
    return raw_id.strip()


def notion_request(method: str, path: str, token: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    url = f"{NOTION_API_BASE}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Notion API {method} {path} failed ({exc.code}): {err_body}") from exc


def find_application_dir(apps_root: Path, company: str, role: str) -> Path | None:
    if not apps_root.exists():
        return None
    comp_slug = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-")
    role_words = [w for w in re.sub(r"[^a-z0-9]+", " ", role.lower()).split() if len(w) > 2]
    matches: list[Path] = []
    for child in sorted(apps_root.iterdir(), reverse=True):
        if not child.is_dir():
            continue
        name_l = child.name.lower()
        if comp_slug and comp_slug in name_l:
            if not role_words or any(w in name_l for w in role_words[:3]):
                matches.append(child)
    return matches[0] if matches else None


def _clean_short_value(raw: str) -> str:
    val = raw.strip().strip("*").strip()
    # Drop trailing parenthetical notes like "(posting explicitly notes...)"
    val = re.sub(r"\s*\([^)]*\)\s*$", "", val).strip()
    return re.sub(r"\s+", " ", val)


def extract_meta_from_app_dir(app_dir: Path | None) -> dict[str, str]:
    meta = {"location": "", "sector": "", "compensation": "", "folder": str(app_dir) if app_dir else ""}
    if not app_dir:
        return meta
    job_post = app_dir / "job-post.md"
    if job_post.exists():
        text = job_post.read_text(encoding="utf-8", errors="replace")
        for field, pat in (
            ("location", r"(?im)^[-*\s]*(?:\*\*)?(?:Location(?:\s+Eligibility)?|Remote\s+Region)(?:\*\*)?\s*:\s*(.+)$"),
            ("compensation", r"(?im)^[-*\s]*(?:\*\*)?(?:Compensation|Salary)(?:\*\*)?\s*:\s*(.+)$"),
            ("sector", r"(?im)^[-*\s]*(?:\*\*)?Sector(?:\*\*)?\s*:\s*(.+)$"),
        ):
            m = re.search(pat, text)
            if m:
                val = _clean_short_value(m.group(1))
                if field == "compensation" and val.lower().startswith("not disclosed"):
                    val = "Not disclosed"
                meta[field] = val
    return meta


def rich_text(value: str) -> list[dict[str, Any]]:
    return [{"type": "text", "text": {"content": value[:1900]}}]


def build_properties(
    schema: dict[str, dict[str, Any]],
    item: dict[str, Any],
    meta: dict[str, str],
) -> dict[str, Any]:
    company = str(item.get("company", "Unknown")).strip()
    role = str(item.get("role", "Unknown")).strip()
    url = str(item.get("url", "")).strip()
    score = item.get("fit", {}).get("score")
    verdict = str(item.get("company_check", {}).get("verdict", "")).strip()
    pipeline_status = str(item.get("status", "SHORTLISTED")).strip()
    today_iso = date.today().isoformat()

    # Check if separate company & role properties exist so title formatting is clean
    prop_names_lower = {k.lower(): k for k in schema}
    has_company_prop = any(k in prop_names_lower for k in ("company", "organization", "employer"))
    has_role_prop = any(k in prop_names_lower for k in ("role", "position", "job title", "title"))

    props: dict[str, Any] = {}

    for name, spec in schema.items():
        ptype = spec.get("type")
        nl = name.lower().strip()

        if ptype == "title":
            if has_company_prop and not has_role_prop:
                title_val = role
            elif has_role_prop and not has_company_prop and nl in ("company", "organization", "employer"):
                title_val = company
            else:
                title_val = f"{company} — {role}"
            props[name] = {"title": rich_text(title_val)}
            continue

        if nl in ("company", "organization", "employer"):
            if ptype == "rich_text":
                props[name] = {"rich_text": rich_text(company)}
            elif ptype == "select":
                props[name] = {"select": {"name": company}}

        elif nl in ("role", "position", "job title"):
            if ptype == "rich_text":
                props[name] = {"rich_text": rich_text(role)}
            elif ptype == "select":
                props[name] = {"select": {"name": role}}

        elif any(tok in nl for tok in ("url", "link", "posting", "apply")):
            if url:
                if ptype == "url":
                    props[name] = {"url": url}
                elif ptype == "rich_text":
                    props[name] = {"rich_text": rich_text(url)}

        elif any(tok in nl for tok in ("fit", "score")):
            if score is not None:
                try:
                    num = float(score)
                    if ptype == "number":
                        props[name] = {"number": int(num) if num.is_integer() else num}
                    elif ptype == "rich_text":
                        props[name] = {"rich_text": rich_text(f"{int(num)}/100")}
                except (TypeError, ValueError):
                    pass

        elif any(tok in nl for tok in ("verdict", "check", "scam", "legit")):
            if verdict:
                if ptype == "select":
                    props[name] = {"select": {"name": verdict}}
                elif ptype == "rich_text":
                    props[name] = {"rich_text": rich_text(verdict)}

        elif nl in ("status", "stage", "application status"):
            desired = "Draft Ready" if pipeline_status == "SHORTLISTED" else "Skipped"
            if ptype == "status":
                options = [o.get("name", "") for o in spec.get("status", {}).get("options", [])]
                chosen = next(
                    (
                        opt
                        for opt in options
                        if opt.lower() in (desired.lower(), "to apply", "shortlisted", "not started", "new")
                    ),
                    options[0] if options else None,
                )
                if chosen:
                    props[name] = {"status": {"name": chosen}}
            elif ptype == "select":
                options = [o.get("name", "") for o in spec.get("select", {}).get("options", [])]
                chosen = next((opt for opt in options if opt.lower() in (desired.lower(), "to apply", "shortlisted")), desired)
                props[name] = {"select": {"name": chosen}}
            elif ptype == "rich_text":
                props[name] = {"rich_text": rich_text(desired)}

        elif any(tok in nl for tok in ("location", "remote", "region")):
            if meta["location"]:
                if ptype == "rich_text":
                    props[name] = {"rich_text": rich_text(meta["location"])}
                elif ptype == "select":
                    props[name] = {"select": {"name": meta["location"][:100]}}

        elif any(tok in nl for tok in ("sector", "industry", "category")):
            if meta["sector"]:
                if ptype == "select":
                    props[name] = {"select": {"name": meta["sector"][:100]}}
                elif ptype == "multi_select":
                    props[name] = {"multi_select": [{"name": meta["sector"][:100]}]}
                elif ptype == "rich_text":
                    props[name] = {"rich_text": rich_text(meta["sector"])}

        elif any(tok in nl for tok in ("comp", "salary", "pay")):
            if meta["compensation"]:
                if ptype == "rich_text":
                    props[name] = {"rich_text": rich_text(meta["compensation"])}

        elif "date" in nl and ptype == "date":
            props[name] = {"date": {"start": today_iso}}

        elif any(tok in nl for tok in ("note", "summary", "folder", "files", "path", "comment")):
            summary_bits = [f"Fit: {score}/100 | Check: {verdict}"]
            if meta["folder"]:
                summary_bits.append(f"Folder: {meta['folder']}")
            if ptype == "rich_text":
                props[name] = {"rich_text": rich_text(" | ".join(summary_bits))}

        elif nl == "text" and ptype == "rich_text":
            details = [b for b in (meta.get("location"), meta.get("compensation")) if b]
            if details:
                props[name] = {"rich_text": rich_text(" | ".join(details))}

    return props


def build_page_children(item: dict[str, Any], meta: dict[str, str]) -> list[dict[str, Any]]:
    lines = [
        f"Company: {item.get('company', 'Unknown')}",
        f"Role: {item.get('role', 'Unknown')}",
        f"Status: {item.get('status', 'SHORTLISTED')}",
        f"Fit Score: {item.get('fit', {}).get('score', '?')}/100",
        f"Company Check: {item.get('company_check', {}).get('verdict', '?')}",
        f"Official Posting: {item.get('url', '')}",
    ]
    if meta.get("location"):
        lines.append(f"Location: {meta['location']}")
    if meta.get("compensation"):
        lines.append(f"Compensation: {meta['compensation']}")
    if meta.get("folder"):
        lines.append(f"Local Application Folder: {meta['folder']}")
        lines.append("Generated Files: resume-<prefix>-<Company>_<RoleInitials>.pdf, cover-letter.pdf, fit-report.md, company-check.md, interview-prep.md")

    return [
        {
            "object": "block",
            "type": "heading_2",
            "heading_2": {"rich_text": rich_text("Pipeline Summary")},
        },
        *[
            {
                "object": "block",
                "type": "bulleted_list_item",
                "bulleted_list_item": {"rich_text": rich_text(line)},
            }
            for line in lines
        ],
    ]


def fetch_existing_pages(db_id: str, token: str) -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    """Return (match_key -> page_id, page_id -> page_info)."""
    index: dict[str, str] = {}
    pages_by_id: dict[str, dict[str, Any]] = {}
    has_more = True
    next_cursor: str | None = None

    while has_more:
        body: dict[str, Any] = {"page_size": 100}
        if next_cursor:
            body["start_cursor"] = next_cursor
        resp = notion_request("POST", f"/databases/{db_id}/query", token, body)
        for page in resp.get("results", []):
            pid = page["id"]
            title_txt = ""
            url_val = ""
            for prop in page.get("properties", {}).values():
                ptype = prop.get("type")
                if ptype == "url" and prop.get("url"):
                    url_val = prop["url"].strip().rstrip("/").lower()
                    index[url_val] = pid
                elif ptype == "title":
                    title_txt = "".join(t.get("plain_text", "") for t in prop.get("title", [])).strip()
                    if title_txt:
                        index[f"title::{title_txt.lower()}"] = pid
                        # Also index company prefix before "—" or "-" for Gmail matching
                        comp_part = re.split(r"\s+[—–-]\s+", title_txt, maxsplit=1)[0].strip().lower()
                        if comp_part and f"company::{comp_part}" not in index:
                            index[f"company::{comp_part}"] = pid
            pages_by_id[pid] = {"id": pid, "title": title_txt, "url": url_val, "properties": page.get("properties", {})}
        has_more = bool(resp.get("has_more"))
        next_cursor = resp.get("next_cursor")

    return index, pages_by_id


def apply_gmail_updates(
    db_id: str,
    token: str,
    schema: dict[str, dict[str, Any]],
    gmail_path: Path,
    dry_run: bool,
) -> int:
    if not gmail_path.exists():
        print(f"Gmail updates file not found: {gmail_path}", file=sys.stderr)
        return 1

    payload = json.loads(gmail_path.read_text(encoding="utf-8"))
    updates = payload.get("updates", [])
    if not updates:
        print("No Gmail updates to apply.")
        return 0

    existing, pages_by_id = fetch_existing_pages(db_id, token)
    updated_count = 0
    unmatched: list[str] = []

    event_labels = {
        "application_received": "Received",
        "interview_invite": "Interview Invite",
        "assessment": "Assessment",
        "rejected": "Rejected",
        "offer": "Offer",
        "cancelled": "Cancelled",
        "update": "Update",
    }

    for upd in updates:
        company = str(upd.get("company", "")).strip()
        role = str(upd.get("role", "")).strip()
        event_type = str(upd.get("event_type", "update")).strip().lower()
        is_interview = bool(upd.get("interview")) or event_type == "interview_invite"
        gmail_url = str(upd.get("gmail_url", "")).strip()
        email_date = str(upd.get("email_date", date.today().isoformat())).strip()
        subject = str(upd.get("subject", "")).strip()
        summary = str(upd.get("summary", "")).strip()

        pid = (
            existing.get(f"title::{company} — {role}".lower())
            or existing.get(f"company::{company.lower()}")
        )
        if not pid:
            # Fallback substring match on existing page titles
            cl = company.lower()
            for page_id, info in pages_by_id.items():
                if cl and cl in info["title"].lower():
                    pid = page_id
                    break

        if not pid:
            unmatched.append(f"{company} — {role or subject}")
            continue

        props: dict[str, Any] = {}
        label = event_labels.get(event_type, "Update")
        comment_line = f"[{email_date}] {label}: {summary or subject}"
        if gmail_url:
            comment_line += f" | Gmail: {gmail_url}"

        for name, spec in schema.items():
            ptype = spec.get("type")
            nl = name.lower().strip()

            if nl == "interview" and ptype == "checkbox" and is_interview:
                props[name] = {"checkbox": True}

            elif nl in ("comment", "notes", "summary") and ptype == "rich_text":
                # Preserve existing prefix if different, append Gmail update cleanly
                existing_prop = pages_by_id[pid]["properties"].get(name, {})
                prev_txt = "".join(t.get("plain_text", "") for t in existing_prop.get("rich_text", [])).strip()
                if gmail_url and gmail_url in prev_txt:
                    new_txt = prev_txt
                elif prev_txt:
                    new_txt = f"{prev_txt}\n{comment_line}"
                else:
                    new_txt = comment_line
                props[name] = {"rich_text": rich_text(new_txt)}

            elif nl in ("status", "stage") and ptype in ("status", "select"):
                options = [o.get("name", "") for o in spec.get(ptype, {}).get("options", [])]
                options_by_lower = {o.lower(): o for o in options}
                target_candidates = {
                    "application_received": ("sent", "applied", "application received"),
                    "interview_invite": ("interview", "interviewing", "in progress"),
                    "assessment": ("assessment", "interview", "in progress"),
                    "rejected": ("rejected", "declined", "close", "closed"),
                    "offer": ("offer", "accepted", "in progress"),
                    "cancelled": ("cancelled", "canceled", "close", "closed"),
                }.get(event_type, ())
                chosen = next((options_by_lower[c] for c in target_candidates if c in options_by_lower), None)
                if chosen:
                    props[name] = {ptype: {"name": chosen}}

        block_children = [
            {
                "object": "block",
                "type": "bulleted_list_item",
                "bulleted_list_item": {
                    "rich_text": [
                        {"type": "text", "text": {"content": f"[{email_date}] Gmail {label}: {summary or subject} — "}},
                        (
                            {"type": "text", "text": {"content": "Open Email", "link": {"url": gmail_url}}}
                            if gmail_url
                            else {"type": "text", "text": {"content": "(no link)"}}
                        ),
                    ]
                },
            }
        ]

        if dry_run:
            print(f"[DRY-RUN GMAIL UPDATE] {pages_by_id[pid]['title']} ({pid})")
            print(json.dumps(props, indent=2, ensure_ascii=False))
            continue

        if props:
            notion_request("PATCH", f"/pages/{pid}", token, {"properties": props})
        if gmail_url:
            notion_request("PATCH", f"/blocks/{pid}/children", token, {"children": block_children})
        updated_count += 1
        print(f"Gmail synced -> {pages_by_id[pid]['title']} ({label})")

    if unmatched:
        print("Unmatched Gmail updates (no matching Notion row):", ", ".join(unmatched))
    if not dry_run:
        print(f"Gmail-to-Notion sync complete: {updated_count} updated.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync pipeline/last-run.json to Notion via Integration API.")
    parser.add_argument("--input", default="pipeline/last-run.json", help="Path to last-run.json")
    parser.add_argument("--database-id", default="", help="Override Notion database ID")
    parser.add_argument("--include-skipped", action="store_true", help="Also sync SKIPPED entries")
    parser.add_argument("--apply-gmail", default="", help="Apply read-only Gmail updates JSON (e.g. pipeline/gmail-updates.json)")
    parser.add_argument("--inspect", action="store_true", help="Print Notion database schema and exit")
    parser.add_argument("--dry-run", action="store_true", help="Print planned Notion payloads without writing")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")

    token = (os.environ.get("NOTION_TOKEN") or os.environ.get("NOTION_API_KEY") or "").strip()
    if not token:
        print(
            "Missing NOTION_TOKEN in .env.\n"
            "1. Create an integration at https://www.notion.so/profile/integrations\n"
            "2. Share your Notion database with that integration\n"
            "3. Add NOTION_TOKEN=ntn_... and NOTION_DATABASE_ID=<db_id> to .env",
            file=sys.stderr,
        )
        return 1

    raw_db_id = (args.database_id or os.environ.get("NOTION_DATABASE_ID") or DEFAULT_DATABASE_ID).strip()
    if not raw_db_id or raw_db_id.startswith("TBC"):
        print(
            "Missing NOTION_DATABASE_ID in .env (or pass --database-id <id>).",
            file=sys.stderr,
        )
        return 1
    db_id = format_uuid(raw_db_id)

    db_meta = notion_request("GET", f"/databases/{db_id}", token)
    schema: dict[str, dict[str, Any]] = db_meta.get("properties", {})

    if args.inspect:
        title = "".join(t.get("plain_text", "") for t in db_meta.get("title", []))
        print(f"Database: {title} ({db_id})")
        for name, spec in schema.items():
            print(f"  - {name}: {spec.get('type')}")
        return 0

    if args.apply_gmail:
        gmail_path = (root / args.apply_gmail) if not Path(args.apply_gmail).is_absolute() else Path(args.apply_gmail)
        return apply_gmail_updates(db_id, token, schema, gmail_path, args.dry_run)

    in_path = (root / args.input) if not Path(args.input).is_absolute() else Path(args.input)
    if not in_path.exists():
        print(f"Input file not found: {in_path}", file=sys.stderr)
        return 1

    data = json.loads(in_path.read_text(encoding="utf-8"))
    results = data.get("results", [])
    targets = results if args.include_skipped else [r for r in results if r.get("status") == "SHORTLISTED"]

    if not targets:
        print("No matching roles to sync.")
        return 0

    existing, _ = ({}, {}) if args.dry_run else fetch_existing_pages(db_id, token)
    apps_root = root / "applications"
    created = 0
    updated = 0

    for item in targets:
        company = item.get("company", "Unknown")
        role = item.get("role", "Unknown")
        url_key = str(item.get("url", "")).strip().rstrip("/").lower()
        title_key = f"title::{company} — {role}".lower()

        app_dir = find_application_dir(apps_root, company, role)
        meta = extract_meta_from_app_dir(app_dir)
        props = build_properties(schema, item, meta)

        existing_pid = existing.get(url_key) or existing.get(title_key)

        if args.dry_run:
            action = "UPDATE" if existing_pid else "CREATE"
            print(f"[DRY-RUN {action}] {company} — {role}")
            print(json.dumps(props, indent=2, ensure_ascii=False))
            continue

        if existing_pid:
            notion_request("PATCH", f"/pages/{existing_pid}", token, {"properties": props})
            updated += 1
            print(f"Updated: {company} — {role} ({existing_pid})")
        else:
            body = {
                "parent": {"database_id": db_id},
                "properties": props,
                "children": build_page_children(item, meta),
            }
            resp = notion_request("POST", "/pages", token, body)
            created += 1
            print(f"Created: {company} — {role} ({resp.get('id', '?')})")

    if not args.dry_run:
        print(f"Notion sync complete: {created} created, {updated} updated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
