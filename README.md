# MedExtract AI — Medical Document Intelligence

🚀 **[Live Demo](https://medextract-ai-k1fi.onrender.com)**

**Synthetic medical-document extraction workbench** — extract explicit information from a prescription image or lab report, check it against the source, correct candidate fields, and export a structured record.

This project is a portfolio prototype, not a medical device, diagnosis system, clinical decision support system, or production electronic health record. **Never upload real patient data.** The bundled records contain fictional names, fictional medicine/analyte labels, and illustrative values only.

## Screenshot

![MedExtract AI running locally with a synthetic prescription](docs/extraction.png)

## Highlights

- React workbench with document upload, previews, two synthetic samples, OCR source viewer and editable fields.
- FastAPI REST service with image validation, 8 MB/5-page limits and OCR using Tesseract; native text extraction for digital PDFs via PyMuPDF.
- Optional OpenCV grayscale/threshold preprocessing (Pillow fallback).
- Optional Gemini API-based information extraction with Pydantic schema validation; local rule-based extraction works without an API key for explicitly labeled sample-style records.
- Source matching discards candidate values without a verbatim source occurrence, shows the original matching line and page, and flags low OCR quality.
- Human review, draft/reviewed JSON export, and persistence of explicitly confirmed synthetic records using SQLite or PostgreSQL.
- Public demo mode disables arbitrary uploads, external LLM calls and database writes.
- Docker, Docker Compose, Render deployment configuration and GitHub Actions workflow.

## Architecture

```mermaid
flowchart LR
    A[React workbench] --> B[FastAPI]
    B --> C[Document validation]
    C --> D{Native PDF text?}
    D -->|Yes| E[PyMuPDF]
    D -->|No| F[OpenCV / Pillow + Tesseract]
    E --> G[Page text]
    F --> G
    G --> H[Local parser or opt-in Gemini]
    H --> I[Pydantic schema and source matching]
    I --> A
    A --> J[Human review]
    J --> K[Draft / reviewed JSON]
    J --> L[Optional reviewed record persistence]
    L --> M[(SQLite / PostgreSQL)]
```

## Quick start on Windows (PowerShell)

Prerequisites: Python 3.12, Node.js 20+ (22 recommended), npm, and Tesseract OCR with English language data. Install Tesseract for Windows using the distribution linked from the [Tesseract installation documentation](https://tesseract-ocr.github.io/tessdoc/Installation.html). Ensure `tesseract --version` and `tesseract --list-langs` work in PowerShell. If not, set `TESSERACT_CMD` in `.env` to the full executable path.

From the project root:

```powershell
Copy-Item .env.example .env
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt

cd frontend
npm ci
npm run build
cd ..

.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. No API key or database setup is required for the bundled samples. Swagger UI: **http://127.0.0.1:8000/docs**.

If you only want to run the already-built frontend included in the ZIP, skip the npm steps. The editable source and lockfile are also included.

### Developer mode

Run FastAPI as above in one terminal. In a second terminal:

```powershell
cd frontend
npm run dev
```

Vite will proxy `/api` to localhost:8000; open the URL it prints (usually http://localhost:5173).

### Linux / macOS

```bash
# Linux (Debian/Ubuntu): sudo apt-get install tesseract-ocr tesseract-ocr-eng
# macOS: brew install tesseract
cp .env.example .env
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

## Optional Gemini integration

1. Generate a Gemini API key in [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Configure your own local `.env`: `GEMINI_API_KEY=...` and select an available model using `GEMINI_MODEL` (default is configurable).
3. Restart FastAPI; choose **Gemini-assisted extraction** in the workbench.

The key stays on the server. The model is sent synthetic OCR text only when you explicitly select this mode. Do not put secrets in the frontend, screenshots, or Git. Do not use real health information. If the provider returns an error or invalid JSON, the server falls back to local rules and reports the fallback. Gemini live requests require a valid key and model access; tests mock the provider rather than sending data to it. See [Gemini API documentation](https://ai.google.dev/api/generate-content).

## Optional PostgreSQL and Docker

```bash
docker compose up --build
```

This starts the app at http://127.0.0.1:8000 and a PostgreSQL 16 instance reachable only inside the Compose network. The local demo password is for this isolated development setup only. The application creates the reviewed-record table on its first save. For an existing PostgreSQL instance, set `DATABASE_URL=postgresql://...` in your local .env; without that setting confirmed synthetic records save to `data/reviewed.db`. No raw document or OCR text is persisted by the save endpoint. The original extraction and evidence are included in downloaded JSON so reviewers can compare edits against the proposal.

## Public deployment (Render)

1. Extract the ZIP, create your own GitHub repository and push the source.
2. In Render choose a new Docker web service, select the repository and build using the supplied Dockerfile. Alternatively use the supplied `render.yaml` as a Blueprint.
3. **Keep DEMO_ONLY=true.** No API key, database, or health information is needed for the public demo. Bundled samples use the real local OCR/structured extraction path.
4. Verify `/api/health`, open the URL, and run both samples. Render's free plan and availability can change; cold starts may be slow.

Do not publish the local upload/save mode. Authentication, authorization, rate limiting, data retention controls, encryption key management, tenant isolation, and compliance controls have not been implemented.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | Configuration flags (no credentials) |
| GET | /api/samples/{id} | Bundled prescription image or lab PDF |
| POST | /api/extract/sample/{id}?use_ai=false | Extract a sample |
| POST | /api/extract | Multipart: file, synthetic_only=true, use_ai=false |
| POST | /api/reviews | Persist an explicitly verified synthetic record |

`id` is `prescription` or `lab`. Swagger documents the request/response operations, including typed review request.

Example request:
```bash
curl -X POST http://127.0.0.1:8000/api/extract/sample/prescription
```

## Verification and limitations

```bash
cd backend
python -m unittest discover -s tests -v
```

Verified locally: **15 backend tests passed** (including OpenCV preprocessing and the Pillow fallback), the React/Vite production build succeeded, and the Chromium desktop and 390px mobile end-to-end smoke tests passed. To reproduce the browser test, start the app in local mode on port 8000, install `playwright`, run `python -m playwright install chromium`, then execute `python scripts/ui_smoke_test.py` from the project root. It saves one explicitly confirmed synthetic fixture in the configured test database.

The suite exercises real Tesseract OCR on the synthetic prescription, PDF native text parsing, OCR quality flags, source grounding, rejection of unsupported values, provider mock/fallback, upload validation, API and SQLite review save. Live Gemini, PostgreSQL and cloud deployment require external configuration; they are not asserted as live-tested here.

**Important quality controls:** OCR confidence is the mean Tesseract word confidence, not a clinical accuracy estimate or calibrated probability that a field is correct. Source matching is a lexical safeguard, not proof that a value is associated with the correct entity. Schema validation cannot establish clinical correctness. The rule parser intentionally supports labeled fields and explicitly delimited rows, not arbitrary handwriting or complex clinical tables. Scanned and handwritten documents may fail or produce incomplete extraction. Human comparison with the original is always required.

## Project structure

```
backend/
  app/        API, OCR, extraction, Pydantic models, storage
  samples/    generated fictional fixtures
  tests/      automated unittest suite
frontend/
  src/        React workbench and responsive styling
  dist/       prebuilt frontend (included in release ZIP)
scripts/       synthetic fixture generator
Dockerfile
compose.yaml
render.yaml
.env.example
```

To regenerate sample documents install reportlab in your development environment and run `python scripts/generate_samples.py`. This is not needed to run the app.

## Interview talking points

- Why use native PDF text where available? It avoids unnecessary OCR and preserves exact text.
- Why schema validation plus grounding? Structured JSON alone does not prevent invented values; unsupported fields are cleared and uncertain fields reviewed.
- Why local parser plus optional LLM? A deterministic path keeps the demo usable without provider credentials; the LLM can help varied layouts but remains a fallible candidate extractor.
- Why PostgreSQL JSONB? Early flexible schema evolution; production clinical records would require schema/version governance, access controls and proper auditing.
- Next steps: independently evaluated document corpus, confidence calibration, LayoutLM/handwriting models, provenance bounding boxes, typed clinical schemas, audit/versioning, secure infrastructure and privacy review.

No medical accuracy or real-world deployment claims are made.
