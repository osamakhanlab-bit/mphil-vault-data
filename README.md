# MPhil Vault v1.1 — Course Organizer & Timestamped Research ELN

A dual-workspace Streamlit web app designed for MPhil coursework and thesis management:
1. **Sequential Lecture Organizer (`01 LECTURE ORGANIZER`)**: Stores notes in strict `Semester -> Course -> Syllabus Week -> Lecture #` order (`S1_BT727_L01_Topic.md/.json`), tracks 16-week syllabus coverage, and compiles one-click Exam Study Booklets (`.md` + print-to-PDF `.html`).
2. **Append-Only Timestamped Research Log (`02 RESEARCH LOG (ELN)`)**: Automatically stamps every entry with PKT (`UTC+5`) and UTC timestamps plus an immutable Git commit SHA, tags entries by MPhil workstream (`Scope A`, `Scope B`, `Scope C`, `OPUS Dev`, `Supervisor Gates`, `Literature`) and thesis chapter, supports append-only follow-ups/corrections, and exports chapter-filtered thesis drafts (`.md`, `.html`, `.csv`).

## Zero-Cost Private Deployment (5 Minutes)

> **Smart Free-Tier Tip:** Streamlit Community Cloud allows 1 private app repo. Keep your **app code repo** separate from your **private data repo** so your notes and research data stay 100% private AND protected by your app password.

1. **Create a PRIVATE data repo on GitHub:**
   - Name: `mphil-vault-data` (set visibility to **Private**, initialize with a README so `main` branch exists).
2. **Create a Fine-Grained Personal Access Token on GitHub:**
   - GitHub -> Settings -> Developer settings -> Personal access tokens -> Fine-grained tokens -> Generate new token.
   - Repository access: **Only select repositories** -> pick `mphil-vault-data`.
   - Repository permissions: **Contents -> Read and write**. Copy the token.
3. **Upload this app (`app.py`, `storage.py`, `requirements.txt`, `.streamlit/config.toml`, `README.md`) to a GitHub repo (e.g., `mphil-vault`).**
4. **Deploy on [share.streamlit.io](https://share.streamlit.io):**
   - Select your `mphil-vault` repo -> Branch `main` -> Main file `app.py`.
   - Click **Advanced settings -> Secrets** and paste:
     ```toml
     APP_PASSWORD = "your-strong-password"
     GITHUB_REPO = "osamakhanlab-bit/mphil-vault-data"
     GITHUB_BRANCH = "main"
     GITHUB_TOKEN = "github_pat_your_token_here"
     COMMIT_AUTHOR_NAME = "Osama Khan"
     COMMIT_AUTHOR_EMAIL = "osamakhan.lab@gmail.com"
     ```
   - Click **Deploy**.

## Local Laptop Run (Offline Mode)
```bash
pip install -r requirements.txt
streamlit run app.py
```
Without secrets configured, entries save locally under `./local_vault/`.
