from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Medication(StrictModel):
    name: str | None = None
    strength: str | None = None
    directions: str | None = None
    duration: str | None = None

class LabResult(StrictModel):
    test: str | None = None
    result: str | None = None
    unit: str | None = None
    reference: str | None = None

class ClinicalRecord(StrictModel):
    document_type: Literal["prescription", "lab_report", "unknown"] = "unknown"
    patient_name: str | None = None
    patient_id: str | None = None
    clinician: str | None = None
    date: str | None = None
    medications: list[Medication] = Field(default_factory=list, max_length=100)
    lab_results: list[LabResult] = Field(default_factory=list, max_length=100)

class Evidence(StrictModel):
    source: str
    page: int
    status: Literal["source_match", "low_ocr_quality"]

class ReviewRequest(StrictModel):
    record: ClinicalRecord
    confirmed: bool
    source_name: str = Field(max_length=180)
    synthetic_only: bool
