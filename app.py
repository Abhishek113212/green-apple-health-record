"""
Green Apple - Core FastAPI Application & Interoperability Hub
Includes Username/Password Auth (admin/admin123, patient/patient123, etc.) and New User Registration.
"""
import os
import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends, Request, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse

from database import get_db, init_db, log_audit_event, seed_database
from models import (
    LoginRequest, RegisterRequest,
    PatientBase, MedicalRecordCreate, MedicalRecordResponse,
    AccessRequestCreate, ConsentDecision, BreakGlassRequest
)
from crypto_ledger import verify_audit_chain, compute_record_signature
from websocket_manager import ws_manager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = FastAPI(
    title="Green Apple - Enterprise Health Mesh",
    description="Consent-driven, secure, multi-hospital digital health records platform",
    version="2.2.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static setup
os.makedirs(os.path.join(BASE_DIR, "static", "css"), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "static", "js"), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "static", "img"), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "templates"), exist_ok=True)

app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

@app.on_event("startup")
def on_startup():
    init_db()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)

@app.get("/", response_class=FileResponse)
async def index_view():
    return FileResponse(os.path.join(BASE_DIR, "templates", "index.html"))

# ----------------- AUTHENTICATION & REGISTRATION APIs -----------------

@app.post("/api/auth/login")
def login_user(req: LoginRequest):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ? AND password = ?", (req.username.strip(), req.password.strip()))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    user_dict = dict(user)
    
    # Determine default destination tab and metadata
    default_tab = "admin"
    if user_dict["role"] == "PATIENT":
        default_tab = "patient"
    elif user_dict["role"] == "DOCTOR":
        default_tab = "doctor"
    elif user_dict["role"] == "EMERGENCY_DOCTOR":
        default_tab = "emergency"
    elif user_dict["role"] == "HOSPITAL_ADMIN":
        default_tab = "hospital"
    elif user_dict["role"] == "ADMIN":
        default_tab = "admin"

    log_audit_event(
        conn,
        actor_id=user_dict["associated_id"] or user_dict["username"],
        actor_name=user_dict["name"],
        actor_role=user_dict["role"],
        patient_uphid=user_dict["associated_id"] if user_dict["role"] == "PATIENT" else "NETWORK",
        action="USER_LOGIN",
        details=f"User '{user_dict['username']}' authenticated successfully ({user_dict['role']})."
    )
    conn.commit()
    conn.close()

    return {
        "status": "SUCCESS",
        "user": {
            "username": user_dict["username"],
            "name": user_dict["name"],
            "role": user_dict["role"],
            "associated_id": user_dict["associated_id"],
            "default_tab": default_tab
        }
    }

@app.post("/api/auth/register")
async def register_user(req: RegisterRequest):
    conn = get_db()
    cursor = conn.cursor()

    # Check if username exists
    cursor.execute("SELECT username FROM users WHERE username = ?", (req.username.strip(),))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Username is already taken. Please choose another.")

    now_iso = datetime.now(timezone.utc).isoformat()
    role = req.role.upper()

    if role == "PATIENT":
        # Generate random unique UPHID
        uphid = f"GA-IND-2026-{uuid.uuid4().hex[:4].upper()}"
        cursor.execute("""
        INSERT INTO patients (uphid, name, age, gender, blood_group, phone, email, allergies, chronic_conditions, emergency_contact_name, emergency_contact_phone, emergency_contact_relation, avatar, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            uphid,
            req.name,
            req.age or 30,
            req.gender or "Male",
            req.blood_group or "O+",
            req.phone or "+91 98000 00000",
            req.email or f"{req.username}@example.com",
            json.dumps(req.allergies or []),
            json.dumps(req.chronic_conditions or []),
            req.emergency_contact_name or "Family Contact",
            req.emergency_contact_phone or "+91 98765 00000",
            req.emergency_contact_relation or "Spouse",
            "/static/img/patient.png",
            now_iso
        ))
        associated_id = uphid
        default_tab = "patient"

    elif role == "DOCTOR":
        doc_id = f"DOC-{uuid.uuid4().hex[:3].upper()}"
        cursor.execute("""
        INSERT INTO doctors (id, name, hospital_id, specialization, license_no, avatar, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            doc_id,
            req.name if req.name.startswith("Dr.") else f"Dr. {req.name}",
            req.hospital_id or "HOSP-C",
            req.specialization or "General Medicine",
            f"MCI-REG-{uuid.uuid4().hex[:4].upper()}",
            "/static/img/doc1.png",
            now_iso
        ))
        associated_id = doc_id
        default_tab = "doctor"

    elif role == "HOSPITAL_ADMIN":
        hosp_id = f"HOSP-{uuid.uuid4().hex[:3].upper()}"
        cursor.execute("""
        INSERT INTO hospitals (id, name, code, city, tier, badge_color, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            hosp_id,
            req.name,
            req.username.upper()[:6],
            req.city or "New Delhi",
            "Multi-Speciality",
            "bg-blue-600",
            now_iso
        ))
        associated_id = hosp_id
        default_tab = "hospital"
    else:
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid role specified.")

    # Insert into users table
    cursor.execute("""
    INSERT INTO users (username, password, role, name, associated_id, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (
        req.username.strip(),
        req.password.strip(),
        role,
        req.name,
        associated_id,
        now_iso
    ))

    log_audit_event(
        conn,
        actor_id=associated_id,
        actor_name=req.name,
        actor_role=role,
        patient_uphid=associated_id if role == "PATIENT" else "NETWORK",
        action="USER_REGISTRATION",
        details=f"New {role} user registered: '{req.name}' (Username: {req.username}, ID: {associated_id})."
    )

    conn.commit()
    conn.close()

    await ws_manager.broadcast("NEW_USER_REGISTERED", {
        "name": req.name,
        "role": role,
        "associated_id": associated_id
    })

    return {
        "status": "SUCCESS",
        "message": "User registered successfully!",
        "user": {
            "username": req.username,
            "name": req.name,
            "role": role,
            "associated_id": associated_id,
            "default_tab": default_tab
        }
    }

# ----------------- ADMIN GOVERNANCE APIs (Abhishek Sahu) -----------------

@app.get("/api/admin/overview")
def get_admin_overview():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM patients")
    total_patients = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM doctors")
    total_doctors = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM hospitals")
    total_hospitals = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM medical_records")
    total_records = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM access_requests WHERE status = 'APPROVED' AND datetime(expires_at) > datetime('now')")
    active_consents = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM access_requests WHERE status = 'EMERGENCY_BREAK_GLASS' AND datetime(expires_at) > datetime('now')")
    emergency_sessions = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM audit_logs")
    total_audits = cursor.fetchone()[0]

    cursor.execute("SELECT * FROM audit_logs ORDER BY rowid ASC")
    all_logs = [dict(r) for r in cursor.fetchall()]
    is_chain_valid, chain_msg, verified_count = verify_audit_chain(all_logs)

    conn.close()

    return {
        "admin_name": "Abhishek Sahu",
        "admin_role": "Chief Network Administrator & Security Officer",
        "admin_organization": "Green Apple Health Mesh Governance",
        "metrics": {
            "total_patients": total_patients,
            "total_doctors": total_doctors,
            "total_hospitals": total_hospitals,
            "total_records": total_records,
            "active_consents": active_consents,
            "emergency_sessions": emergency_sessions,
            "total_audits": total_audits,
            "is_chain_valid": is_chain_valid,
            "chain_message": chain_msg,
            "verified_entries_count": verified_count
        }
    }

@app.get("/api/admin/patients")
def get_all_patients():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT p.*, COUNT(r.id) as total_records
    FROM patients p
    LEFT JOIN medical_records r ON p.uphid = r.patient_uphid
    GROUP BY p.uphid
    ORDER BY p.created_at DESC
    """)
    patients = []
    for row in cursor.fetchall():
        p = dict(row)
        p["allergies"] = json.loads(p["allergies"])
        p["chronic_conditions"] = json.loads(p["chronic_conditions"])
        patients.append(p)
    conn.close()
    return patients

@app.get("/api/admin/doctors")
def get_all_doctors():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT d.*, h.name as hospital_name, h.badge_color, h.city as hospital_city,
           (SELECT COUNT(*) FROM access_requests ar WHERE ar.doctor_id = d.id AND ar.status = 'APPROVED') as active_grants
    FROM doctors d
    JOIN hospitals h ON d.hospital_id = h.id
    ORDER BY d.name ASC
    """)
    doctors = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return doctors

@app.get("/api/admin/hospitals")
def get_all_hospitals():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT h.*, 
           COUNT(DISTINCT d.id) as doctor_count,
           COUNT(DISTINCT r.id) as record_count
    FROM hospitals h
    LEFT JOIN doctors d ON h.id = d.hospital_id
    LEFT JOIN medical_records r ON h.id = r.hospital_id
    GROUP BY h.id
    ORDER BY h.id ASC
    """)
    hospitals = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return hospitals

@app.get("/api/admin/records")
def get_all_records():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT r.*, p.name as patient_name, h.name as hospital_name, h.badge_color, d.name as doctor_name
    FROM medical_records r
    JOIN patients p ON r.patient_uphid = p.uphid
    JOIN hospitals h ON r.hospital_id = h.id
    JOIN doctors d ON r.doctor_id = d.id
    ORDER BY r.date DESC, r.created_at DESC
    """)
    records = []
    for row in cursor.fetchall():
        rec = dict(row)
        rec["metrics"] = json.loads(rec["metrics"])
        rec["medications"] = json.loads(rec["medications"])
        rec["attachments"] = json.loads(rec["attachments"])
        records.append(rec)
    conn.close()
    return records

@app.get("/api/admin/audit")
def get_all_audit_logs():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_logs ORDER BY rowid DESC")
    logs = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return logs

# ----------------- PATIENT APIs -----------------

@app.get("/api/patient/{uphid}")
def get_patient_profile(uphid: str):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients WHERE uphid = ?", (uphid,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Patient not found")
    
    patient = dict(row)
    patient["allergies"] = json.loads(patient["allergies"])
    patient["chronic_conditions"] = json.loads(patient["chronic_conditions"])
    conn.close()
    return patient

# ----------------- HOSPITALS & DOCTORS APIs -----------------

@app.get("/api/hospitals")
def get_hospitals():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM hospitals")
    hospitals = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return hospitals

@app.get("/api/doctors")
def get_doctors():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT d.*, h.name as hospital_name, h.badge_color 
    FROM doctors d 
    JOIN hospitals h ON d.hospital_id = h.id
    """)
    doctors = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return doctors

# ----------------- RECORDS & TIMELINE APIs -----------------

@app.get("/api/records/{uphid}")
def get_medical_records(
    uphid: str,
    doctor_id: Optional[str] = None,
    caller_role: Optional[str] = "PATIENT"
):
    conn = get_db()
    cursor = conn.cursor()

    allowed_categories = None
    access_type = "DIRECT_PATIENT_OWNER"
    is_emergency_active = False

    if caller_role in ["DOCTOR", "EMERGENCY_DOCTOR"] and doctor_id:
        cursor.execute("""
        SELECT * FROM access_requests 
        WHERE patient_uphid = ? AND doctor_id = ? AND status = 'APPROVED'
        AND datetime(expires_at) > datetime('now')
        ORDER BY requested_at DESC LIMIT 1
        """, (uphid, doctor_id))
        active_consent = cursor.fetchone()

        cursor.execute("""
        SELECT * FROM access_requests 
        WHERE patient_uphid = ? AND doctor_id = ? AND status = 'EMERGENCY_BREAK_GLASS'
        AND datetime(expires_at) > datetime('now')
        ORDER BY requested_at DESC LIMIT 1
        """, (uphid, doctor_id))
        emergency_consent = cursor.fetchone()

        if emergency_consent:
            access_type = "EMERGENCY_BREAK_GLASS"
            is_emergency_active = True
        elif active_consent:
            access_type = "PATIENT_CONSENT_AUTHORIZED"
            allowed_cats_raw = active_consent["allowed_categories"]
            allowed_categories = json.loads(allowed_cats_raw) if allowed_cats_raw else None
        else:
            conn.close()
            return {
                "authorized": False,
                "reason": "NO_ACTIVE_CONSENT",
                "message": "Access restricted. You must submit a consent request to the patient or trigger authorized Emergency Break-Glass.",
                "records": []
            }

        doc_cursor = conn.cursor()
        doc_cursor.execute("SELECT name, hospital_id FROM doctors WHERE id = ?", (doctor_id,))
        doc_info = doc_cursor.fetchone()
        doc_name = doc_info["name"] if doc_info else "Doctor"
        
        log_audit_event(
            conn,
            actor_id=doctor_id,
            actor_name=doc_name,
            actor_role="DOCTOR",
            patient_uphid=uphid,
            action="VIEW_TIMELINE",
            details=f"Doctor accessed consolidated health timeline (Mode: {access_type}).",
            is_emergency=is_emergency_active
        )
        conn.commit()

    cursor.execute("""
    SELECT r.*, h.name as hospital_name, h.badge_color, d.name as doctor_name, d.specialization as doctor_specialization
    FROM medical_records r
    JOIN hospitals h ON r.hospital_id = h.id
    JOIN doctors d ON r.doctor_id = d.id
    WHERE r.patient_uphid = ?
    ORDER BY r.date DESC, r.created_at DESC
    """, (uphid,))
    
    raw_records = cursor.fetchall()
    records = []
    for r in raw_records:
        rec = dict(r)
        rec["metrics"] = json.loads(rec["metrics"])
        rec["medications"] = json.loads(rec["medications"])
        rec["attachments"] = json.loads(rec["attachments"])
        
        if allowed_categories is not None:
            if rec["category"] not in allowed_categories and rec["record_type"] not in allowed_categories:
                continue
                
        records.append(rec)

    conn.close()
    return {
        "authorized": True,
        "access_type": access_type,
        "is_emergency": is_emergency_active,
        "total_records": len(records),
        "records": records
    }

@app.post("/api/records")
async def create_medical_record(record: MedicalRecordCreate):
    conn = get_db()
    cursor = conn.cursor()

    rec_id = f"REC-{uuid.uuid4().hex[:6].upper()}"
    rec_hash = compute_record_signature(record.dict())
    now_iso = datetime.now(timezone.utc).isoformat()

    cursor.execute("""
    INSERT INTO medical_records (id, patient_uphid, hospital_id, doctor_id, record_type, category, title, date, diagnosis, details, metrics, medications, attachments, record_hash, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        rec_id,
        record.patient_uphid,
        record.hospital_id,
        record.doctor_id,
        record.record_type,
        record.category,
        record.title,
        record.date,
        record.diagnosis,
        record.details,
        json.dumps([m for m in record.metrics]),
        json.dumps([m for m in record.medications]),
        json.dumps([a for a in record.attachments]),
        rec_hash,
        now_iso
    ))

    cursor.execute("SELECT name FROM doctors WHERE id = ?", (record.doctor_id,))
    doc_row = cursor.fetchone()
    doc_name = doc_row[0] if doc_row else "Doctor"

    cursor.execute("SELECT name FROM hospitals WHERE id = ?", (record.hospital_id,))
    hosp_row = cursor.fetchone()
    hosp_name = hosp_row[0] if hosp_row else "Hospital"

    log_audit_event(
        conn,
        actor_id=record.doctor_id,
        actor_name=f"{doc_name} ({hosp_name})",
        actor_role="DOCTOR",
        patient_uphid=record.patient_uphid,
        action="ADD_RECORD",
        details=f"New clinical record added: '{record.title}' ({record.category}). Hash: {rec_hash[:12]}..."
    )

    conn.commit()
    conn.close()

    await ws_manager.broadcast("NEW_RECORD_PUBLISHED", {
        "record_id": rec_id,
        "patient_uphid": record.patient_uphid,
        "title": record.title,
        "hospital_name": hosp_name,
        "doctor_name": doc_name
    })

    return {"status": "SUCCESS", "record_id": rec_id, "record_hash": rec_hash}

# ----------------- CONSENT & ACCESS REQUEST APIs -----------------

@app.post("/api/consent/request")
async def create_access_request(req: AccessRequestCreate):
    conn = get_db()
    cursor = conn.cursor()

    req_id = f"REQ-{uuid.uuid4().hex[:6].upper()}"
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    cursor.execute("""
    INSERT INTO access_requests (id, patient_uphid, doctor_id, hospital_id, purpose, duration_hours, requested_categories, status, requested_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
    """, (
        req_id,
        req.patient_uphid,
        req.doctor_id,
        req.hospital_id,
        req.purpose,
        req.duration_hours,
        json.dumps(req.requested_categories),
        now_iso
    ))

    cursor.execute("SELECT name, specialization FROM doctors WHERE id = ?", (req.doctor_id,))
    doc_row = cursor.fetchone()
    doc_name = doc_row["name"] if doc_row else "Doctor"
    doc_spec = doc_row["specialization"] if doc_row else "Physician"

    cursor.execute("SELECT name FROM hospitals WHERE id = ?", (req.hospital_id,))
    hosp_row = cursor.fetchone()
    hosp_name = hosp_row["name"] if hosp_row else "Hospital"

    log_audit_event(
        conn,
        actor_id=req.doctor_id,
        actor_name=f"{doc_name} ({hosp_name})",
        actor_role="DOCTOR",
        patient_uphid=req.patient_uphid,
        action="REQUEST_ACCESS",
        details=f"Doctor submitted access request for purpose: '{req.purpose}' (Duration: {req.duration_hours}h, Scope: {', '.join(req.requested_categories)})."
    )

    conn.commit()
    conn.close()

    payload = {
        "request_id": req_id,
        "patient_uphid": req.patient_uphid,
        "doctor_id": req.doctor_id,
        "doctor_name": doc_name,
        "doctor_specialization": doc_spec,
        "hospital_id": req.hospital_id,
        "hospital_name": hosp_name,
        "purpose": req.purpose,
        "duration_hours": req.duration_hours,
        "requested_categories": req.requested_categories,
        "requested_at": now_iso
    }

    await ws_manager.broadcast("CONSENT_REQUEST_CREATED", payload)
    return {"status": "SUCCESS", "request_id": req_id, "data": payload}

@app.get("/api/consent/pending/{uphid}")
def get_pending_requests(uphid: str):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT r.*, d.name as doctor_name, d.specialization as doctor_specialization, h.name as hospital_name
    FROM access_requests r
    JOIN doctors d ON r.doctor_id = d.id
    JOIN hospitals h ON r.hospital_id = h.id
    WHERE r.patient_uphid = ? AND r.status = 'PENDING'
    ORDER BY r.requested_at DESC
    """, (uphid,))
    
    rows = cursor.fetchall()
    requests = []
    for r in rows:
        item = dict(r)
        item["requested_categories"] = json.loads(item["requested_categories"])
        requests.append(item)
    conn.close()
    return requests

@app.get("/api/consent/active/{uphid}")
def get_active_consents(uphid: str):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT r.*, d.name as doctor_name, d.specialization as doctor_specialization, h.name as hospital_name
    FROM access_requests r
    JOIN doctors d ON r.doctor_id = d.id
    JOIN hospitals h ON r.hospital_id = h.id
    WHERE r.patient_uphid = ? AND (r.status IN ('APPROVED', 'EMERGENCY_BREAK_GLASS'))
    AND datetime(r.expires_at) > datetime('now')
    ORDER BY r.responded_at DESC
    """, (uphid,))
    
    rows = cursor.fetchall()
    active = []
    for r in rows:
        item = dict(r)
        if item["allowed_categories"]:
            item["allowed_categories"] = json.loads(item["allowed_categories"])
        active.append(item)
    conn.close()
    return active

@app.post("/api/consent/respond")
async def respond_to_consent(decision: ConsentDecision):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM access_requests WHERE id = ?", (decision.request_id,))
    req = cursor.fetchone()
    if not req:
        conn.close()
        raise HTTPException(status_code=404, detail="Request not found")

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    
    if decision.decision == "APPROVED":
        duration = decision.duration_hours or req["duration_hours"]
        expires_at = (now + timedelta(hours=duration)).isoformat()
        cats = decision.allowed_categories if decision.allowed_categories is not None else json.loads(req["requested_categories"])
        
        cursor.execute("""
        UPDATE access_requests 
        SET status = 'APPROVED', allowed_categories = ?, expires_at = ?, responded_at = ?, patient_note = ?
        WHERE id = ?
        """, (
            json.dumps(cats),
            expires_at,
            now_iso,
            decision.patient_note or "Authorized by patient via mobile consent portal.",
            decision.request_id
        ))

        log_audit_event(
            conn,
            actor_id=req["patient_uphid"],
            actor_name="Rahul Sharma",
            actor_role="PATIENT",
            patient_uphid=req["patient_uphid"],
            action="APPROVE_CONSENT",
            details=f"Patient approved doctor access. Duration: {duration}h. Permitted Categories: {', '.join(cats)}."
        )
    else:
        cursor.execute("""
        UPDATE access_requests 
        SET status = 'REJECTED', responded_at = ?, patient_note = ?
        WHERE id = ?
        """, (
            now_iso,
            decision.patient_note or "Declined by patient.",
            decision.request_id
        ))

        log_audit_event(
            conn,
            actor_id=req["patient_uphid"],
            actor_name="Rahul Sharma",
            actor_role="PATIENT",
            patient_uphid=req["patient_uphid"],
            action="REJECT_CONSENT",
            details="Patient rejected doctor access request."
        )

    conn.commit()

    cursor.execute("""
    SELECT r.*, d.name as doctor_name, h.name as hospital_name 
    FROM access_requests r
    JOIN doctors d ON r.doctor_id = d.id
    JOIN hospitals h ON r.hospital_id = h.id
    WHERE r.id = ?
    """, (decision.request_id,))
    updated_row = dict(cursor.fetchone())
    conn.close()

    await ws_manager.broadcast("CONSENT_DECISION", {
        "request_id": decision.request_id,
        "patient_uphid": req["patient_uphid"],
        "doctor_id": req["doctor_id"],
        "decision": decision.decision,
        "expires_at": updated_row.get("expires_at"),
        "allowed_categories": decision.allowed_categories
    })

    return {"status": "SUCCESS", "decision": decision.decision, "request": updated_row}

@app.post("/api/consent/revoke/{request_id}")
async def revoke_consent(request_id: str):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM access_requests WHERE id = ?", (request_id,))
    req = cursor.fetchone()
    if not req:
        conn.close()
        raise HTTPException(status_code=404, detail="Request not found")

    cursor.execute("UPDATE access_requests SET status = 'REVOKED' WHERE id = ?", (request_id,))
    
    log_audit_event(
        conn,
        actor_id=req["patient_uphid"],
        actor_name="Rahul Sharma",
        actor_role="PATIENT",
        patient_uphid=req["patient_uphid"],
        action="REVOKE_CONSENT",
        details=f"Patient instantly revoked active access session for Doctor ID {req['doctor_id']}."
    )
    conn.commit()
    conn.close()

    await ws_manager.broadcast("CONSENT_REVOKED", {
        "request_id": request_id,
        "doctor_id": req["doctor_id"],
        "patient_uphid": req["patient_uphid"]
    })

    return {"status": "SUCCESS", "message": "Access revoked immediately."}

# ----------------- EMERGENCY BREAK-GLASS APIs -----------------

@app.post("/api/emergency/break-glass")
async def break_glass_emergency(req: BreakGlassRequest):
    conn = get_db()
    cursor = conn.cursor()

    req_id = f"EMERG-{uuid.uuid4().hex[:6].upper()}"
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    expires_at = (now + timedelta(hours=4)).isoformat()

    cursor.execute("SELECT name, specialization FROM doctors WHERE id = ?", (req.doctor_id,))
    doc_row = cursor.fetchone()
    doc_name = doc_row["name"] if doc_row else "ER Doctor"

    cursor.execute("SELECT name FROM hospitals WHERE id = ?", (req.hospital_id,))
    hosp_row = cursor.fetchone()
    hosp_name = hosp_row["name"] if hosp_row else "Emergency Trauma Center"

    all_cats = ["Cardiology", "Endocrinology", "Surgery", "Diagnostic Labs", "Prescriptions", "General", "Radiology"]
    cursor.execute("""
    INSERT INTO access_requests (
        id, patient_uphid, doctor_id, hospital_id, purpose, duration_hours, 
        requested_categories, allowed_categories, status, is_emergency, emergency_reason, 
        requested_at, expires_at, responded_at
    )
    VALUES (?, ?, ?, ?, ?, 4, ?, ?, 'EMERGENCY_BREAK_GLASS', 1, ?, ?, ?, ?)
    """, (
        req_id,
        req.patient_uphid,
        req.doctor_id,
        req.hospital_id,
        f"[BREAK-GLASS] {req.trauma_category}: {req.emergency_reason}",
        json.dumps(all_cats),
        json.dumps(all_cats),
        req.emergency_reason,
        now_iso,
        expires_at,
        now_iso
    ))

    log_audit_event(
        conn,
        actor_id=req.doctor_id,
        actor_name=f"{doc_name} ({hosp_name})",
        actor_role="EMERGENCY_PHYSICIAN",
        patient_uphid=req.patient_uphid,
        action="BREAK_GLASS_EMERGENCY",
        details=f"CRITICAL: Emergency Break-Glass triggered! Trauma: {req.trauma_category}. Reason: '{req.emergency_reason}'. Access valid for 4h.",
        is_emergency=True
    )

    conn.commit()
    conn.close()

    emergency_payload = {
        "event": "EMERGENCY_BREAK_GLASS",
        "request_id": req_id,
        "patient_uphid": req.patient_uphid,
        "doctor_name": doc_name,
        "hospital_name": hosp_name,
        "trauma_category": req.trauma_category,
        "emergency_reason": req.emergency_reason,
        "timestamp": now_iso,
        "expires_at": expires_at
    }

    await ws_manager.broadcast("EMERGENCY_ALERT", emergency_payload)
    return {"status": "SUCCESS", "emergency_id": req_id, "data": emergency_payload}

# ----------------- AUDIT TRAIL & VERIFICATION APIs -----------------

@app.get("/api/audit/{uphid}")
def get_audit_trail(uphid: str):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT * FROM audit_logs 
    WHERE patient_uphid = ? 
    ORDER BY rowid DESC
    """, (uphid,))
    logs = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return logs

@app.get("/api/audit/verify/{uphid}")
def verify_audit_ledger(uphid: str):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_logs ORDER BY rowid ASC")
    all_logs = [dict(r) for r in cursor.fetchall()]
    conn.close()

    is_valid, msg, count = verify_audit_chain(all_logs)
    return {
        "is_valid": is_valid,
        "message": msg,
        "verified_entries_count": count,
        "latest_hash": all_logs[-1]["hash"] if all_logs else None
    }

# ----------------- CLINICAL ANALYTICS APIs -----------------

@app.get("/api/analytics/{uphid}")
def get_analytics(uphid: str):
    glucose_timeline = [
        {"date": "2024-06-10", "value": 182, "label": "Jun 2024 (Hospital A)"},
        {"date": "2024-10-15", "value": 174, "label": "Oct 2024 (Hospital A)"},
        {"date": "2025-01-12", "value": 168, "label": "Jan 2025 (Hospital A)"},
        {"date": "2025-08-25", "value": 142, "label": "Aug 2025 (Hospital B)"},
        {"date": "2025-11-05", "value": 128, "label": "Nov 2025 (Hospital C)"},
    ]

    hba1c_timeline = [
        {"date": "2024-06-10", "value": 8.9, "label": "Jun 2024"},
        {"date": "2024-10-15", "value": 8.5, "label": "Oct 2024"},
        {"date": "2025-01-12", "value": 8.2, "label": "Jan 2025"},
        {"date": "2025-08-25", "value": 7.4, "label": "Aug 2025"},
        {"date": "2025-11-05", "value": 6.8, "label": "Nov 2025"},
    ]

    bp_timeline = [
        {"date": "2024-06-10", "systolic": 152, "diastolic": 96, "label": "Jun 2024"},
        {"date": "2025-01-12", "systolic": 148, "diastolic": 94, "label": "Jan 2025"},
        {"date": "2025-08-24", "systolic": 146, "diastolic": 92, "label": "Aug 2025"},
        {"date": "2025-11-05", "systolic": 128, "diastolic": 82, "label": "Nov 2025"},
    ]

    return {
        "glucose": glucose_timeline,
        "hba1c": hba1c_timeline,
        "blood_pressure": bp_timeline,
        "summary": {
            "glycemic_control": "Blood sugar levels steadily improving with daily medication",
            "hypertension_status": "Blood pressure normalized to healthy range",
            "last_lipid_date": "2025-01-12"
        }
    }

# ----------------- DEMO RESET HELPER -----------------

@app.post("/api/demo/reset")
async def reset_demo_state():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS users")
    cursor.execute("DROP TABLE IF EXISTS access_requests")
    cursor.execute("DROP TABLE IF EXISTS audit_logs")
    cursor.execute("DROP TABLE IF EXISTS medical_records")
    cursor.execute("DROP TABLE IF EXISTS doctors")
    cursor.execute("DROP TABLE IF EXISTS hospitals")
    cursor.execute("DROP TABLE IF EXISTS patients")
    conn.commit()
    conn.close()

    init_db()
    await ws_manager.broadcast("DEMO_RESET", {"message": "Demo state reset to genesis."})
    return {"status": "SUCCESS", "message": "Demo state successfully reset to initial seed."}
