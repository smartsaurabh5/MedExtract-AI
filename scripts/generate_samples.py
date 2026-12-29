"""Fictional, non-clinical test fixtures. No real identities or medication instructions."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
ROOT=Path(__file__).resolve().parents[1]/"backend"/"samples"
ROOT.mkdir(parents=True,exist_ok=True)
lines=[
"SYNTHETIC PRESCRIPTION",
"Patient Name: Sample Person A",
"Patient ID: DEMO-001",
"Doctor: Demo Clinician",
"Date: 2026-12-01",
"",
"Med | DemoMed A | 10 mg | Sample text | 3 days",
"Med | DemoMed B | 20 mg | Sample text | 5 days",
"",
"FICTIONAL TEST DATA - NOT FOR CLINICAL USE"
]
im=Image.new("RGB",(1400,1050),"white")
d=ImageDraw.Draw(im);font="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
try:
    normal=ImageFont.truetype(font,32); bold=ImageFont.truetype(font,40)
except OSError:
    normal=ImageFont.load_default(size=32);bold=ImageFont.load_default(size=40)
for i,line in enumerate(lines):
    d.text((76,70+i*83),line,font=bold if i==0 else normal,fill="#142839" if i==0 else "#131c21")
im.save(ROOT/"prescription.png")
pdf=canvas.Canvas(str(ROOT/"lab_report.pdf"),pagesize=A4)
pdf.setFillColor(HexColor("#14394c"));pdf.setFont("Helvetica-Bold",22);pdf.drawString(50,780,"SYNTHETIC LAB REPORT")
pdf.setFillColor(HexColor("#202e3c"));pdf.setFont("Helvetica",12)
for i,line in enumerate(["Patient Name: Sample Person B","Patient ID: DEMO-002","Reporting Clinician: Demo Clinician","Report Date: 2026-12-02","","Test | Demo Analyte A | 7.2 | units | 1-10","Test | Demo Analyte B | 3.4 | units | 2-8","","FICTIONAL TEST DATA - NOT FOR CLINICAL USE"]):
    pdf.drawString(50,735-i*32,line)
pdf.save()
