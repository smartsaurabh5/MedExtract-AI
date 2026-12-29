import io
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import fitz
from PIL import Image
from app.main import app
from app.ocr import PageText, read_document
from app.extraction import extract, ground, parse_local, gemini_extract
from app.schemas import ClinicalRecord, Medication

ROOT=Path(__file__).resolve().parents[1]
class PipelineTests(unittest.TestCase):
    def test_pdf_native(self):
        pages=read_document((ROOT/"samples/lab_report.pdf").read_bytes())
        self.assertEqual(pages[0].method,"pdf_text")
        rec,evidence,warnings,method=extract(pages,False)
        self.assertEqual(rec.patient_id,"DEMO-002")
        self.assertEqual(len(rec.lab_results),2)
        self.assertEqual(rec.lab_results[0].result,"7.2")
        self.assertIn("lab_results.0.result",evidence)

    def test_tesseract_image(self):
        pages=read_document((ROOT/"samples/prescription.png").read_bytes())
        self.assertEqual(pages[0].method,"tesseract")
        rec,ev,_,_=extract(pages,False)
        self.assertEqual(rec.patient_name,"Sample Person A")
        self.assertEqual(len(rec.medications),2)
        self.assertEqual(rec.medications[1].strength,"20 mg")
        self.assertGreater(pages[0].ocr_confidence,75)

    def test_reject_hallucination_and_partial_number(self):
        page=PageText(1,"Patient Name: Example\nMed | DemoMed A | 50 mg | Demo text | 3 days","pdf_text",None)
        candidate=ClinicalRecord(patient_name="Someone else",medications=[Medication(name="DemoMed A",strength="5",duration="3 days")])
        rec,ev,w=ground(candidate,[page])
        self.assertIsNone(rec.patient_name)
        self.assertIsNone(rec.medications[0].strength)
        self.assertEqual(rec.medications[0].name,"DemoMed A")
        self.assertNotIn("medications.0.strength",ev)
        self.assertTrue(any("cleared" in s for s in w))

    def test_low_ocr_quality_flag(self):
        rec,ev,w=ground(ClinicalRecord(patient_name="Example"),[PageText(1,"Patient Name: Example","tesseract",45.0)])
        self.assertEqual(ev["patient_name"].status,"low_ocr_quality")

    def test_gemini_failure_fallback(self):
        with patch("app.extraction.gemini_extract",side_effect=RuntimeError("offline")):
            rec,ev,w,mode=extract([PageText(1,"Patient Name: Example","pdf_text",None)],True)
        self.assertEqual(mode,"local_rules")
        self.assertEqual(rec.patient_name,"Example")
        self.assertTrue(any("Gemini unavailable" in s for s in w))

    def test_gemini_mock_success(self):
        with patch("app.extraction.gemini_extract",return_value=ClinicalRecord(patient_name="Example")):
            rec,ev,w,mode=extract([PageText(1,"Patient Name: Example","pdf_text",None)],True)
        self.assertEqual(mode,"gemini")
        self.assertEqual(rec.patient_name,"Example")

    def test_gemini_rest_contract_mock(self):
        fake_response={"candidates":[{"content":{"parts":[{"text":json.dumps({"patient_name":"Example"})}]}}]}
        with patch.dict(os.environ,{"GEMINI_API_KEY":"test-key","GEMINI_MODEL":"gemini-demo"}):
            with patch("app.extraction.httpx.Client") as client:
                post=client.return_value.__enter__.return_value.post
                post.return_value.json.return_value=fake_response
                result=gemini_extract("Patient Name: Example")
                self.assertEqual(result.patient_name,"Example")
                self.assertIn("gemini-demo:generateContent",post.call_args.args[0])
                self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"],"test-key")

    def test_invalid_file_and_pdf_limits(self):
        with self.assertRaises(ValueError): read_document(b"invalid")
        d=fitz.open()
        for i in range(6):d.new_page()
        with self.assertRaisesRegex(ValueError,"1–5 pages"):read_document(d.tobytes())

class APITests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)
    def test_health(self):
        self.assertEqual(self.client.get("/api/health").status_code,200)
    def test_sample_api(self):
        res=self.client.post("/api/extract/sample/lab")
        self.assertEqual(res.status_code,200)
        self.assertEqual(res.json()["review_status"],"pending")
        self.assertEqual(res.json()["record"]["patient_name"],"Sample Person B")
    def test_unknown_sample(self):
        self.assertEqual(self.client.get("/api/samples/unknown").status_code,404)
    def test_require_consent_and_invalid_upload(self):
        with patch.dict(os.environ,{"DEMO_ONLY":"false"}):
            files={"file":("invalid.png",b"not an image","image/png")}
            self.assertEqual(self.client.post("/api/extract",files=files).status_code,400)
            self.assertEqual(self.client.post("/api/extract",files=files,data={"synthetic_only":"true"}).status_code,422)
    def test_real_upload_fixture(self):
        with patch.dict(os.environ,{"DEMO_ONLY":"false"}):
            data=(ROOT/"samples/lab_report.pdf").read_bytes()
            r=self.client.post("/api/extract",files={"file":("lab.pdf",data,"application/pdf")},data={"synthetic_only":"true"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["record"]["lab_results"][0]["test"],"Demo Analyte A")
    def test_demo_rejects_upload_save(self):
        with patch.dict(os.environ,{"DEMO_ONLY":"true"}):
            r=self.client.post("/api/extract",files={"file":("test.png",b"x","image/png")},data={"synthetic_only":"true"})
            self.assertEqual(r.status_code,403)
            body={"record":{},"confirmed":True,"source_name":"sample","synthetic_only":True}
            self.assertEqual(self.client.post("/api/reviews",json=body).status_code,403)
    def test_save_confirmed_to_sqlite(self):
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/"test.db"
            with patch.dict(os.environ,{"DEMO_ONLY":"false","DATABASE_URL":"","SQLITE_PATH":str(db)}):
                body={"record":{"patient_name":"Example"},"confirmed":False,"source_name":"sample","synthetic_only":True}
                self.assertEqual(self.client.post("/api/reviews",json=body).status_code,400)
                body["confirmed"]=True
                response=self.client.post("/api/reviews",json=body)
                self.assertEqual(response.status_code,201)
                with sqlite3.connect(db) as conn:
                    payload=conn.execute("SELECT record_json FROM reviewed_records").fetchone()[0]
                self.assertEqual(json.loads(payload)["patient_name"],"Example")

if __name__=="__main__":unittest.main()
