"""Export tailored resume.md and cover-letter.md to strict 1-page ATS-friendly PDFs.

Uses Python stdlib + local Chrome/Edge headless (--print-to-pdf). No pip packages required.

Usage:
  python pipeline/export_pdf.py applications/2026-01-15_acme_product-manager
  python pipeline/export_pdf.py --all
"""

import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BROWSER_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_browser() -> str:
    for candidate in BROWSER_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    for name in ("chrome", "google-chrome", "msedge", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError("No Chrome or Edge executable found for headless PDF export.")


def inline_md(text: str) -> str:
    """Convert inline markdown (links, code, bold, italic) to safe HTML."""
    tokens: list[str] = []

    def stash(html_fragment: str) -> str:
        idx = len(tokens)
        tokens.append(html_fragment)
        return f"\x00TOK{idx}\x00"

    # Inline code first so contents are escaped verbatim
    text = re.sub(
        r"`([^`]+)`",
        lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"),
        text,
    )
    # Links [label](url)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
        lambda m: stash(
            f'<a href="{html.escape(m.group(2), quote=True)}">{html.escape(m.group(1))}</a>'
        ),
        text,
    )

    text = html.escape(text)
    # Bold then italic
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)

    for idx, frag in enumerate(tokens):
        text = text.replace(f"\x00TOK{idx}\x00", frag)
    return text


def md_to_html(md_text: str) -> str:
    lines = md_text.splitlines()
    out: list[str] = []
    in_ul = False
    para_lines: list[str] = []

    def flush_para() -> None:
        nonlocal para_lines
        if para_lines:
            joined = "<br>".join(inline_md(l) for l in para_lines)
            out.append(f"<p>{joined}</p>")
            para_lines = []

    def close_ul() -> None:
        nonlocal in_ul
        if in_ul:
            out.append("</ul>")
            in_ul = False

    i = 0
    while i < len(lines):
        raw = lines[i].rstrip()
        stripped = raw.strip()

        if not stripped:
            flush_para()
            close_ul()
            i += 1
            continue

        if re.match(r"^-{3,}$|^\*{3,}$|^_{3,}$", stripped):
            flush_para()
            close_ul()
            out.append("<hr>")
            i += 1
            continue

        m_head = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m_head:
            flush_para()
            close_ul()
            level = len(m_head.group(1))
            out.append(f"<h{level}>{inline_md(m_head.group(2).strip())}</h{level}>")
            i += 1
            continue

        m_li = re.match(r"^[-*]\s+(.*)$", stripped)
        if m_li:
            flush_para()
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline_md(m_li.group(1).strip())}</li>")
            i += 1
            continue

        # Simple markdown table support
        if "|" in stripped and i + 1 < len(lines) and re.match(
            r"^\s*\|?[\s:-]+\|[\s|:-]*$", lines[i + 1].strip()
        ):
            flush_para()
            close_ul()
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            out.append("<table><thead><tr>" + "".join(
                f"<th>{inline_md(h)}</th>" for h in headers
            ) + "</tr></thead><tbody>")
            i += 2
            while i < len(lines) and "|" in lines[i].strip():
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                out.append("<tr>" + "".join(
                    f"<td>{inline_md(c)}</td>" for c in cells
                ) + "</tr>")
                i += 1
            out.append("</tbody></table>")
            continue

        close_ul()
        para_lines.append(stripped)
        i += 1

    flush_para()
    close_ul()
    return "\n".join(out)


def build_html_doc(body_html: str, doc_type: str, font_pt: float, line_height: float, margin_in: float) -> str:
    if doc_type == "resume":
        css = f"""
        @page {{ size: letter; margin: {margin_in:.2f}in; }}
        * {{ box-sizing: border-box; }}
        body {{
            font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
            font-size: {font_pt:.2f}pt;
            line-height: {line_height:.2f};
            color: #1a1d24;
            margin: 0;
            padding: 0;
        }}
        h1 {{
            font-size: {font_pt * 1.85:.2f}pt;
            margin: 0 0 2pt 0;
            color: #0f172a;
            letter-spacing: 0.2pt;
        }}
        h2 {{
            font-size: {font_pt * 1.15:.2f}pt;
            text-transform: uppercase;
            letter-spacing: 0.6pt;
            color: #1e3a5f;
            border-bottom: 1px solid #cbd5e1;
            padding-bottom: 1.5pt;
            margin: 7pt 0 3.5pt 0;
        }}
        h3 {{
            font-size: {font_pt * 1.03:.2f}pt;
            margin: 4.5pt 0 1pt 0;
            color: #0f172a;
        }}
        p {{ margin: 0 0 3pt 0; }}
        hr {{ display: none; }}
        ul {{ margin: 1.5pt 0 3.5pt 0; padding-left: 13pt; }}
        li {{ margin: 0 0 1.5pt 0; }}
        a {{ color: #1d4ed8; text-decoration: none; }}
        code {{
            font-family: Consolas, "Courier New", monospace;
            font-size: {font_pt * 0.92:.2f}pt;
            background: #f1f5f9;
            padding: 0 2pt;
            border-radius: 2pt;
        }}
        table {{ width: 100%; border-collapse: collapse; margin: 3pt 0; font-size: {font_pt * 0.95:.2f}pt; }}
        th, td {{ text-align: left; padding: 2pt 4pt; border-bottom: 1px solid #e2e8f0; }}
        """
    else:
        css = f"""
        @page {{ size: letter; margin: {margin_in:.2f}in; }}
        * {{ box-sizing: border-box; }}
        body {{
            font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
            font-size: {font_pt:.2f}pt;
            line-height: {line_height:.2f};
            color: #1a1d24;
            margin: 0;
            padding: 0;
        }}
        h1 {{
            font-size: {font_pt * 1.55:.2f}pt;
            margin: 0 0 3pt 0;
            color: #0f172a;
        }}
        h2, h3 {{ font-size: {font_pt * 1.1:.2f}pt; margin: 10pt 0 4pt 0; color: #1e3a5f; }}
        hr {{ border: none; border-top: 1px solid #cbd5e1; margin: 10pt 0 14pt 0; }}
        p {{ margin: 0 0 10pt 0; text-align: left; }}
        ul {{ margin: 4pt 0 10pt 0; padding-left: 16pt; }}
        li {{ margin: 0 0 3pt 0; }}
        a {{ color: #1d4ed8; text-decoration: none; }}
        code {{
            font-family: Consolas, "Courier New", monospace;
            font-size: {font_pt * 0.92:.2f}pt;
            background: #f1f5f9;
            padding: 0 2pt;
            border-radius: 2pt;
        }}
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>{css}</style>
</head>
<body>
{body_html}
</body>
</html>
"""


def count_pdf_pages(pdf_path: Path) -> int:
    data = pdf_path.read_bytes()
    # Chrome/Skia PDFs emit "/Type /Page" (distinct from "/Type /Pages") per page object
    pages = re.findall(rb"/Type\s*/Page\b", data)
    return len(pages)


def render_pdf(browser: str, html_path: Path, pdf_path: Path) -> None:
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        html_path.resolve().as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not pdf_path.exists():
        raise RuntimeError(
            f"PDF render failed (code {proc.returncode}): {proc.stderr or proc.stdout}"
        )


STOP_WORDS = {"of", "and", "or", "the", "for", "in", "a", "an", "to", "at", "with", "by"}


def get_resume_prefix(root: Path) -> str:
    prefix = os.environ.get("RESUME_FILE_PREFIX", "").strip()
    if not prefix:
        env_path = root / ".env"
        if env_path.exists():
            for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw.strip()
                if line.startswith("RESUME_FILE_PREFIX="):
                    prefix = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
    clean = re.sub(r"[^A-Za-z0-9_-]+", "", prefix)
    return clean or "candidate"


def derive_resume_pdf_name(folder: Path, prefix: str = "candidate") -> str:
    """Build resume-<prefix>-<Company>_<RoleInitials>.pdf from folder name (and job-post.md if present)."""
    name = folder.name
    m = re.match(r"^\d{4}-\d{2}-\d{2}_([^_]+)_(.+)$", name)
    if not m:
        return f"resume-{prefix}.pdf"

    company_slug, role_slug = m.group(1), m.group(2)

    # Prefer exact casing from job-post.md if available (e.g., AcmeCorp)
    company_clean = ""
    job_post = folder / "job-post.md"
    if job_post.exists():
        text = job_post.read_text(encoding="utf-8", errors="ignore")
        mc = re.search(r"^\s*-\s*\*\*Company:\*\*\s*(.+)$", text, re.MULTILINE)
        if mc:
            raw_company = re.split(r"[(\[,]", mc.group(1).strip())[0].strip()
            company_clean = re.sub(r"[^A-Za-z0-9]+", "", raw_company)
    if not company_clean:
        company_clean = "".join(
            part if re.match(r"^\d", part) else part.capitalize()
            for part in re.split(r"[^A-Za-z0-9]+", company_slug)
            if part
        )

    role_tokens = [t for t in re.split(r"[^A-Za-z0-9]+", role_slug) if t]
    filtered = [t for t in role_tokens if t.lower() not in STOP_WORDS] or role_tokens
    initials = "".join(t[0].upper() for t in filtered)

    if company_clean and initials:
        return f"resume-{prefix}-{company_clean}_{initials}.pdf"
    if company_clean:
        return f"resume-{prefix}-{company_clean}.pdf"
    return f"resume-{prefix}.pdf"


def export_one_page_pdf(
    md_path: Path, doc_type: str, browser: str, pdf_path: Path | None = None
) -> tuple[Path, int, float]:
    if pdf_path is None:
        pdf_path = md_path.with_suffix(".pdf")
    body_html = md_to_html(md_path.read_text(encoding="utf-8"))

    if doc_type == "resume":
        presets = [
            (9.5, 1.28, 0.42),
            (9.0, 1.24, 0.38),
            (8.5, 1.20, 0.35),
            (8.0, 1.17, 0.32),
            (7.6, 1.14, 0.30),
            (7.2, 1.12, 0.28),
            (6.8, 1.10, 0.25),
        ]
    else:
        presets = [
            (10.5, 1.48, 0.70),
            (10.0, 1.42, 0.60),
            (9.5, 1.36, 0.55),
            (9.0, 1.30, 0.50),
            (8.5, 1.25, 0.45),
        ]

    with tempfile.TemporaryDirectory() as tmpdir:
        html_path = Path(tmpdir) / f"{doc_type}.html"
        last_pages = 0
        last_font = presets[-1][0]
        for font_pt, line_height, margin_in in presets:
            html_doc = build_html_doc(body_html, doc_type, font_pt, line_height, margin_in)
            html_path.write_text(html_doc, encoding="utf-8")
            render_pdf(browser, html_path, pdf_path)
            pages = count_pdf_pages(pdf_path)
            last_pages = pages
            last_font = font_pt
            if pages <= 1:
                return pdf_path, pages, font_pt

    return pdf_path, last_pages, last_font


def export_folder(folder: Path, browser: str, prefix: str = "candidate") -> list[str]:
    summary: list[str] = []
    for filename, doc_type in (("resume.md", "resume"), ("cover-letter.md", "cover-letter")):
        md_path = folder / filename
        if not md_path.exists():
            continue
        target_pdf = (
            folder / derive_resume_pdf_name(folder, prefix)
            if doc_type == "resume"
            else md_path.with_suffix(".pdf")
        )
        pdf_path, pages, font_pt = export_one_page_pdf(md_path, doc_type, browser, target_pdf)
        status = "OK (1 page)" if pages == 1 else f"WARN ({pages} pages)"
        summary.append(f"{pdf_path}: {status} @ {font_pt:.1f}pt")
    return summary


def main() -> int:
    browser = find_browser()
    args = sys.argv[1:]
    if not args:
        print("Usage: python pipeline/export_pdf.py <application_folder> | --all", file=sys.stderr)
        return 1

    root = Path(__file__).resolve().parent.parent
    prefix = get_resume_prefix(root)
    folders: list[Path] = []
    if "--all" in args:
        apps_dir = root / "applications"
        if apps_dir.exists():
            folders = sorted(p for p in apps_dir.iterdir() if p.is_dir())
    else:
        for arg in args:
            p = Path(arg)
            if not p.is_absolute():
                p = root / p
            if p.is_dir():
                folders.append(p)

    all_lines: list[str] = []
    for folder in folders:
        all_lines.extend(export_folder(folder, browser, prefix))

    if not all_lines:
        print("No resume.md or cover-letter.md files found to export.")
        return 0

    for line in all_lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
