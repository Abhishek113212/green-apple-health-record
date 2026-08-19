"""
Green Apple - Pydantic Data Models & Schemas
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

class LoginRequest(BaseModel):
    username: str
    password: str

class RegisterRequest(BaseModel):
    role: str  # PATIENT, DOCTOR, HOSPITAL_ADMIN
    name: str
    username: str
    password: str
    phone: Optional[str] = "+91 98000 00000"
    email: Optional[str] = ""
    age: Optional[int] = 30
    gender: Optional[str] = "Male"
    blood_group: Optional[str] = "O+"
    allergies: Optional[List[str]] = []
    chronic_conditions: Optional[List[str]] = []
    emergency_contact_name: Optional[str] = "Emergency Contact"
    emergency_contact_phone: Optional[str] = "+91 98999 99999"
    emergency_contact_relation: Optional[str] = "Family"
    specialization: Optional[str] = "General Medicine"
    hospital_id: Optional[str] = "HOSP-A"
    city: Optional[str] = "New Delhi"

class PatientBase(BaseModel):
    uphid: str
    name: str
    age: int
    gender: str
    blood_group: str
    phone: str
    email: str
    allergies: List[str] = []
    chronic_conditions: List[str] = []
    emergency_contact_name: str
    emergency_contact_phone: str
    emergency_contact_relation: str

class HospitalBase(BaseModel):
    id: str
    name: str
    code: str
    city: str
    tier: str
    badge_color: str

class DoctorBase(BaseModel):
    id: str
    name: str
    hospital_id: str
    specialization: str
    license_no: str
    avatar: Optional[str] = None

class MedicalRecordCreate(BaseModel):
    patient_uphid: str
    hospital_id: str
    doctor_id: str
    record_type: str
    category: str
    title: str
    date: str
    diagnosis: str
    details: str
    metrics: Optional[List[Dict[str, Any]]] = []
    medications: Optional[List[Dict[str, Any]]] = []
    attachments: Optional[List[Dict[str, str]]] = []

class MedicalRecordResponse(MedicalRecordCreate):
    id: str
    created_at: str
    hospital_name: Optional[str] = None
    doctor_name: Optional[str] = None
    record_hash: str

class AccessRequestCreate(BaseModel):
    patient_uphid: str
    doctor_id: str
    hospital_id: str
    purpose: str
    duration_hours: int = 24
    requested_categories: List[str] = ["Cardiology", "Endocrinology", "Surgery", "Diagnostic Labs", "Prescriptions", "General"]

class ConsentDecision(BaseModel):
    request_id: str
    decision: str
    allowed_categories: Optional[List[str]] = None
    duration_hours: Optional[int] = None
    patient_note: Optional[str] = None

class BreakGlassRequest(BaseModel):
    patient_uphid: str
    doctor_id: str
    hospital_id: str
    emergency_reason: str
    trauma_category: str
