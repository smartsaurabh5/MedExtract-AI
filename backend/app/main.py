import os
import shutil
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles

from .ocr import read_document, MAX_BYTES
from .extraction import extract
from .schemas import ReviewRequest
from .storage import persist

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
SAMPLES = ROOT / "backend" / "samples"
DIST = ROOT / "frontend" / "dist"
app = FastAPI(title="MedExtract AI", version="1.0.0",
              description="Synthetic document workbench. Not a diagnostic or clinical system.")

def demo_only():
    return os.getenv("DEMO_ONLY","false").lower() in {"1","true","yes"}

@app.get("/api/health")
def health():
    return {"status":"ok","gemini_configured":bool(os.getenv("GEMINI_API_KEY")) and not demo_only(),
            "ocr_available":bool(os.getenv("TESSERACT_CMD") or shutil.which("tesseract")),
            "demo_only":demo_only(),"storage":"disabled" if demo_only() else ("postgresql" if os.getenv("DATABASE_URL") else "sqlite")}

SAMPLE_MAP = {"prescription":("prescription.png","Sample prescription"),"lab":("lab_report.pdf","Sample lab report")}
def sample_path(sample_id):
    if sample_id not in SAMPLE_MAP: raise HTTPException(404,"Sample not found.")
    return SAMPLES / SAMPLE_MAP[sample_id][0]

@app.get("/api/samples/{sample_id}")
def get_sample(sample_id: str):
    return FileResponse(sample_path(sample_id))

def process(data: bytes, filename: str, use_ai: bool):
    try:
        pages = read_document(data)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(422,str(exc)) from exc
    except Exception as exc:
        raise HTTPException(422,"Document could not be decoded. Check the supported format and limits.") from exc
    if not any(p.text.strip() for p in pages):
        raise HTTPException(422,"No readable text detected. Try a clearer synthetic document.")
    record,evidence,warnings,method=extract(pages,use_ai)
    return {"id":str(uuid4()),"source_name":filename[:180],"record":record,"evidence":evidence,
            "warnings":warnings,"extraction_method":method,
            "pages":[{"page":p.page,"text":p.text,"method":p.method,"ocr_confidence":p.ocr_confidence} for p in pages],
            "review_status":"pending"}

@app.post("/api/extract/sample/{sample_id}")
def extract_sample(sample_id: str, use_ai: bool = False):
    path=sample_path(sample_id)
    return process(path.read_bytes(),path.name,use_ai and not demo_only())

@app.post("/api/extract")
async def extract_upload(file: UploadFile = File(...), synthetic_only: bool = Form(False), use_ai: bool = Form(False)):
    if demo_only(): raise HTTPException(403,"Public demo uses bundled synthetic samples only.")
    if not synthetic_only: raise HTTPException(400,"Confirm that your document contains synthetic data only.")
    data=await file.read(MAX_BYTES+1)
    await file.close()
    if len(data)>MAX_BYTES: raise HTTPException(413,"File exceeds 8 MB.")
    return await run_in_threadpool(process,data,Path(file.filename or "document").name,use_ai)

@app.post("/api/reviews",status_code=201)
def save_review(body: ReviewRequest):
    if demo_only(): raise HTTPException(403,"Saving is disabled in public demo mode.")
    if not body.confirmed or not body.synthetic_only:
        raise HTTPException(400,"Only confirmed synthetic records may be saved.")
    encoded=body.record.model_dump()
    if len(body.record.model_dump_json())>50000:
        raise HTTPException(413,"Reviewed record exceeds size limit.")
    rid=str(uuid4()); timestamp=datetime.now(timezone.utc).isoformat()
    try:
        storage=persist(rid,body.source_name,encoded,timestamp)
    except Exception as exc:
        raise HTTPException(503,"Could not save the reviewed record. Check local database configuration.") from exc
    return {"id":rid,"reviewed_at":timestamp,"storage":storage}

if DIST.exists():
    app.mount("/assets",StaticFiles(directory=DIST / "assets"),name="assets")
    @app.get("/",include_in_schema=False)
    def frontend():
        return FileResponse(DIST/"index.html")
else:
    @app.get("/",include_in_schema=False)
    def root():
        return JSONResponse({"message":"API ready. Build frontend or run Vite dev server.","docs":"/docs"})
