"""Send job-search pipeline & Gmail updates to Telegram (stdlib only).

Usage:
  python pipeline/notify.py --test
  python pipeline/notify.py --from-last-run
  python pipeline/notify.py --from-gmail pipeline/gmail-updates.json
  python pipeline/notify.py --from-gmail pipeline/gmail-updates.json --dry-run
  echo '{"results": [], "unchecked_boards": []}' | python pipeline/notify.py
"""

import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

def get_notion_tracker_url() -> str:
    url = os.environ.get("NOTION_TRACKER_URL", "").strip()
    if not url or "TBC" in url:
        return ""
    return url

EVENT_LABELS = {
    "application_received": "Received",
    "interview_invite": "Interview Invite",
    "assessment": "Assessment",
    "rejected": "Rejected",
    "offer": "Offer",
    "cancelled": "Cancelled",
    "update": "Update",
}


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
    val = re.sub(r"\s*\([^)]*\)\s*$", "", val).strip()
    return re.sub(r"\s+", " ", val)


def extract_meta_from_app_dir(app_dir: Path | None) -> dict[str, str]:
    meta = {"location": "", "compensation": ""}
    if not app_dir:
        return meta
    job_post = app_dir / "job-post.md"
    if job_post.exists():
        text = job_post.read_text(encoding="utf-8", errors="replace")
        for field, pat in (
            ("location", r"(?im)^[-*\s]*(?:\*\*)?(?:Location(?:\s+Eligibility)?|Remote\s+Region)(?:\*\*)?\s*:\s*(.+)$"),
            ("compensation", r"(?im)^[-*\s]*(?:\*\*)?(?:Compensation|Salary)(?:\*\*)?\s*:\s*(.+)$"),
        ):
            m = re.search(pat, text)
            if m:
                val = _clean_short_value(m.group(1))
                if field == "compensation" and val.lower().startswith("not disclosed"):
                    val = "Not disclosed"
                meta[field] = val
    return meta


def format_role_line(company: str, role: str, apps_root: Path) -> str:
    app_dir = find_application_dir(apps_root, company, role)
    meta = extract_meta_from_app_dir(app_dir)
    parts = [f"<b>{html.escape(company)}</b>"]
    if role:
        parts.append(html.escape(role))
    if meta.get("location"):
        parts.append(html.escape(meta["location"]))
    if meta.get("compensation"):
        parts.append(html.escape(meta["compensation"]))
    return " - ".join(parts)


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


def send_telegram_message(text: str) -> dict:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        raise RuntimeError(
            "Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID. "
            "Copy .env.example to .env and fill in both values."
        )

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps(
        {
            "chat_id": chat_id,
            "text": text[:4096],
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def format_summary(data: dict, apps_root: Path | None = None) -> str:
    results = data.get("results", [])
    unchecked = data.get("unchecked_boards", [])
    apps_dir = apps_root or (Path(__file__).resolve().parent.parent / "applications")

    shortlisted = [r for r in results if r.get("status") == "SHORTLISTED"]
    skipped = [r for r in results if r.get("status") != "SHORTLISTED"]

    lines = [
        "<b>Daily Job Search Pipeline</b>",
        f"Shortlisted: <b>{len(shortlisted)}</b> | Skipped: {len(skipped)}",
        "",
    ]

    if shortlisted:
        for idx, item in enumerate(shortlisted, 1):
            company = str(item.get("company", "Unknown")).strip()
            role = str(item.get("role", "Unknown")).strip()
            url = html.escape(str(item.get("url", "")))
            score = item.get("fit", {}).get("score", "?")
            verdict = html.escape(
                str(item.get("company_check", {}).get("verdict", "?"))
            )
            header = format_role_line(company, role, apps_dir)
            lines.append(
                f"{idx}. {header}\n"
                f"   Fit: {score}/100 | Check: {verdict}\n"
                f"   <a href=\"{url}\">Official Posting</a>"
            )
    else:
        lines.append("No new shortlisted roles in this run.")

    if unchecked:
        boards = ", ".join(html.escape(str(b)) for b in unchecked)
        lines.append(f"\n<i>Unchecked boards:</i> {boards}")

    tracker_url = get_notion_tracker_url()
    if tracker_url:
        lines.append(f"\n<a href=\"{html.escape(tracker_url)}\">Open Notion Tracker</a>")
    return "\n".join(lines)


def format_gmail_updates(data: dict, apps_root: Path | None = None) -> str:
    updates = data.get("updates", [])
    apps_dir = apps_root or (Path(__file__).resolve().parent.parent / "applications")

    lines = [
        f"<b>Gmail Application Updates ({len(updates)})</b>",
        "",
    ]

    if not updates:
        lines.append("No new application updates found.")
    else:
        for idx, upd in enumerate(updates, 1):
            company = str(upd.get("company", "Unknown")).strip()
            role = str(upd.get("role", "")).strip()
            event_type = str(upd.get("event_type", "update")).strip().lower()
            label = html.escape(EVENT_LABELS.get(event_type, "Update"))
            email_date = html.escape(str(upd.get("email_date", "")).strip())
            gmail_url = html.escape(str(upd.get("gmail_url", "")).strip())
            header = format_role_line(company, role, apps_dir)
            status_line = f"   Status: <b>{label}</b>" + (f" ({email_date})" if email_date else "")
            entry = f"{idx}. {header}\n{status_line}"
            if gmail_url:
                entry += f"\n   <a href=\"{gmail_url}\">Open Email</a>"
            lines.append(entry)

    tracker_url = get_notion_tracker_url()
    if tracker_url:
        lines.append(f"\n<a href=\"{html.escape(tracker_url)}\">Open Notion Tracker</a>")
    return "\n".join(lines)


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")
    apps_root = root / "applications"
    dry_run = "--dry-run" in sys.argv

    if "--test" in sys.argv:
        tracker_url = get_notion_tracker_url()
        msg = (
            "<b>Daily Job Search Pipeline — Test Alert</b>\n"
            "Telegram notifications are connected and ready."
            + (f"\n<a href=\"{html.escape(tracker_url)}\">Open Notion Tracker</a>" if tracker_url else "")
        )
    elif "--from-gmail" in sys.argv:
        idx = sys.argv.index("--from-gmail")
        next_arg = sys.argv[idx + 1] if idx + 1 < len(sys.argv) and not sys.argv[idx + 1].startswith("--") else ""
        gmail_path = (root / next_arg) if (next_arg and not Path(next_arg).is_absolute()) else (
            Path(next_arg) if next_arg else (root / "pipeline" / "gmail-updates.json")
        )
        if not gmail_path.exists():
            print(f"No {gmail_path} found; skipping Telegram notification.")
            return 0
        data = json.loads(gmail_path.read_text(encoding="utf-8"))
        msg = format_gmail_updates(data, apps_root)
    elif "--from-last-run" in sys.argv:
        last_run = root / "pipeline" / "last-run.json"
        if not last_run.exists():
            print("No pipeline/last-run.json found; skipping Telegram notification.")
            return 0
        data = json.loads(last_run.read_text(encoding="utf-8"))
        msg = format_summary(data, apps_root)
    else:
        raw = sys.stdin.read().strip()
        if not raw:
            print("No JSON payload on stdin; skipping Telegram notification.")
            return 0
        data = json.loads(raw)
        msg = format_summary(data, apps_root)

    if dry_run:
        print(msg)
        return 0

    try:
        resp = send_telegram_message(msg)
        print("Telegram sent:", resp.get("ok", False))
        return 0
    except Exception as exc:
        print(f"Telegram notification failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
