# DPDP Policy Review — Compliance Checker

An academic privacy-policy review prototype: upload UTF-8 text or a text-bearing PDF, or retrieve a public privacy-policy URL.
A Sentence Transformer compares policy excerpts against a small, six-item DPDP Act 2023 checklist and produces traceable
match candidates, a heuristic alignment score, a chart and an authenticated PDF report. SQLite stores scan summaries.

**Not a legal compliance assessment.** The checklist samples Sections 5, 6, 8, 11, 12 and 13 of the
[Digital Personal Data Protection Act, 2023](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf).
It does not establish compliance with all provisions, later rules, their commencement dates or actual organizational controls.
A qualified human reviewer must evaluate the evidence, relevant obligations and applicability.

## Run locally

With Docker Desktop / Docker Compose:
```sh
docker compose up --build
```
Open http://localhost:5173 and choose **Open local demo**. Backend health is at http://localhost:8000/.
Ports bind to loopback. Scan summaries and reports are written to a named Docker volume. The first real analysis loads the
all-MiniLM-L6-v2 model from Hugging Face; internet and sufficient disk/memory are required.

Without Docker:

```sh
cd dpdp-backend
python -m venv .venv
# Activate the virtual environment for your OS
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

In a separate terminal:
```sh
cd dpdp-frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Use a new database for this development copy. The original project database is deliberately not included; importing older
schemas requires a migration. TXT and PDF uploads are limited to 5 MiB, 50 PDF pages and bounded extracted text.

## Architecture and verification

- React/Vite frontend, FastAPI API, SQLAlchemy/SQLite, Sentence Transformers, ReportLab and Matplotlib.
- DNS-pinned public HTTP(S) retrieval, bounded redirects and response sizes; server-side operator sessions; per-scan report identifiers.
- GitHub Actions runs the backend security/integration tests using a deterministic test embedding model, and builds the frontend.
  This verifies authentication, rejected private destinations, uploads, database history, PDF/chart generation and report access;
  it does not benchmark real-model accuracy. A real-model smoke test and Docker deployment validation remain separate.
- The local demo is not for public hosting. See [SECURITY.md](SECURITY.md) for production configuration limitations.

## Provenance and credits

Independent development copy of the NIIT University team capstone originally developed by Lakshya Devjani and
[Lokesh Reddy](https://github.com/lokeshreddy47). The original source snapshot is
[commit 509e844](https://github.com/lokeshreddy47/dpdp-compliance-checker---error/tree/509e844916962447a39aa795174740226064fb90).
The earlier histories, environment files, databases, generated reports and legacy public-tunnel guides were not imported.
No new open-source license is asserted. This repository remains private while permissions and development are reviewed.
