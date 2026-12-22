"""
storage.py — Dual-backend persistence layer for MPhil Vault.
- Primary: Private GitHub repository via GitHub REST API v3 (immutable Git commit timestamps).
- Fallback: Local filesystem (./local_vault/) for offline/local laptop use before GitHub setup.
"""

from __future__ import annotations

import base64
import datetime
import io
import json
import os
import re
import zipfile
from typing import Any, Dict, List, Optional, Tuple

import requests

PKT_OFFSET = datetime.timezone(datetime.timedelta(hours=5), name="PKT")
UTC = datetime.timezone.utc

DEFAULT_COURSES: List[Dict[str, str]] = [
    {
        "semester": "S1",
        "code": "MB742",
        "title": "Research Methodology",
        "instructor": "TBD",
        "focus": "Research ethics, integrity, IPR, literature review, research design, quantitative & qualitative analysis, proposal writing",
    },
    {
        "semester": "S1",
        "code": "BT717",
        "title": "Environmental Biotechnology",
        "instructor": "TBD",
        "focus": "Microbial ecology, aquatic microbiology, wastewater treatment, bioremediation, microbial isolation & preservation",
    },
    {
        "semester": "S1",
        "code": "BT727",
        "title": "Molecular Biology",
        "instructor": "Dr. Maliha",
        "focus": "Central dogma, genome & gene structure, promoters & regulation, replication, transcription, translation, DNA repair",
    },
]

WORKSTREAMS: List[str] = [
    "Scope A — Dry-Lab Atlas",
    "Scope B — OPUS Benchmark",
    "Scope C — Wet-Lab Validation",
    "OPUS Software Dev",
    "Supervisor Meeting / Gates",
    "Literature & Synopsis",
]

THESIS_CHAPTERS: List[str] = [
    "Introduction & Literature Review",
    "Materials & Methods",
    "Results",
    "Troubleshooting & Deviations",
    "Discussion & Limitations",
    "Appendix & Data Provenance",
]

CORE_ORGANISMS: List[str] = [
    "Escherichia coli",
    "Klebsiella pneumoniae",
    "Pseudomonas aeruginosa",
    "Acinetobacter baumannii",
    "Staphylococcus aureus",
    "Mycobacterium tuberculosis",
    "Cross-Organism / General",
]

ENTRY_STATUSES: List[str] = [
    "Completed / Pass",
    "In Progress",
    "Blocked / Gate Pending",
    "Failed — Repeat Needed",
    "Decision Locked",
]


def now_timestamps() -> Dict[str, str]:
    """Return synchronized PKT (UTC+5) and UTC timestamps."""
    now_utc = datetime.datetime.now(UTC)
    now_pkt = now_utc.astimezone(PKT_OFFSET)
    return {
        "utc_iso": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pkt_display": now_pkt.strftime("%Y-%m-%d %H:%M:%S PKT"),
        "pkt_date": now_pkt.strftime("%Y-%m-%d"),
        "id_stamp": now_utc.strftime("%Y%m%d-%H%M%S"),
    }


def slugify(text: str, max_len: int = 42) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", (text or "").strip()).strip("_")
    if not cleaned:
        cleaned = "Untitled"
    return cleaned[:max_len].rstrip("_")


def build_lecture_stem(semester: str, course_code: str, lecture_num: int, topic: str) -> str:
    """Follow Osama's exact naming standard: S1_BT727_L01_Topic."""
    sem = slugify(semester.upper(), 8)
    code = slugify(course_code.upper(), 16)
    slug = slugify(topic, 38)
    return f"{sem}_{code}_L{int(lecture_num):02d}_{slug}"


def render_lecture_markdown(rec: Dict[str, Any]) -> str:
    lines = [
        f"# {rec.get('course_code', '')} — {rec.get('course_title', '')} | Lecture {int(rec.get('lecture_num', 1)):02d}",
        f"- **File ID:** `{rec.get('stem', '')}`",
        f"- **Semester / Week:** `{rec.get('semester', 'S1')}` · **Week {rec.get('week', 1)}**",
        f"- **Lecture Date:** {rec.get('lecture_date', '')}",
        f"- **Instructor:** {rec.get('instructor', 'TBD')}",
        f"- **Topic:** {rec.get('topic', '')}",
        f"- **Saved (PKT):** {rec.get('created_pkt', '')} (`{rec.get('created_utc', '')}`)",
    ]
    if rec.get("updated_pkt") and rec.get("updated_pkt") != rec.get("created_pkt"):
        lines.append(f"- **Last Updated (PKT):** {rec.get('updated_pkt')} (`{rec.get('updated_utc', '')}`)")
    if rec.get("attachment_url"):
        lines.append(f"- **Scan / Slides / Video Link:** {rec.get('attachment_url')}")
    lines.append("")

    sections = [
        ("Core Concepts & Mechanisms", rec.get("core_concepts", "")),
        ("Techniques & Instrumentation", rec.get("techniques", "")),
        ("Key Terminology & Organisms", rec.get("terminology", "")),
        ("Exam / Viva High-Yield Points", rec.get("exam_points", "")),
        ("Questions to Clarify", rec.get("questions", "")),
        ("Research Spark (Thesis Connection)", rec.get("research_spark", "")),
    ]
    for title, body in sections:
        if body and body.strip():
            lines.append(f"## {title}")
            lines.append(body.strip())
            lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_research_markdown(rec: Dict[str, Any]) -> str:
    orgs = ", ".join(rec.get("organisms", [])) or "Not specified"
    lines = [
        f"# {rec.get('entry_id', '')} — {rec.get('title', '')}",
        f"- **Logged (PKT):** {rec.get('created_pkt', '')}",
        f"- **Logged (UTC):** `{rec.get('created_utc', '')}`",
        f"- **Workstream:** {rec.get('workstream', '')}",
        f"- **Thesis Chapter:** {rec.get('chapter', '')}",
        f"- **Organisms / Targets:** {orgs}",
        f"- **Status:** `{rec.get('status', '')}`",
    ]
    if rec.get("software_protocol"):
        lines.append(f"- **Software / DB / Protocol Version:** `{rec.get('software_protocol')}`")
    if rec.get("git_commit_sha"):
        lines.append(f"- **Git Commit Proof:** `{rec.get('git_commit_sha')}`")
    lines.append("")

    sections = [
        ("Objective / Hypothesis", rec.get("objective", "")),
        ("Observations, Metrics & Raw Data", rec.get("observations", "")),
        ("Artifact / File References", rec.get("artifacts", "")),
        ("Next Action", rec.get("next_action", "")),
    ]
    for title, body in sections:
        if body and body.strip():
            lines.append(f"## {title}")
            lines.append(body.strip())
            lines.append("")

    addenda = rec.get("addenda", [])
    if addenda:
        lines.append("## Append-Only Follow-Ups & Corrections")
        for idx, add in enumerate(addenda, start=1):
            lines.append(
                f"### Follow-Up #{idx} — {add.get('timestamp_pkt', '')} (`{add.get('timestamp_utc', '')}`) [{add.get('kind', 'Update')}]"
            )
            lines.append((add.get("note", "") or "").strip())
            lines.append("")

    return "\n".join(lines).strip() + "\n"


def _escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def markdown_to_printable_html(title: str, subtitle: str, md_body: str) -> str:
    """Convert compiled Markdown booklet/chapter into a clean print-to-PDF HTML document."""
    html_lines: List[str] = []
    in_list = False
    for raw_line in md_body.splitlines():
        line = raw_line.rstrip()
        if line.startswith("# "):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            html_lines.append(f"<h1>{_escape_html(line[2:])}</h1>")
        elif line.startswith("## "):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            html_lines.append(f"<h2>{_escape_html(line[3:])}</h2>")
        elif line.startswith("### "):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            html_lines.append(f"<h3>{_escape_html(line[4:])}</h3>")
        elif line.strip() == "---":
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            html_lines.append("<hr/>")
        elif line.lstrip().startswith("- ") or line.lstrip().startswith("* "):
            if not in_list:
                html_lines.append("<ul>")
                in_list = True
            item = _escape_html(line.lstrip()[2:])
            item = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", item)
            item = re.sub(r"`(.+?)`", r"<code>\1</code>", item)
            html_lines.append(f"<li>{item}</li>")
        elif line.strip() == "":
            if in_list:
                html_lines.append("</ul>")
                in_list = False
        else:
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            para = _escape_html(line)
            para = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", para)
            para = re.sub(r"`(.+?)`", r"<code>\1</code>", para)
            html_lines.append(f"<p>{para}</p>")
    if in_list:
        html_lines.append("</ul>")

    body_html = "\n".join(html_lines)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>{_escape_html(title)}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; max-width: 820px; margin: 32px auto; padding: 0 24px; line-height: 1.55; }}
  .doc-header {{ border-bottom: 2px solid #1d4ed8; padding-bottom: 12px; margin-bottom: 24px; }}
  .doc-title {{ font-size: 1.65rem; font-weight: 700; color: #1e3a8a; margin: 0; }}
  .doc-sub {{ font-size: 0.9rem; color: #475569; margin-top: 4px; }}
  h1 {{ font-size: 1.28rem; color: #1e3a8a; margin-top: 28px; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; page-break-after: avoid; }}
  h2 {{ font-size: 1.05rem; color: #0f172a; margin-top: 16px; page-break-after: avoid; }}
  h3 {{ font-size: 0.95rem; color: #334155; margin-top: 12px; }}
  code {{ background: #f1f5f9; padding: 1px 5px; border-radius: 4px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.88em; }}
  ul {{ margin: 6px 0 12px 20px; }}
  hr {{ border: none; border-top: 1px dashed #cbd5e1; margin: 24px 0; }}
  @media print {{
    body {{ margin: 0; max-width: none; }}
    .no-print {{ display: none; }}
  }}
</style>
</head>
<body>
  <div class="doc-header">
    <div class="doc-title">{_escape_html(title)}</div>
    <div class="doc-sub">{_escape_html(subtitle)}</div>
  </div>
  {body_html}
</body>
</html>
"""


class VaultStore:
    """Unified persistence adapter supporting Private GitHub Repo or Local Folder."""

    def __init__(
        self,
        github_repo: str = "",
        github_token: str = "",
        github_branch: str = "main",
        author_name: str = "Osama Khan",
        author_email: str = "osamakhan.lab@gmail.com",
        local_root: str = "local_vault",
    ):
        self.github_repo = (github_repo or "").strip()
        self.github_token = (github_token or "").strip()
        self.github_branch = (github_branch or "main").strip()
        self.author_name = (author_name or "Osama Khan").strip()
        self.author_email = (author_email or "osamakhan.lab@gmail.com").strip()
        self.local_root = local_root
        self.use_github = bool(self.github_repo and self.github_token)

        if not self.use_github:
            os.makedirs(self.local_root, exist_ok=True)

    @property
    def backend_label(self) -> str:
        if self.use_github:
            return f"GitHub Private Vault ({self.github_repo} @ {self.github_branch})"
        return f"Local Vault Mode (./{self.local_root})"

    def _gh_headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _gh_url(self, path: str) -> str:
        clean = path.lstrip("/")
        return f"https://api.github.com/repos/{self.github_repo}/contents/{clean}"

    def test_connection(self) -> Tuple[bool, str]:
        if not self.use_github:
            return True, f"Local storage ready at ./{self.local_root}"
        try:
            r = requests.get(
                f"https://api.github.com/repos/{self.github_repo}",
                headers=self._gh_headers(),
                timeout=12,
            )
            if r.status_code == 200:
                info = r.json()
                vis = "Private" if info.get("private") else "Public"
                return True, f"Connected to {self.github_repo} ({vis})"
            return False, f"GitHub API HTTP {r.status_code}: {r.text[:180]}"
        except Exception as exc:
            return False, f"Connection error: {exc}"

    def _get_file_sha(self, path: str) -> Optional[str]:
        r = requests.get(
            self._gh_url(path),
            headers=self._gh_headers(),
            params={"ref": self.github_branch},
            timeout=15,
        )
        if r.status_code == 200:
            return r.json().get("sha")
        return None

    def read_text(self, path: str) -> Optional[str]:
        if not self.use_github:
            full = os.path.join(self.local_root, path)
            if not os.path.exists(full):
                return None
            with open(full, "r", encoding="utf-8") as fh:
                return fh.read()

        r = requests.get(
            self._gh_url(path),
            headers=self._gh_headers(),
            params={"ref": self.github_branch},
            timeout=15,
        )
        if r.status_code == 404:
            return None
        r.raise_for_status()
        data = r.json()
        raw_b64 = data.get("content", "")
        return base64.b64decode(raw_b64).decode("utf-8")

    def write_text(self, path: str, content: str, commit_message: str) -> str:
        """Write text to GitHub (returns short commit SHA) or local file (returns 'local')."""
        if not self.use_github:
            full = os.path.join(self.local_root, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as fh:
                fh.write(content)
            return "local"

        sha = self._get_file_sha(path)
        payload: Dict[str, Any] = {
            "message": commit_message,
            "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
            "branch": self.github_branch,
            "committer": {"name": self.author_name, "email": self.author_email},
            "author": {"name": self.author_name, "email": self.author_email},
        }
        if sha:
            payload["sha"] = sha

        r = requests.put(
            self._gh_url(path),
            headers=self._gh_headers(),
            json=payload,
            timeout=20,
        )
        if r.status_code not in (200, 201):
            raise RuntimeError(f"GitHub write failed ({r.status_code}): {r.text[:250]}")
        commit_sha = (r.json().get("commit") or {}).get("sha", "")
        return commit_sha[:10] if commit_sha else "committed"

    def list_files_recursive(self, prefix: str, suffix: str = ".json") -> List[str]:
        """List all files under a prefix ending with suffix."""
        clean_prefix = prefix.strip("/")
        if not self.use_github:
            base = os.path.join(self.local_root, clean_prefix)
            if not os.path.exists(base):
                return []
            found: List[str] = []
            for root, _, files in os.walk(base):
                for fname in files:
                    if fname.endswith(suffix):
                        rel = os.path.relpath(os.path.join(root, fname), self.local_root)
                        found.append(rel.replace(os.sep, "/"))
            return sorted(found)

        # Use Git Trees API for single-call recursive listing
        ref_url = f"https://api.github.com/repos/{self.github_repo}/git/trees/{self.github_branch}"
        r = requests.get(
            ref_url,
            headers=self._gh_headers(),
            params={"recursive": "1"},
            timeout=20,
        )
        if r.status_code in (404, 409):
            return []
        r.raise_for_status()
        tree = r.json().get("tree", [])
        prefix_slash = f"{clean_prefix}/"
        return sorted(
            item["path"]
            for item in tree
            if item.get("type") == "blob"
            and item.get("path", "").startswith(prefix_slash)
            and item.get("path", "").endswith(suffix)
        )

    # ---- Courses Registry ----
    def load_courses(self) -> List[Dict[str, str]]:
        raw = self.read_text("config/courses.json")
        if not raw:
            return list(DEFAULT_COURSES)
        try:
            data = json.loads(raw)
            if isinstance(data, list) and data:
                return data
        except Exception:
            pass
        return list(DEFAULT_COURSES)

    def save_courses(self, courses: List[Dict[str, str]]) -> str:
        text = json.dumps(courses, indent=2, ensure_ascii=False)
        return self.write_text("config/courses.json", text, "Update MPhil course registry")

    # ---- Lectures ----
    def load_lectures(self) -> List[Dict[str, Any]]:
        paths = self.list_files_recursive("lectures", suffix=".json")
        records: List[Dict[str, Any]] = []
        for p in paths:
            raw = self.read_text(p)
            if not raw:
                continue
            try:
                rec = json.loads(raw)
                rec["_json_path"] = p
                records.append(rec)
            except Exception:
                continue
        records.sort(
            key=lambda x: (
                str(x.get("semester", "S1")),
                str(x.get("course_code", "")),
                int(x.get("week", 0)),
                int(x.get("lecture_num", 0)),
                str(x.get("lecture_date", "")),
            )
        )
        return records

    def save_lecture(self, rec: Dict[str, Any]) -> Tuple[str, str]:
        sem = slugify(rec.get("semester", "S1").upper(), 8)
        code = slugify(rec.get("course_code", "GEN").upper(), 16)
        stem = rec.get("stem") or build_lecture_stem(
            sem, code, int(rec.get("lecture_num", 1)), rec.get("topic", "Lecture")
        )
        rec["stem"] = stem

        json_path = f"lectures/{sem}/{code}/{stem}.json"
        md_path = f"lectures/{sem}/{code}/{stem}.md"

        md_text = render_lecture_markdown(rec)
        # Serial commits to avoid GitHub concurrent-write conflicts
        sha_md = self.write_text(md_path, md_text, f"Lecture: {stem} (Markdown)")
        rec["git_commit_sha"] = sha_md
        json_text = json.dumps(rec, indent=2, ensure_ascii=False)
        sha_json = self.write_text(json_path, json_text, f"Lecture: {stem} (Metadata)")
        return stem, sha_json

    # ---- Research Log (Append-Only ELN) ----
    def load_research_entries(self) -> List[Dict[str, Any]]:
        paths = self.list_files_recursive("research_log", suffix=".json")
        entries: List[Dict[str, Any]] = []
        for p in paths:
            raw = self.read_text(p)
            if not raw:
                continue
            try:
                rec = json.loads(raw)
                rec["_json_path"] = p
                entries.append(rec)
            except Exception:
                continue
        entries.sort(key=lambda x: str(x.get("created_utc", "")), reverse=True)
        return entries

    def save_research_entry(self, rec: Dict[str, Any], is_followup: bool = False) -> Tuple[str, str]:
        entry_id = rec["entry_id"]
        created_date = (rec.get("created_utc") or "")[:7] or now_timestamps()["pkt_date"][:7]
        ym = created_date  # YYYY-MM
        json_path = rec.get("_json_path") or f"research_log/{ym}/{entry_id}.json"
        md_path = json_path[:-5] + ".md"

        to_save = {k: v for k, v in rec.items() if not k.startswith("_")}
        md_text = render_research_markdown(to_save)
        action = "Follow-up" if is_followup else "ELN Entry"
        sha_md = self.write_text(md_path, md_text, f"{action}: {entry_id} — {to_save.get('title', '')[:50]}")
        if not to_save.get("git_commit_sha") or to_save.get("git_commit_sha") == "local":
            to_save["git_commit_sha"] = sha_md
        else:
            to_save["last_commit_sha"] = sha_md
        json_text = json.dumps(to_save, indent=2, ensure_ascii=False)
        sha_json = self.write_text(json_path, json_text, f"{action} metadata: {entry_id}")
        return entry_id, sha_json

    # ---- Full Vault ZIP Backup ----
    def build_backup_zip(self) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for folder in ("config", "lectures", "research_log"):
                for ext in (".json", ".md"):
                    for rel_path in self.list_files_recursive(folder, suffix=ext):
                        content = self.read_text(rel_path)
                        if content is not None:
                            zf.writestr(rel_path, content.encode("utf-8"))
        return buf.getvalue()
