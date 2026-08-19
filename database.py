"""
Green Apple - Database Layer & Realistic Multi-Hospital Seed Data
Includes users table with credentials (admin/admin123, patient/patient123, etc.) and registration support.
"""
import sqlite3
import json
import os
import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional, Tuple
from crypto_ledger import compute_hash, compute_record_signature, GENESIS_HASH

DB_PATH = os.path.join(os.path.dirname(__file__), "green_apple.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes schema and preloads seed data if database is fresh."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY,
        password TEXT NOT NULL,
        role TEXT NOT NULL, -- ADMIN, PATIENT, DOCTOR, EMERGENCY_DOCTOR, HOSPITAL_ADMIN
        name TEXT NOT NULL,
        associated_id TEXT, -- UPHID for patient, Doctor ID for doctor, Hospital ID for hospital, or ADMIN-SAHU
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS patients (
        uphid TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        age INTEGER NOT NULL,
        gender TEXT NOT NULL,
        blood_group TEXT NOT NULL,
        phone TEXT NOT NULL,
        email TEXT NOT NULL,
        allergies TEXT NOT NULL,
        chronic_conditions TEXT NOT NULL,
        emergency_contact_name TEXT NOT NULL,
        emergency_contact_phone TEXT NOT NULL,
        emergency_contact_relation TEXT NOT NULL,
        avatar TEXT,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS hospitals (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        code TEXT NOT NULL,
        city TEXT NOT NULL,
        tier TEXT NOT NULL,
        badge_color TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS doctors (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        hospital_id TEXT NOT NULL,
        specialization TEXT NOT NULL,
        license_no TEXT NOT NULL,
        avatar TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (hospital_id) REFERENCES hospitals (id)
    );

    CREATE TABLE IF NOT EXISTS medical_records (
        id TEXT PRIMARY KEY,
        patient_uphid TEXT NOT NULL,
        hospital_id TEXT NOT NULL,
        doctor_id TEXT NOT NULL,
        record_type TEXT NOT NULL,
        category TEXT NOT NULL,
        title TEXT NOT NULL,
        date TEXT NOT NULL,
        diagnosis TEXT NOT NULL,
        details TEXT NOT NULL,
        metrics TEXT NOT NULL,
        medications TEXT NOT NULL,
        attachments TEXT NOT NULL,
        record_hash TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (patient_uphid) REFERENCES patients (uphid),
        FOREIGN KEY (hospital_id) REFERENCES hospitals (id),
        FOREIGN KEY (doctor_id) REFERENCES doctors (id)
    );

    CREATE TABLE IF NOT EXISTS access_requests (
        id TEXT PRIMARY KEY,
        patient_uphid TEXT NOT NULL,
        doctor_id TEXT NOT NULL,
        hospital_id TEXT NOT NULL,
        purpose TEXT NOT NULL,
        duration_hours INTEGER NOT NULL,
        requested_categories TEXT NOT NULL,
        allowed_categories TEXT,
        status TEXT NOT NULL, -- PENDING, APPROVED, REJECTED, EXPIRED, REVOKED, EMERGENCY_BREAK_GLASS
        patient_note TEXT,
        is_emergency INTEGER DEFAULT 0,
        emergency_reason TEXT,
        requested_at TEXT NOT NULL,
        expires_at TEXT,
        responded_at TEXT,
        FOREIGN KEY (patient_uphid) REFERENCES patients (uphid),
        FOREIGN KEY (doctor_id) REFERENCES doctors (id),
        FOREIGN KEY (hospital_id) REFERENCES hospitals (id)
    );

    CREATE TABLE IF NOT EXISTS audit_logs (
        id TEXT PRIMARY KEY,
        timestamp TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        actor_name TEXT NOT NULL,
        actor_role TEXT NOT NULL,
        patient_uphid TEXT NOT NULL,
        action TEXT NOT NULL,
        details TEXT NOT NULL,
        ip_address TEXT NOT NULL,
        is_emergency INTEGER DEFAULT 0,
        prev_hash TEXT NOT NULL,
        hash TEXT NOT NULL
    );
    """)

    conn.commit()

    # Check if users exist, if not seed database
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        seed_database(conn)
    conn.close()

def log_audit_event(
    conn,
    actor_id: str,
    actor_name: str,
    actor_role: str,
    patient_uphid: str,
    action: str,
    details: str,
    ip_address: str = "127.0.0.1",
    is_emergency: bool = False
) -> str:
    """Appends an event to the tamper-evident cryptographic audit ledger."""
    cursor = conn.cursor()
    cursor.execute("SELECT hash FROM audit_logs ORDER BY rowid DESC LIMIT 1")
    row = cursor.fetchone()
    prev_hash = row[0] if row else GENESIS_HASH

    event_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
    timestamp = datetime.now(timezone.utc).isoformat()

    payload = {
        "timestamp": timestamp,
        "actor_id": actor_id,
        "actor_name": actor_name,
        "actor_role": actor_role,
        "patient_uphid": patient_uphid,
        "action": action,
        "details": details,
        "ip_address": ip_address,
        "is_emergency": bool(is_emergency)
    }

    current_hash = compute_hash(payload, prev_hash)

    cursor.execute("""
    INSERT INTO audit_logs (id, timestamp, actor_id, actor_name, actor_role, patient_uphid, action, details, ip_address, is_emergency, prev_hash, hash)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        event_id,
        timestamp,
        actor_id,
        actor_name,
        actor_role,
        patient_uphid,
        action,
        details,
        ip_address,
        1 if is_emergency else 0,
        prev_hash,
        current_hash
    ))
    return current_hash

def seed_database(conn):
    """Populates realistic multi-hospital data with users & credentials."""
    cursor = conn.cursor()
    now_iso = datetime.now(timezone.utc).isoformat()

    # 1. Users / Credentials
    users = [
        ("admin", "admin123", "ADMIN", "Abhishek Sahu", "ADMIN-SAHU", now_iso),
        ("patient", "patient123", "PATIENT", "Rahul Sharma", "GA-IND-2026-9042", now_iso),
        ("priya", "priya123", "PATIENT", "Priya Patel", "GA-IND-2026-8812", now_iso),
        ("doctor", "doctor123", "DOCTOR", "Dr. Ananya Roy", "DOC-101", now_iso),
        ("erdoctor", "erdoctor123", "EMERGENCY_DOCTOR", "Dr. Vikram Malhotra", "DOC-102", now_iso),
        ("hospital", "hospital123", "HOSPITAL_ADMIN", "City Care Hospital", "HOSP-A", now_iso),
    ]
    cursor.executemany("""
    INSERT INTO users (username, password, role, name, associated_id, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """, users)

    # 2. Hospitals
    hospitals = [
        ("HOSP-A", "City Care Hospital", "HOSP_A", "New Delhi", "General & Diagnostics", "bg-blue-600"),
        ("HOSP-B", "Metro Heart Institute", "HOSP_B", "Gurugram", "Heart & Emergency Care", "bg-purple-600"),
        ("HOSP-C", "Apex Super Speciality Hospital", "HOSP_C", "Noida", "Surgery & Inpatient Care", "bg-emerald-600"),
    ]
    cursor.executemany("""
    INSERT INTO hospitals (id, name, code, city, tier, badge_color, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, [(h[0], h[1], h[2], h[3], h[4], h[5], now_iso) for h in hospitals])

    # 3. Doctors
    doctors = [
        ("DOC-101", "Dr. Ananya Roy", "HOSP-C", "General & Laparoscopic Surgery", "MCI-DL-2014-8849", "/static/img/doc1.png"),
        ("DOC-102", "Dr. Vikram Malhotra", "HOSP-B", "Heart Specialist & ER Lead", "MCI-HR-2011-3921", "/static/img/doc2.png"),
        ("DOC-103", "Dr. Sunita Kulkarni", "HOSP-A", "Diabetes & General Physician", "MCI-DL-2016-5512", "/static/img/doc3.png"),
    ]
    cursor.executemany("""
    INSERT INTO doctors (id, name, hospital_id, specialization, license_no, avatar, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, [(d[0], d[1], d[2], d[3], d[4], d[5], now_iso) for d in doctors])

    # 4. Patients
    patients = [
        (
            "GA-IND-2026-9042",
            "Rahul Sharma",
            34,
            "Male",
            "O+",
            "+91 98112 34567",
            "rahul.sharma@example.com",
            json.dumps(["Penicillin (Severe Reaction)", "Sulfa Antibiotics"]),
            json.dumps(["Type 2 Diabetes", "High Blood Pressure"]),
            "Priya Sharma",
            "+91 98765 43210",
            "Spouse",
            "/static/img/patient.png",
            now_iso
        ),
        (
            "GA-IND-2026-8812",
            "Priya Patel",
            29,
            "Female",
            "B+",
            "+91 98223 45678",
            "priya.patel@example.com",
            json.dumps(["Aspirin"]),
            json.dumps(["Asthma", "Dust Allergy"]),
            "Karan Patel",
            "+91 98334 56789",
            "Brother",
            "/static/img/patient2.png",
            now_iso
        ),
        (
            "GA-IND-2026-7734",
            "Amit Verma",
            48,
            "Male",
            "A+",
            "+91 98445 67890",
            "amit.verma@example.com",
            json.dumps([]),
            json.dumps(["High Cholesterol", "Mild High Blood Pressure"]),
            "Sunita Verma",
            "+91 98556 78901",
            "Spouse",
            "/static/img/patient3.png",
            now_iso
        )
    ]
    cursor.executemany("""
    INSERT INTO patients (uphid, name, age, gender, blood_group, phone, email, allergies, chronic_conditions, emergency_contact_name, emergency_contact_phone, emergency_contact_relation, avatar, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, patients)

    # 5. Medical Records across Hospital A, B, C
    records = [
        # Hospital A - Record 1: Blood Sugar & Cholesterol Test
        {
            "id": "REC-A101",
            "patient_uphid": "GA-IND-2026-9042",
            "hospital_id": "HOSP-A",
            "doctor_id": "DOC-103",
            "record_type": "LAB_REPORT",
            "category": "Diagnostic Labs",
            "title": "Annual Blood Sugar & Cholesterol Health Checkup",
            "date": "2025-01-12",
            "diagnosis": "High Blood Sugar & Elevated Cholesterol",
            "details": "Routine health checkup showed elevated morning blood glucose and cholesterol levels.",
            "metrics": [
                {"name": "Fasting Blood Sugar", "value": 168.0, "unit": "mg/dL", "reference_range": "70 - 99", "status": "HIGH"},
                {"name": "HbA1c (3-Month Sugar Avg)", "value": 8.2, "unit": "%", "reference_range": "< 5.7", "status": "HIGH"},
                {"name": "Total Cholesterol", "value": 224.0, "unit": "mg/dL", "reference_range": "< 200", "status": "HIGH"},
                {"name": "Good Cholesterol (HDL)", "value": 42.0, "unit": "mg/dL", "reference_range": "> 40", "status": "NORMAL"},
                {"name": "Kidney Function (Creatinine)", "value": 0.9, "unit": "mg/dL", "reference_range": "0.7 - 1.3", "status": "NORMAL"}
            ],
            "medications": [],
            "attachments": [{"name": "Blood_Report_Jan2025.pdf", "type": "pdf", "size": "1.2 MB"}]
        },
        # Hospital A - Record 2: Diabetes Prescription
        {
            "id": "REC-A102",
            "patient_uphid": "GA-IND-2026-9042",
            "hospital_id": "HOSP-A",
            "doctor_id": "DOC-103",
            "record_type": "PRESCRIPTION",
            "category": "Endocrinology",
            "title": "Diabetes Care & Medication Plan",
            "date": "2025-01-15",
            "diagnosis": "Type 2 Diabetes (Under Active Management)",
            "details": "Started daily diabetes tablets with morning walk and low-sugar diet advice.",
            "metrics": [
                {"name": "Body Mass Index (BMI)", "value": 26.8, "unit": "kg/m²", "reference_range": "18.5 - 24.9", "status": "HIGH"},
                {"name": "After-Meal Blood Sugar", "value": 210.0, "unit": "mg/dL", "reference_range": "< 140", "status": "HIGH"}
            ],
            "medications": [
                {"name": "Metformin", "dosage": "500 mg", "frequency": "Twice daily (After meals)", "duration": "90 Days"},
                {"name": "Glimepiride", "dosage": "1 mg", "frequency": "Once daily (Morning)", "duration": "90 Days"}
            ],
            "attachments": []
        },
        # Hospital B - Record 3: Heart ECG & Blood Pressure Check
        {
            "id": "REC-B201",
            "patient_uphid": "GA-IND-2026-9042",
            "hospital_id": "HOSP-B",
            "doctor_id": "DOC-102",
            "record_type": "DIAGNOSIS",
            "category": "Cardiology",
            "title": "Heart Checkup (12-Lead ECG & Echo)",
            "date": "2025-08-24",
            "diagnosis": "Normal Heart Rhythm with Mild High Blood Pressure",
            "details": "Patient visited for routine heart checkup. Heart pumping capacity is normal (58%). Mild high blood pressure noted.",
            "metrics": [
                {"name": "Blood Pressure (Top / Systolic)", "value": 146.0, "unit": "mmHg", "reference_range": "< 120", "status": "HIGH"},
                {"name": "Blood Pressure (Bottom / Diastolic)", "value": 92.0, "unit": "mmHg", "reference_range": "< 80", "status": "HIGH"},
                {"name": "Pulse / Heart Rate", "value": 78.0, "unit": "bpm", "reference_range": "60 - 100", "status": "NORMAL"},
                {"name": "Heart Pumping Efficiency", "value": 58.0, "unit": "%", "reference_range": "55 - 70", "status": "NORMAL"}
            ],
            "medications": [],
            "attachments": [
                {"name": "Heart_ECG_Report.pdf", "type": "pdf", "size": "850 KB"}
            ]
        },
        # Hospital B - Record 4: Blood Pressure Medicine
        {
            "id": "REC-B202",
            "patient_uphid": "GA-IND-2026-9042",
            "hospital_id": "HOSP-B",
            "doctor_id": "DOC-102",
            "record_type": "PRESCRIPTION",
            "category": "Cardiology",
            "title": "Blood Pressure Control Prescription",
            "date": "2025-08-25",
            "diagnosis": "Stage 1 High Blood Pressure",
            "details": "Prescribed once-daily tablet to maintain blood pressure within normal targets.",
            "metrics": [],
            "medications": [
                {"name": "Telmisartan (BP Tablet)", "dosage": "40 mg", "frequency": "Once daily (Morning)", "duration": "180 Days"},
                {"name": "Atorvastatin (Cholesterol Tablet)", "dosage": "10 mg", "frequency": "Once daily (Bedtime)", "duration": "180 Days"}
            ],
            "attachments": []
        },
        # Hospital C - Record 5: Appendix Surgery Note
        {
            "id": "REC-C301",
            "patient_uphid": "GA-IND-2026-9042",
            "hospital_id": "HOSP-C",
            "doctor_id": "DOC-101",
            "record_type": "SURGERY",
            "category": "Surgery",
            "title": "Appendix Removal (Keyhole Laparoscopic Surgery)",
            "date": "2025-11-05",
            "diagnosis": "Appendix Inflammation (Successfully Removed)",
            "details": "Safe and quick 30-minute keyhole surgery. Patient recovered smoothly and discharged on Day 2 in healthy condition.",
            "metrics": [
                {"name": "Surgical Recovery Score", "value": 10.0, "unit": "out of 10", "reference_range": "9 - 10", "status": "NORMAL"}
            ],
            "medications": [
                {"name": "Paracetamol (Pain Relief)", "dosage": "650 mg", "frequency": "Only if pain occurs", "duration": "5 Days"},
                {"name": "Cefuroxime (Antibiotic)", "dosage": "500 mg", "frequency": "Twice daily", "duration": "5 Days"}
            ],
            "attachments": [{"name": "Surgery_Discharge_Summary.pdf", "type": "pdf", "size": "1.8 MB"}]
        },
        # Record for Priya Patel
        {
            "id": "REC-A201",
            "patient_uphid": "GA-IND-2026-8812",
            "hospital_id": "HOSP-A",
            "doctor_id": "DOC-103",
            "record_type": "DIAGNOSIS",
            "category": "General",
            "title": "Asthma & Seasonal Allergy Consultation",
            "date": "2025-06-18",
            "diagnosis": "Mild Allergic Asthma (Dust Trigger)",
            "details": "Patient reported seasonal cough and breathing difficulty during dusty weather. Inhaler advised for SOS use.",
            "metrics": [
                {"name": "Oxygen Saturation (SpO2)", "value": 98.0, "unit": "%", "reference_range": "95 - 100", "status": "NORMAL"}
            ],
            "medications": [
                {"name": "Salbutamol Inhaler", "dosage": "100 mcg", "frequency": "1-2 Puffs when needed", "duration": "As required"}
            ],
            "attachments": []
        }
    ]

    for rec in records:
        rec_hash = compute_record_signature(rec)
        cursor.execute("""
        INSERT INTO medical_records (id, patient_uphid, hospital_id, doctor_id, record_type, category, title, date, diagnosis, details, metrics, medications, attachments, record_hash, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            rec["id"],
            rec["patient_uphid"],
            rec["hospital_id"],
            rec["doctor_id"],
            rec["record_type"],
            rec["category"],
            rec["title"],
            rec["date"],
            rec["diagnosis"],
            rec["details"],
            json.dumps(rec["metrics"]),
            json.dumps(rec["medications"]),
            json.dumps(rec["attachments"]),
            rec_hash,
            now_iso
        ))

    # 6. Initial Audit Ledger
    log_audit_event(conn, "ADMIN-SAHU", "Abhishek Sahu (Super Admin)", "NETWORK_DIRECTOR", "GA-IND-2026-9042", "GENESIS_INITIALIZATION", "Universal Health Network initialized by Chief Administrator Abhishek Sahu.")
    log_audit_event(conn, "HOSP-A", "City Care Hospital", "HOSPITAL_NODE", "GA-IND-2026-9042", "RECORD_INGESTION", "Hospital A uploaded Blood Sugar & Cholesterol Panel - Verified by Dr. Sunita Kulkarni.")
    log_audit_event(conn, "HOSP-B", "Metro Heart Institute", "HOSPITAL_NODE", "GA-IND-2026-9042", "RECORD_INGESTION", "Hospital B uploaded Heart ECG & Blood Pressure Record - Verified by Dr. Vikram Malhotra.")
    log_audit_event(conn, "HOSP-C", "Apex Super Speciality Hospital", "HOSPITAL_NODE", "GA-IND-2026-9042", "RECORD_INGESTION", "Hospital C uploaded Appendix Surgery Discharge Summary - Verified by Dr. Ananya Roy.")

    conn.commit()
