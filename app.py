"""
MPhil Vault v1.1 — Sequential Lecture Organizer & Timestamped Research Log (Mini-ELN)
Built for Osama Khan (MPhil Biotechnology)
"""

from __future__ import annotations

import hmac
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

import storage as stg

st.set_page_config(
    page_title="MPhil Vault — Courses & Research ELN",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ------------------------------------------------------------------------------
# CLEAN ACADEMIC CSS (ZERO EMOJIS, HIGH READABILITY ON LAPTOP & MOBILE)
# ------------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'IBM Plex Sans', sans-serif;
    color: #0f172a;
}
code, pre {
    font-family: 'JetBrains Mono', monospace !important;
}
.vault-header {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
    color: #f8fafc;
    border-radius: 12px;
    padding: 18px 24px;
    margin-bottom: 18px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
}
.vault-title {
    font-size: 1.55rem;
    font-weight: 700;
    letter-spacing: 0.3px;
    margin: 0;
}
.vault-sub {
    color: #cbd5e1;
    font-size: 0.86rem;
    margin-top: 4px;
}
.vault-pill {
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.28);
    color: #f8fafc;
    padding: 5px 12px;
    border-radius: 6px;
    font-size: 0.76rem;
    font-weight: 600;
    letter-spacing: 0.4px;
}
.kpi-card {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    padding: 14px 16px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
}
.kpi-label {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    color: #64748b;
    font-weight: 600;
}
.kpi-val {
    font-size: 1.45rem;
    font-weight: 700;
    color: #1e3a8a;
    margin-top: 4px;
}
.kpi-sub {
    font-size: 0.76rem;
    color: #475569;
    margin-top: 2px;
}
.week-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 8px 0 14px 0;
}
.wk-done {
    background: #dbeafe;
    border: 1px solid #2563eb;
    color: #1e3a8a;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 0.78rem;
    font-weight: 600;
}
.wk-empty {
    background: #f1f5f9;
    border: 1px solid #cbd5e1;
    color: #64748b;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 0.78rem;
}
</style>
""",
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------------------
# SECRETS & PASSWORD GATE
# ------------------------------------------------------------------------------
def get_secret(key: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(key, default))
    except Exception:
        return default


def require_auth():
    expected_pw = get_secret("APP_PASSWORD", "").strip()
    if not expected_pw:
        return
    if st.session_state.get("vault_authed"):
        return

    st.markdown(
        """
        <div class="vault-header">
            <div>
                <div class="vault-title">MPhil Vault — Private Access</div>
                <div class="vault-sub">Sequential Course Organizer &amp; Timestamped Research ELN</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.form("login_form"):
        entered = st.text_input("Vault Password", type="password", placeholder="Enter your APP_PASSWORD")
        submitted = st.form_submit_button("Unlock Vault", type="primary")
        if submitted:
            if hmac.compare_digest(entered, expected_pw):
                st.session_state["vault_authed"] = True
                st.rerun()
            else:
                st.error("Incorrect password.")
    st.stop()


require_auth()


# ------------------------------------------------------------------------------
# INITIALIZE BACKEND & CACHED LOADERS
# ------------------------------------------------------------------------------
def build_store() -> stg.VaultStore:
    return stg.VaultStore(
        github_repo=get_secret("GITHUB_REPO", ""),
        github_token=get_secret("GITHUB_TOKEN", ""),
        github_branch=get_secret("GITHUB_BRANCH", "main"),
        author_name=get_secret("COMMIT_AUTHOR_NAME", "Osama Khan"),
        author_email=get_secret("COMMIT_AUTHOR_EMAIL", "osamakhan.lab@gmail.com"),
    )


store = build_store()


@st.cache_data(ttl=120, show_spinner=False)
def cached_load_courses(_backend_id: str) -> List[Dict[str, str]]:
    return store.load_courses()


@st.cache_data(ttl=120, show_spinner=False)
def cached_load_lectures(_backend_id: str) -> List[Dict[str, Any]]:
    return store.load_lectures()


@st.cache_data(ttl=120, show_spinner=False)
def cached_load_research(_backend_id: str) -> List[Dict[str, Any]]:
    return store.load_research_entries()


def refresh_all():
    cached_load_courses.clear()
    cached_load_lectures.clear()
    cached_load_research.clear()


def build_research_exports(entries: List[Dict[str, Any]], heading: str, subtitle: str, ts_stamp: Dict[str, str]):
    """Build chronological Markdown, printable HTML, and CSV summary exports for research entries."""
    ordered = sorted(entries, key=lambda x: str(x.get("created_utc", "")))
    md_text = (
        f"# {heading}\n"
        f"- **Compiled:** {ts_stamp['pkt_display']}\n"
        f"- **Entries (Chronological):** {len(ordered)}\n\n---\n\n"
        + "\n\n---\n\n".join(stg.render_research_markdown(x) for x in ordered)
    )
    html_text = stg.markdown_to_printable_html(
        heading,
        f"{subtitle} | Compiled {ts_stamp['pkt_display']} | {len(ordered)} Entries",
        md_text,
    )
    df = pd.DataFrame([
        {
            "Entry_ID": x.get("entry_id"),
            "Date_PKT": x.get("created_pkt"),
            "Workstream": x.get("workstream"),
            "Chapter": x.get("chapter"),
            "Organisms": "; ".join(x.get("organisms", [])),
            "Status": x.get("status"),
            "Title": x.get("title"),
            "Software_Protocol": x.get("software_protocol"),
            "Git_SHA": x.get("git_commit_sha", ""),
            "FollowUps": len(x.get("addenda", [])),
        }
        for x in ordered
    ])
    return md_text, html_text, df.to_csv(index=False)


backend_key = store.backend_label
courses = cached_load_courses(backend_key)
lectures = cached_load_lectures(backend_key)
research_entries = cached_load_research(backend_key)
ts_now = stg.now_timestamps()


# ------------------------------------------------------------------------------
# HEADER & SIDEBAR
# ------------------------------------------------------------------------------
st.markdown(
    f"""
    <div class="vault-header">
        <div>
            <div class="vault-title">MPhil Vault — Courses &amp; Research ELN</div>
            <div class="vault-sub">Sequential Lecture Archive &bull; Append-Only Timestamped Lab Notebook &bull; Thesis Compiler</div>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <span class="vault-pill">{ts_now['pkt_display']}</span>
            <span class="vault-pill">{'GITHUB PRIVATE REPO' if store.use_github else 'LOCAL MODE'}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### VAULT STATUS")
    st.caption(store.backend_label)
    if not store.use_github:
        st.warning(
            "Running in **Local Mode** (`./local_vault`). On Streamlit Community Cloud, "
            "add `GITHUB_REPO` and `GITHUB_TOKEN` in **App Settings -> Secrets** so entries persist permanently."
        )

    col_sb1, col_sb2 = st.columns(2)
    if col_sb1.button("Refresh Sync", use_container_width=True):
        refresh_all()
        st.rerun()
    if col_sb2.button("Test Backend", use_container_width=True):
        ok, msg = store.test_connection()
        if ok:
            st.success(msg)
        else:
            st.error(msg)

    st.divider()
    st.markdown("### SUMMARY")
    st.metric("Courses Tracked", len(courses))
    st.metric("Lectures Archived", len(lectures))
    st.metric("Research ELN Entries", len(research_entries))

    st.divider()
    st.markdown("### FULL BACKUP")
    if st.button("Prepare Full Vault (.ZIP)", use_container_width=True):
        st.session_state["backup_zip_bytes"] = store.build_backup_zip()
    if st.session_state.get("backup_zip_bytes"):
        st.download_button(
            "Download MPhil_Vault_Backup.zip",
            data=st.session_state["backup_zip_bytes"],
            file_name=f"MPhil_Vault_Backup_{ts_now['pkt_date']}.zip",
            mime="application/zip",
            use_container_width=True,
        )

    if get_secret("APP_PASSWORD", "").strip():
        st.divider()
        if st.button("Lock Vault", use_container_width=True):
            st.session_state["vault_authed"] = False
            st.rerun()


# ------------------------------------------------------------------------------
# MAIN WORKSPACES (3 FOCUSED TABS)
# ------------------------------------------------------------------------------
tab_lect, tab_eln, tab_export = st.tabs([
    "01  LECTURE ORGANIZER",
    "02  RESEARCH LOG (ELN)",
    "03  THESIS COMPILER & COURSES",
])


# ==============================================================================
# TAB 1: SEQUENTIAL MPHIL LECTURE ORGANIZER
# ==============================================================================
with tab_lect:
    left_col, right_col = st.columns([1.05, 1.35], gap="large")

    with left_col:
        st.markdown("#### LOG NEW LECTURE NOTE")
        course_labels = [f"{c['semester']} | {c['code']} — {c['title']}" for c in courses]
        if not course_labels:
            st.info("Add a course in Tab 03 first.")
        else:
            sel_course_idx = st.selectbox(
                "Course",
                range(len(courses)),
                format_func=lambda i: course_labels[i],
                key="lect_course_sel",
            )
            sel_course = courses[sel_course_idx]

            existing_nums = [
                int(x.get("lecture_num", 0))
                for x in lectures
                if x.get("semester") == sel_course["semester"]
                and x.get("course_code") == sel_course["code"]
            ]
            next_lnum = (max(existing_nums) + 1) if existing_nums else 1

            with st.form("new_lecture_form", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                week_num = c1.number_input("Syllabus Week", min_value=1, max_value=20, value=1, step=1)
                lect_num = c2.number_input("Lecture #", min_value=1, max_value=99, value=next_lnum, step=1)
                lect_date = c3.date_input("Lecture Date")

                c4, c5 = st.columns([1, 2])
                instructor = c4.text_input("Instructor", value=sel_course.get("instructor", "TBD"))
                topic = c5.text_input("Lecture Topic / Title", placeholder="e.g., Prokaryotic vs Eukaryotic Promoters")

                core_concepts = st.text_area(
                    "Core Concepts & Mechanisms",
                    height=130,
                    placeholder="Key pathways, mechanisms, definitions, and structured notes...",
                )
                techniques = st.text_area(
                    "Techniques & Instrumentation",
                    height=75,
                    placeholder="PCR, sequencing, statistical tests, lab assays...",
                )
                terminology = st.text_input(
                    "Key Terminology & Organisms",
                    placeholder="Comma-separated key terms, enzymes, genes, or microbes",
                )
                exam_points = st.text_area(
                    "Exam / Viva High-Yield Points",
                    height=95,
                    placeholder="Likely 5-mark / 10-mark exam points or viva traps...",
                )
                questions = st.text_area(
                    "Questions to Clarify",
                    height=65,
                    placeholder="Anything to ask the instructor or double-check...",
                )
                research_spark = st.text_area(
                    "Research Spark (Thesis Connection — Optional)",
                    height=65,
                    placeholder="How this lecture connects to your MPhil thesis or methods...",
                )
                attachment_url = st.text_input(
                    "Scan / Slides / Video Link (Optional)",
                    placeholder="Google Drive link to CamScanner PDF or YouTube lecture URL",
                )

                submitted = st.form_submit_button("SAVE LECTURE SEQUENTIALLY", type="primary", use_container_width=True)
                if submitted:
                    if not topic.strip():
                        st.error("Please enter a Lecture Topic before saving.")
                    else:
                        ts = stg.now_timestamps()
                        stem = stg.build_lecture_stem(
                            sel_course["semester"], sel_course["code"], int(lect_num), topic
                        )
                        rec = {
                            "stem": stem,
                            "semester": sel_course["semester"],
                            "course_code": sel_course["code"],
                            "course_title": sel_course["title"],
                            "instructor": instructor.strip() or "TBD",
                            "week": int(week_num),
                            "lecture_num": int(lect_num),
                            "lecture_date": str(lect_date),
                            "topic": topic.strip(),
                            "core_concepts": core_concepts.strip(),
                            "techniques": techniques.strip(),
                            "terminology": terminology.strip(),
                            "exam_points": exam_points.strip(),
                            "questions": questions.strip(),
                            "research_spark": research_spark.strip(),
                            "attachment_url": attachment_url.strip(),
                            "created_pkt": ts["pkt_display"],
                            "created_utc": ts["utc_iso"],
                            "updated_pkt": ts["pkt_display"],
                            "updated_utc": ts["utc_iso"],
                        }
                        try:
                            with st.spinner("Saving Markdown + JSON record..."):
                                saved_stem, commit_sha = store.save_lecture(rec)
                            refresh_all()
                            st.success(f"Saved `{saved_stem}` (ref: `{commit_sha}`).")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Save failed: {exc}")

    with right_col:
        st.markdown("#### SEQUENTIAL SYLLABUS TIMELINE")
        f1, f2, f3 = st.columns([1, 1.5, 1.5])
        sem_opts = ["All"] + sorted({c["semester"] for c in courses})
        f_sem = f1.selectbox("Semester", sem_opts, key="f_lect_sem")
        course_opts = ["All"] + sorted({c["code"] for c in courses if f_sem == "All" or c["semester"] == f_sem})
        f_course = f2.selectbox("Course Filter", course_opts, key="f_lect_course")
        f_search = f3.text_input("Search Notes", placeholder="Keyword in topic/notes...", key="f_lect_q")

        filtered_lects = [
            x for x in lectures
            if (f_sem == "All" or x.get("semester") == f_sem)
            and (f_course == "All" or x.get("course_code") == f_course)
            and (
                not f_search.strip()
                or f_search.strip().lower() in (
                    f"{x.get('topic','')} {x.get('core_concepts','')} {x.get('exam_points','')} {x.get('terminology','')}"
                ).lower()
            )
        ]

        if f_course != "All":
            wk_counts: Dict[int, int] = {}
            for x in filtered_lects:
                w = int(x.get("week", 0))
                wk_counts[w] = wk_counts.get(w, 0) + 1
            chips = []
            for w in range(1, 17):
                if w in wk_counts:
                    chips.append(f'<span class="wk-done">W{w:02d} ({wk_counts[w]})</span>')
                else:
                    chips.append(f'<span class="wk-empty">W{w:02d}</span>')
            st.markdown(f"**Syllabus Coverage — {f_course} (Weeks 1–16)**")
            st.markdown(f'<div class="week-strip">{"".join(chips)}</div>', unsafe_allow_html=True)

        if not filtered_lects:
            st.info("No lectures logged for this filter yet. Add your first lecture on the left.")
        else:
            st.caption(f"Showing {len(filtered_lects)} lecture(s) sorted strictly by Semester -> Course -> Week -> Lecture #.")
            for rec in filtered_lects:
                header_txt = (
                    f"{rec.get('semester')} · {rec.get('course_code')} · W{int(rec.get('week', 1)):02d} · "
                    f"L{int(rec.get('lecture_num', 1)):02d} — {rec.get('topic')} ({rec.get('lecture_date')})"
                )
                with st.expander(header_txt, expanded=False):
                    md_view = stg.render_lecture_markdown(rec)
                    st.markdown(md_view)
                    dl1, dl2 = st.columns(2)
                    dl1.download_button(
                        "Download .MD",
                        data=md_view.encode("utf-8"),
                        file_name=f"{rec.get('stem', 'lecture')}.md",
                        mime="text/markdown",
                        key=f"dl_md_{rec.get('stem')}",
                        use_container_width=True,
                    )
                    html_single = stg.markdown_to_printable_html(
                        f"{rec.get('course_code')} — L{int(rec.get('lecture_num', 1)):02d}: {rec.get('topic')}",
                        f"Week {rec.get('week')} | {rec.get('lecture_date')} | Instructor: {rec.get('instructor')}",
                        md_view,
                    )
                    dl2.download_button(
                        "Printable HTML (Save as PDF)",
                        data=html_single.encode("utf-8"),
                        file_name=f"{rec.get('stem', 'lecture')}.html",
                        mime="text/html",
                        key=f"dl_html_{rec.get('stem')}",
                        use_container_width=True,
                    )


# ==============================================================================
# TAB 2: TIMESTAMPED DAILY RESEARCH & THESIS LOG (APPEND-ONLY MINI-ELN)
# ==============================================================================
with tab_eln:
    # 1-Click Full Research Log Download Bar right at the top of Tab 02
    if research_entries:
        full_md, full_html, full_csv = build_research_exports(
            research_entries,
            "MPhil Research Log — Complete Timestamped Record",
            "All Workstreams & Chapters",
            ts_now,
        )
        dl_bar_l, dl_bar_1, dl_bar_2, dl_bar_3 = st.columns([2.1, 1, 1.15, 1])
        dl_bar_l.markdown(
            f"**QUICK EXPORT — FULL RESEARCH LOG** &nbsp; "
            f"<span style='color:#475569;font-size:0.85rem;'>({len(research_entries)} timestamped entries, chronological)</span>",
            unsafe_allow_html=True,
        )
        dl_bar_1.download_button(
            "Download Full Log (.MD)",
            data=full_md.encode("utf-8"),
            file_name=f"MPhil_Full_Research_Log_{ts_now['pkt_date']}.md",
            mime="text/markdown",
            key="eln_top_dl_md",
            use_container_width=True,
        )
        dl_bar_2.download_button(
            "Printable HTML (PDF)",
            data=full_html.encode("utf-8"),
            file_name=f"MPhil_Full_Research_Log_{ts_now['pkt_date']}.html",
            mime="text/html",
            key="eln_top_dl_html",
            use_container_width=True,
        )
        dl_bar_3.download_button(
            "Summary Table (.CSV)",
            data=full_csv.encode("utf-8"),
            file_name=f"MPhil_Research_Log_Summary_{ts_now['pkt_date']}.csv",
            mime="text/csv",
            key="eln_top_dl_csv",
            use_container_width=True,
        )
        st.divider()

    eln_left, eln_right = st.columns([1.05, 1.35], gap="large")

    with eln_left:
        st.markdown("#### NEW TIMESTAMPED RESEARCH ENTRY")
        st.caption(
            "Every entry is automatically stamped with exact PKT + UTC time and saved append-only "
            "(plus an immutable Git commit SHA when connected to your private GitHub repo)."
        )

        with st.form("new_eln_form", clear_on_submit=True):
            r_title = st.text_input(
                "Entry Title",
                placeholder="e.g., OPUS 1.6.4 E-value ceiling patch & S. pyogenes verification",
            )
            e1, e2 = st.columns(2)
            r_workstream = e1.selectbox("Thesis Workstream", stg.WORKSTREAMS)
            r_chapter = e2.selectbox("Target Thesis Chapter", stg.THESIS_CHAPTERS)

            e3, e4 = st.columns(2)
            r_orgs = e3.multiselect(
                "Organism(s) / Target",
                stg.CORE_ORGANISMS,
                default=["Cross-Organism / General"],
            )
            r_status = e4.selectbox("Entry Status", stg.ENTRY_STATUSES)

            r_version = st.text_input(
                "Software / Database / Protocol Version",
                placeholder="e.g., OPUS 1.6.4 | KEGG REST snapshot 2026-12-22 | Primer3",
            )
            r_obj = st.text_area(
                "Goal / Hypothesis / Decision",
                height=80,
                placeholder="What specific question, pipeline step, or assay is being tested today?",
            )
            r_obs = st.text_area(
                "Raw Observations, Metrics & Results",
                height=140,
                placeholder="Exact counts, accessions, E-values, BioSample pairs, PCR bands, OD600 values...",
            )
            r_artifacts = st.text_area(
                "Attached Files / Commit / Drive References",
                height=65,
                placeholder="e.g., tblastn_results.csv, ko_table.csv, Google Doc link, accession IDs",
            )
            r_next = st.text_input(
                "Immediate Next Action",
                placeholder="Smallest concrete next step for tomorrow...",
            )

            eln_submit = st.form_submit_button("STAMP & COMMIT RESEARCH ENTRY", type="primary", use_container_width=True)
            if eln_submit:
                if not r_title.strip() or not r_obs.strip():
                    st.error("Please enter both an Entry Title and Raw Observations before committing.")
                else:
                    ts = stg.now_timestamps()
                    entry_id = f"ELN-{ts['id_stamp']}-UTC"
                    rec = {
                        "entry_id": entry_id,
                        "title": r_title.strip(),
                        "workstream": r_workstream,
                        "chapter": r_chapter,
                        "organisms": r_orgs or ["Cross-Organism / General"],
                        "status": r_status,
                        "software_protocol": r_version.strip(),
                        "objective": r_obj.strip(),
                        "observations": r_obs.strip(),
                        "artifacts": r_artifacts.strip(),
                        "next_action": r_next.strip(),
                        "created_pkt": ts["pkt_display"],
                        "created_utc": ts["utc_iso"],
                        "addenda": [],
                    }
                    try:
                        with st.spinner("Stamping and saving immutable research entry..."):
                            saved_id, commit_sha = store.save_research_entry(rec, is_followup=False)
                        refresh_all()
                        st.success(f"Stamped `{saved_id}` at {ts['pkt_display']} (ref: `{commit_sha}`).")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Commit failed: {exc}")

    with eln_right:
        st.markdown("#### CHRONOLOGICAL RESEARCH TIMELINE (APPEND-ONLY)")
        ef1, ef2, ef3 = st.columns([1.2, 1.2, 1.1])
        f_ws = ef1.selectbox("Workstream", ["All"] + stg.WORKSTREAMS, key="f_eln_ws")
        f_ch = ef2.selectbox("Chapter", ["All"] + stg.THESIS_CHAPTERS, key="f_eln_ch")
        f_st = ef3.selectbox("Status", ["All"] + stg.ENTRY_STATUSES, key="f_eln_st")
        f_q = st.text_input("Search Research Log", placeholder="Search gene, accession, strain, method...", key="f_eln_q")

        filtered_eln = [
            x for x in research_entries
            if (f_ws == "All" or x.get("workstream") == f_ws)
            and (f_ch == "All" or x.get("chapter") == f_ch)
            and (f_st == "All" or x.get("status") == f_st)
            and (
                not f_q.strip()
                or f_q.strip().lower() in (
                    f"{x.get('title','')} {x.get('objective','')} {x.get('observations','')} "
                    f"{x.get('artifacts','')} {' '.join(x.get('organisms', []))}"
                ).lower()
            )
        ]

        if not filtered_eln:
            st.info("No research entries match this filter yet. Log your first Day 1 update on the left.")
        else:
            st.caption(f"Showing {len(filtered_eln)} timestamped entry/entries (newest first).")
            if len(filtered_eln) < len(research_entries):
                filt_md, filt_html, _ = build_research_exports(
                    filtered_eln,
                    f"MPhil Research Log — Filtered ({f_ws} | {f_ch})",
                    f"Status: {f_st}",
                    ts_now,
                )
                fd1, fd2 = st.columns(2)
                fd1.download_button(
                    f"Download Filtered ({len(filtered_eln)}) .MD",
                    data=filt_md.encode("utf-8"),
                    file_name=f"MPhil_Filtered_Log_{ts_now['pkt_date']}.md",
                    mime="text/markdown",
                    key="eln_filt_dl_md",
                    use_container_width=True,
                )
                fd2.download_button(
                    f"Download Filtered ({len(filtered_eln)}) HTML",
                    data=filt_html.encode("utf-8"),
                    file_name=f"MPhil_Filtered_Log_{ts_now['pkt_date']}.html",
                    mime="text/html",
                    key="eln_filt_dl_html",
                    use_container_width=True,
                )
            for rec in filtered_eln:
                eid = rec.get("entry_id", "")
                n_add = len(rec.get("addenda", []))
                add_badge = f" · +{n_add} follow-up" if n_add else ""
                exp_label = (
                    f"{rec.get('created_pkt', '')[:16]} | [{rec.get('status', '')}] "
                    f"{rec.get('title', '')}{add_badge}"
                )
                with st.expander(exp_label, expanded=False):
                    eln_md_single = stg.render_research_markdown(rec)
                    st.markdown(eln_md_single)
                    edl1, edl2 = st.columns(2)
                    edl1.download_button(
                        "Download Entry (.MD)",
                        data=eln_md_single.encode("utf-8"),
                        file_name=f"{eid}_{stg.slugify(rec.get('title', 'entry'), 32)}.md",
                        mime="text/markdown",
                        key=f"dl_eln_md_{eid}",
                        use_container_width=True,
                    )
                    eln_html_single = stg.markdown_to_printable_html(
                        f"{eid} — {rec.get('title', '')}",
                        f"{rec.get('workstream', '')} | {rec.get('chapter', '')} | Logged {rec.get('created_pkt', '')}",
                        eln_md_single,
                    )
                    edl2.download_button(
                        "Printable HTML (Save as PDF)",
                        data=eln_html_single.encode("utf-8"),
                        file_name=f"{eid}_{stg.slugify(rec.get('title', 'entry'), 32)}.html",
                        mime="text/html",
                        key=f"dl_eln_html_{eid}",
                        use_container_width=True,
                    )

                    st.markdown("---")
                    st.markdown("**Append Timestamped Follow-Up / Correction** *(preserves original record)*")
                    with st.form(f"followup_{eid}", clear_on_submit=True):
                        fc1, fc2 = st.columns([1, 2.5])
                        kind = fc1.selectbox(
                            "Type",
                            ["Follow-Up Result", "Protocol Correction", "Supervisor Feedback", "Status Update"],
                            key=f"kind_{eid}",
                        )
                        new_status = fc2.selectbox(
                            "Update Status (Optional)",
                            ["(Keep Current)"] + stg.ENTRY_STATUSES,
                            key=f"stat_{eid}",
                        )
                        note_txt = st.text_area(
                            "Addendum Note",
                            height=80,
                            placeholder="Record updated metric, correction, or supervisor decision...",
                            key=f"note_{eid}",
                        )
                        if st.form_submit_button("APPEND FOLLOW-UP", use_container_width=True):
                            if not note_txt.strip():
                                st.error("Enter a note before appending.")
                            else:
                                ts_add = stg.now_timestamps()
                                updated_rec = dict(rec)
                                add_list = list(updated_rec.get("addenda", []))
                                add_list.append({
                                    "kind": kind,
                                    "note": note_txt.strip(),
                                    "timestamp_pkt": ts_add["pkt_display"],
                                    "timestamp_utc": ts_add["utc_iso"],
                                })
                                updated_rec["addenda"] = add_list
                                if new_status != "(Keep Current)":
                                    updated_rec["status"] = new_status
                                try:
                                    with st.spinner("Appending timestamped addendum..."):
                                        _, sha = store.save_research_entry(updated_rec, is_followup=True)
                                    refresh_all()
                                    st.success(f"Appended follow-up at {ts_add['pkt_display']} (ref: `{sha}`).")
                                    st.rerun()
                                except Exception as exc:
                                    st.error(f"Append failed: {exc}")


# ==============================================================================
# TAB 3: EXAM BOOKLET & THESIS CHAPTER COMPILER + COURSE MANAGEMENT
# ==============================================================================
with tab_export:
    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Active Courses</div>'
        f'<div class="kpi-val">{len(courses)}</div><div class="kpi-sub">Configured in Vault</div></div>',
        unsafe_allow_html=True,
    )
    k2.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Lectures Logged</div>'
        f'<div class="kpi-val">{len(lectures)}</div><div class="kpi-sub">Sequential Syllabus Order</div></div>',
        unsafe_allow_html=True,
    )
    k3.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Research ELN Entries</div>'
        f'<div class="kpi-val">{len(research_entries)}</div><div class="kpi-sub">PKT + UTC Timestamped</div></div>',
        unsafe_allow_html=True,
    )
    completed_eln = sum(1 for x in research_entries if x.get("status") in ("Completed / Pass", "Decision Locked"))
    k4.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Completed / Locked</div>'
        f'<div class="kpi-val">{completed_eln}</div><div class="kpi-sub">Verified Milestones</div></div>',
        unsafe_allow_html=True,
    )

    st.markdown("")
    comp_l, comp_r = st.columns(2, gap="large")

    with comp_l:
        st.markdown("#### 1. ONE-CLICK EXAM STUDY BOOKLET COMPILER")
        st.caption("Merges lectures in strict syllabus and lecture order for midterms or finals.")
        c_codes = sorted({c["code"] for c in courses})
        ex_course = st.selectbox("Select Course to Compile", c_codes, key="comp_course") if c_codes else None
        w1, w2 = st.columns(2)
        wk_start = w1.number_input("From Week", min_value=1, max_value=20, value=1)
        wk_end = w2.number_input("To Week", min_value=1, max_value=20, value=16)

        if ex_course:
            matched_lects = [
                x for x in lectures
                if x.get("course_code") == ex_course
                and int(wk_start) <= int(x.get("week", 0)) <= int(wk_end)
            ]
            st.write(f"**Matched Lectures:** `{len(matched_lects)}`")
            if matched_lects:
                compiled_md = (
                    f"# {ex_course} — Compiled Study Booklet (Weeks {int(wk_start)}–{int(wk_end)})\n"
                    f"- **Compiled:** {ts_now['pkt_display']}\n"
                    f"- **Total Lectures:** {len(matched_lects)}\n\n---\n\n"
                    + "\n\n---\n\n".join(stg.render_lecture_markdown(x) for x in matched_lects)
                )
                compiled_html = stg.markdown_to_printable_html(
                    f"{ex_course} Study Booklet (Weeks {int(wk_start)}–{int(wk_end)})",
                    f"Compiled {ts_now['pkt_display']} | {len(matched_lects)} Lectures",
                    compiled_md,
                )
                b1, b2 = st.columns(2)
                b1.download_button(
                    "Download Booklet (.MD)",
                    data=compiled_md.encode("utf-8"),
                    file_name=f"{ex_course}_W{int(wk_start):02d}-W{int(wk_end):02d}_Booklet.md",
                    mime="text/markdown",
                    use_container_width=True,
                )
                b2.download_button(
                    "Download Printable HTML (PDF)",
                    data=compiled_html.encode("utf-8"),
                    file_name=f"{ex_course}_W{int(wk_start):02d}-W{int(wk_end):02d}_Booklet.html",
                    mime="text/html",
                    use_container_width=True,
                )

    with comp_r:
        st.markdown("#### 2. THESIS CHAPTER & WORKSTREAM COMPILER")
        st.caption("Exports timestamped ELN entries chronologically to accelerate thesis writing.")
        t_ws = st.selectbox("Filter by Workstream", ["All"] + stg.WORKSTREAMS, key="comp_ws")
        t_ch = st.selectbox("Filter by Thesis Chapter", ["All"] + stg.THESIS_CHAPTERS, key="comp_ch")

        matched_eln = sorted(
            [
                x for x in research_entries
                if (t_ws == "All" or x.get("workstream") == t_ws)
                and (t_ch == "All" or x.get("chapter") == t_ch)
            ],
            key=lambda x: str(x.get("created_utc", "")),
        )
        st.write(f"**Matched ELN Entries:** `{len(matched_eln)}`")
        if matched_eln:
            thesis_md = (
                f"# MPhil Research Log Export — {t_ws} | {t_ch}\n"
                f"- **Compiled:** {ts_now['pkt_display']}\n"
                f"- **Entries (Chronological):** {len(matched_eln)}\n\n---\n\n"
                + "\n\n---\n\n".join(stg.render_research_markdown(x) for x in matched_eln)
            )
            thesis_html = stg.markdown_to_printable_html(
                f"MPhil Research Log — {t_ch}",
                f"Workstream: {t_ws} | Compiled {ts_now['pkt_display']} | {len(matched_eln)} Entries",
                thesis_md,
            )
            summary_df = pd.DataFrame([
                {
                    "Entry_ID": x.get("entry_id"),
                    "Date_PKT": x.get("created_pkt"),
                    "Workstream": x.get("workstream"),
                    "Chapter": x.get("chapter"),
                    "Organisms": "; ".join(x.get("organisms", [])),
                    "Status": x.get("status"),
                    "Title": x.get("title"),
                    "Software_Protocol": x.get("software_protocol"),
                    "Git_SHA": x.get("git_commit_sha", ""),
                    "FollowUps": len(x.get("addenda", [])),
                }
                for x in matched_eln
            ])
            tb1, tb2, tb3 = st.columns(3)
            tb1.download_button(
                "Export (.MD)",
                data=thesis_md.encode("utf-8"),
                file_name=f"Thesis_Export_{stg.slugify(t_ch)}_{ts_now['pkt_date']}.md",
                mime="text/markdown",
                use_container_width=True,
            )
            tb2.download_button(
                "Printable HTML",
                data=thesis_html.encode("utf-8"),
                file_name=f"Thesis_Export_{stg.slugify(t_ch)}_{ts_now['pkt_date']}.html",
                mime="text/html",
                use_container_width=True,
            )
            tb3.download_button(
                "Summary (.CSV)",
                data=summary_df.to_csv(index=False).encode("utf-8"),
                file_name=f"Thesis_Log_Table_{ts_now['pkt_date']}.csv",
                mime="text/csv",
                use_container_width=True,
            )

    st.divider()
    st.markdown("#### 3. COURSE REGISTRY (ADD SEMESTER 1 / 2 COURSES)")
    st.dataframe(pd.DataFrame(courses), use_container_width=True, hide_index=True)

    with st.expander("Add a New Course to Vault", expanded=False):
        with st.form("add_course_form", clear_on_submit=True):
            nc1, nc2, nc3, nc4 = st.columns([0.8, 1.1, 1.8, 1.3])
            n_sem = nc1.selectbox("Semester", ["S1", "S2", "S3", "S4"])
            n_code = nc2.text_input("Course Code", placeholder="e.g., BT730")
            n_title = nc3.text_input("Course Title", placeholder="e.g., Bioinformatics")
            n_inst = nc4.text_input("Instructor", placeholder="Dr. ...")
            n_focus = st.text_input("Key Syllabus Focus Areas", placeholder="Brief syllabus summary...")
            if st.form_submit_button("ADD COURSE", type="primary"):
                if not n_code.strip() or not n_title.strip():
                    st.error("Course Code and Course Title are required.")
                else:
                    updated = list(courses) + [{
                        "semester": n_sem,
                        "code": n_code.strip().upper(),
                        "title": n_title.strip(),
                        "instructor": n_inst.strip() or "TBD",
                        "focus": n_focus.strip(),
                    }]
                    try:
                        store.save_courses(updated)
                        refresh_all()
                        st.success(f"Added {n_sem} {n_code.strip().upper()} — {n_title.strip()}.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not save course: {exc}")
