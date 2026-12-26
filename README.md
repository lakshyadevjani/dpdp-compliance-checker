# DPDP Policy Review

An academic privacy-policy review assistant developed as an NIIT University capstone. Upload a UTF-8 text or text-bearing PDF, or retrieve a public policy URL in local mode. A pinned, quantized MiniLM sentence-transformer compares policy excerpts with a versioned checklist, returns candidate evidence and a text-alignment score, and generates a PDF report and chart. SQLite stores bounded scan summaries.

**Not a compliance certification or legal advice.** The 16 review topics sample Sections 5, 6, 8, 9, 10, 11, 12, 13, 14 and 16 of the [Digital Personal Data Protection Act, 2023](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf).
Thirteen general topics contribute to the alignment score; three contextual topics require independent applicability review and do not affect the score.
A similar excerpt can include negation or misleading claims; a missing excerpt is not evidence of a statutory violation. Actual controls, statutory exceptions and dates must be evaluated by a qualified human reviewer.

The [commencement notification of 13 November 2025](https://www.meity.gov.in/static/uploads/2025/11/c56ceae6c383460ca69577428d36828b.pdf) and [DPDP Rules, 2025](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf) provide phased implementation; the checklist is a readiness review, not a determination that all of the sampled obligations are currently in force. Checklist version: 2026-12-26.2.

## Run locally

Requires Docker Desktop / Docker Compose on an x86-64 machine supporting AVX2:
```sh
docker compose up --build
```

Open http://localhost:5173 and choose **Open local demo**. Backend health is at http://localhost:8000/health. Ports bind only to loopback. The image builds the UI and downloads verified MiniLM assets once (internet needed at build time). The local demo must never be exposed through a tunnel.

Without Docker (Python 3.11 and Node 22):
```sh
cd dpdp-backend
python -m venv .venv
# Activate the virtual environment for your OS
pip install -r requirements.txt
python -m services.semantic_model
uvicorn main:app --host 127.0.0.1 --port 8000
```
In a separate terminal:
```sh
cd dpdp-frontend
npm ci
npm run dev -- --host 127.0.0.1
```

## Architecture

- React/Vite UI, same-origin FastAPI production API, SQLAlchemy/SQLite.
- MiniLM-L6-v2 CPU inference with ONNX Runtime; pinned Hugging Face revision and verified model hash, tokenization, masked mean pooling, cosine similarity. No external AI service receives uploaded policy text.
- Authenticated sessions, bounded TXT/PDF extraction, local-only URL retrieval by default, isolated chart/PDF generation.
- GitHub Actions verifies application tests, production frontend build and dependency audit. The release workflow and Jenkins share the Docker build, test and production HTTP smoke script.
- Single-operator demo; upload only synthetic or public policy text. Reports may contain policy excerpts and older data are pruned on subsequent access; clear reports manually when done. No production-grade multi-user security or regulatory assurance.

## Host a password-protected demo

Build from this repository with Dockerfile path `dpdp-backend/Dockerfile`, build context the repository root. Configure a single instance with these environment variables through the host's secret/settings UI, never Git:

| Variable | Value |
|---|---|
| DPDP_MODE | production |
| DPDP_FRONTEND_DIR | /app/frontend |
| DPDP_ADMIN_USERNAME | a unique operator name |
| DPDP_ADMIN_PASSWORD_HASH | locally generated scrypt hash (see SECURITY.md) |
| DPDP_ALLOWED_ORIGINS | exact HTTPS origin; on Render defaults to RENDER_EXTERNAL_URL |
| DPDP_ENABLE_URL_FETCH | false |
| DATABASE_URL | sqlite:////app/runtime/dpdp_compliance.db |
| REPORT_DIR | /app/runtime/reports |

Health endpoint: `/api/health`. Start automatically with the image's command (respects the hosting provider's PORT). Runtime data on a free ephemeral host is lost upon restart. Do not use this demo for confidential information. See [SECURITY.md](SECURITY.md).

## Provenance and credits

Independent development copy of the NIIT University team capstone originally developed by Lakshya Devjani and [Lokesh Reddy](https://github.com/lokeshreddy47), published with contributor permission.
Original source snapshot: [commit 509e844](https://github.com/lokeshreddy47/dpdp-compliance-checker---error/tree/509e844916962447a39aa795174740226064fb90).
The earlier histories, environment files, databases, generated reports and legacy public-tunnel guides were deliberately excluded. No new open-source license is asserted.
MiniLM model: [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), Apache-2.0; model weights are fetched at build time, not redistributed in this source repository.
