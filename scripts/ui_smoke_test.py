from playwright.sync_api import sync_playwright
import json
import os
from pathlib import Path
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"),headless=True,args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
    errors=[];page.on("pageerror",lambda error:errors.append(str(error)))
    page.set_default_timeout(8000)
    page.goto("http://127.0.0.1:8000",wait_until="networkidle")
    page.get_by_text("API connected").wait_for()
    page.screenshot(path="docs/workbench.png",full_page=False)
    page.get_by_role("button",name="Prescription Scanned image").click()
    page.get_by_role("button",name="Extract document").click()
    page.get_by_text("Pending review",exact=True).wait_for(timeout=20000)
    page.evaluate("window.scrollTo(0,0)")
    page.screenshot(path="docs/extraction.png",full_page=False)
    assert page.get_by_label("Patient name").input_value()=="Sample Person A"
    assert page.get_by_label("Medication",exact=True).first.input_value()=="DemoMed A"
    page.evaluate("window.scrollTo(0,0)")
    page.screenshot(path="docs/extraction.png",full_page=False)
    page.get_by_role("tab",name="Source text").click()
    assert page.get_by_text("Page 1 · Tesseract OCR").is_visible()
    page.get_by_role("tab",name="JSON",exact=True).click()
    assert "DEMO-001" in page.locator("pre").inner_text()
    page.get_by_role("tab",name="Review fields").click()
    page.get_by_label("Patient name").fill("Sample Person Corrected")
    assert page.get_by_text("Edited — verify manually").is_visible()
    page.get_by_label("I have checked the extracted values").check()
    with page.expect_download() as download:
        page.get_by_role("button",name="Export reviewed JSON").click()
    data=json.load(open(download.value.path()))
    assert data["record"]["patient_name"]=="Sample Person Corrected" and data["review_status"]=="human_confirmed"
    page.get_by_role("button",name="Save reviewed record").click()
    page.get_by_text("Reviewed record saved to sqlite.").wait_for()
    page.get_by_role("button",name="Reviewed records").click()
    assert page.get_by_text("Sample Person Corrected",exact=False).is_visible()
    page.get_by_role("button",name="New extraction").click()
    page.get_by_role("button",name="New document").click()
    page.get_by_role("button",name="Lab report Digital PDF").click()
    page.get_by_role("button",name="Extract document").click()
    page.get_by_text("Pending review",exact=True).wait_for()
    assert page.get_by_label("Test name").first.input_value()=="Demo Analyte A"
    page.get_by_role("button",name="New document").click()
    page.locator('input[type=file]').set_input_files("backend/samples/lab_report.pdf")
    page.get_by_label("I confirm this document contains fictional data only").check()
    page.get_by_role("button",name="Extract document").click()
    page.get_by_text("Pending review",exact=True).wait_for()
    assert page.get_by_label("Patient ID").input_value()=="DEMO-002"
    assert not errors,errors
    print("Desktop flow: samples, actual upload, extraction, source text, JSON, editing, review, download, save and session history passed.")
    mobile=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1,is_mobile=True,has_touch=True)
    mobile.goto("http://127.0.0.1:8000",wait_until="networkidle")
    mobile.screenshot(path="docs/mobile.png",full_page=True)
    assert mobile.evaluate("document.documentElement.scrollWidth === window.innerWidth"),"Mobile page overflows"
    mobile.get_by_role("button",name="Lab report Digital PDF").click()
    mobile.get_by_role("button",name="Extract document").click()
    mobile.get_by_text("Pending review",exact=True).wait_for()
    assert mobile.get_by_label("Patient ID").input_value()=="DEMO-002"
    assert mobile.evaluate("document.documentElement.scrollWidth === window.innerWidth"),"Mobile result overflows"
    print("390px mobile layout and lab extraction passed.")
    browser.close()
