"""
Green Apple - Automated System & Integration Test Suite
"""
import sys
import os
import json
from fastapi.testclient import TestClient

# Ensure root dir is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from database import get_db, init_db

client = TestClient(app)

def test_full_system_flow():
    print("\n--- [1] Resetting Database & Testing Initial Seed ---")
    res = client.post("/api/demo/reset")
    assert res.status_code == 200, f"Reset failed: {res.text}"
    print("[PASS] Demo database initialized with seed data")

    print("\n--- [2] Testing Patient Profile API ---")
    res = client.get("/api/patient/GA-IND-2026-9042")
    assert res.status_code == 200
    patient = res.json()
    assert patient["name"] == "Rahul Sharma"
    assert any("Penicillin" in a for a in patient["allergies"])
    print(f"[PASS] Patient {patient['name']} (UPHID: {patient['uphid']}) successfully loaded")

    print("\n--- [3] Testing Doctor & Hospital List APIs ---")
    hosp_res = client.get("/api/hospitals")
    assert hosp_res.status_code == 200
    assert len(hosp_res.json()) >= 3

    doc_res = client.get("/api/doctors")
    assert doc_res.status_code == 200
    assert len(doc_res.json()) >= 3
    print("[PASS] Hospitals (A, B, C) and Doctors loaded successfully")

    print("\n--- [4] Verifying Privacy Block (Doctor has NO consent) ---")
    records_res = client.get("/api/records/GA-IND-2026-9042?caller_role=DOCTOR&doctor_id=DOC-101")
    assert records_res.status_code == 200
    records_data = records_res.json()
    assert records_data["authorized"] is False
    assert records_data["reason"] == "NO_ACTIVE_CONSENT"
    print("[PASS] Unauthorized doctor access was strictly BLOCKED as intended")

    print("\n--- [5] Doctor Submits Access Request ---")
    req_payload = {
        "patient_uphid": "GA-IND-2026-9042",
        "doctor_id": "DOC-101",
        "hospital_id": "HOSP-C",
        "purpose": "Pre-operative evaluation & cardiac clearance",
        "duration_hours": 24,
        "requested_categories": ["Cardiology", "Diagnostic Labs", "Prescriptions", "Surgery"]
    }
    req_res = client.post("/api/consent/request", json=req_payload)
    assert req_res.status_code == 200
    req_id = req_res.json()["request_id"]
    print(f"[PASS] Doctor submitted Access Request ID: {req_id}")

    # Check pending list
    pending_res = client.get("/api/consent/pending/GA-IND-2026-9042")
    assert pending_res.status_code == 200
    assert any(r["id"] == req_id for r in pending_res.json())
    print("[PASS] Request reflected in Patient's pending consent inbox")

    print("\n--- [6] Patient Approves Request with Granular Scope ---")
    decision_payload = {
        "request_id": req_id,
        "decision": "APPROVED",
        "allowed_categories": ["Cardiology", "Diagnostic Labs", "Surgery"],
        "duration_hours": 24,
        "patient_note": "Approved for pre-op review"
    }
    dec_res = client.post("/api/consent/respond", json=decision_payload)
    assert dec_res.status_code == 200
    print("[PASS] Patient approved consent with scoped permissions")

    print("\n--- [7] Doctor Queries Records with Active Consent ---")
    unlocked_res = client.get("/api/records/GA-IND-2026-9042?caller_role=DOCTOR&doctor_id=DOC-101")
    assert unlocked_res.status_code == 200
    unlocked_data = unlocked_res.json()
    assert unlocked_data["authorized"] is True
    assert len(unlocked_data["records"]) > 0
    print(f"[PASS] Access UNLOCKED! Doctor received {len(unlocked_data['records'])} cross-hospital records")

    print("\n--- [8] Testing Emergency Break-Glass Access ---")
    emerg_payload = {
        "patient_uphid": "GA-IND-2026-9042",
        "doctor_id": "DOC-102",
        "hospital_id": "HOSP-B",
        "emergency_reason": "Acute vehicular trauma, unconscious patient requiring immediate surgery",
        "trauma_category": "Severe Polytrauma"
    }
    emerg_res = client.post("/api/emergency/break-glass", json=emerg_payload)
    assert emerg_res.status_code == 200
    print(f"[PASS] Emergency Break-Glass triggered successfully: ID {emerg_res.json()['emergency_id']}")

    print("\n--- [9] Verifying Cryptographic Audit Ledger Integrity ---")
    audit_res = client.get("/api/audit/verify/GA-IND-2026-9042")
    assert audit_res.status_code == 200
    audit_data = audit_res.json()
    assert audit_data["is_valid"] is True
    print(f"[PASS] Cryptographic SHA-256 Chain Verified! Total entries: {audit_data['verified_entries_count']}")

    print("\n--- [10] Testing Admin Overview & Governance API (Abhishek Sahu) ---")
    admin_res = client.get("/api/admin/overview")
    assert admin_res.status_code == 200
    admin_data = admin_res.json()
    assert admin_data["admin_name"] == "Abhishek Sahu"
    assert admin_data["metrics"]["total_patients"] >= 3
    assert admin_data["metrics"]["total_doctors"] >= 3
    assert admin_data["metrics"]["total_hospitals"] >= 3
    print(f"[PASS] Admin Governance verified for: {admin_data['admin_name']} ({admin_data['admin_role']})")

    print("\n--- [11] Testing Master Directory APIs (Patients, Doctors, Hospitals, Records) ---")
    pats_res = client.get("/api/admin/patients")
    assert pats_res.status_code == 200 and len(pats_res.json()) >= 3

    docs_res = client.get("/api/admin/doctors")
    assert docs_res.status_code == 200 and len(docs_res.json()) >= 3

    hosps_res = client.get("/api/admin/hospitals")
    assert hosps_res.status_code == 200 and len(hosps_res.json()) >= 3

    recs_res = client.get("/api/admin/records")
    assert recs_res.status_code == 200 and len(recs_res.json()) >= 5
    print("[PASS] Master directory tables successfully populated")

    print("\n--- [12] Testing Demo User Login API (admin/admin123 & patient/patient123) ---")
    admin_login = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert admin_login.status_code == 200
    assert admin_login.json()["user"]["name"] == "Abhishek Sahu"
    print(f"[PASS] Admin login verified: {admin_login.json()['user']['name']}")

    patient_login = client.post("/api/auth/login", json={"username": "patient", "password": "patient123"})
    assert patient_login.status_code == 200
    assert patient_login.json()["user"]["name"] == "Rahul Sharma"
    print(f"[PASS] Patient login verified: {patient_login.json()['user']['name']}")

    print("\n--- [13] Testing New User Registration API ---")
    reg_payload = {
        "role": "PATIENT",
        "name": "Neha Gupta",
        "username": "neha",
        "password": "neha123",
        "age": 28,
        "gender": "Female",
        "blood_group": "B+",
        "allergies": ["Dust Allergy"],
        "chronic_conditions": ["Mild Asthma"]
    }
    reg_res = client.post("/api/auth/register", json=reg_payload)
    assert reg_res.status_code == 200
    reg_user = reg_res.json()["user"]
    assert reg_user["username"] == "neha"
    assert reg_user["associated_id"].startswith("GA-IND-2026-")
    print(f"[PASS] New patient registered: {reg_user['name']} (UPHID: {reg_user['associated_id']})")

    # Verify logging in with newly registered user
    neha_login = client.post("/api/auth/login", json={"username": "neha", "password": "neha123"})
    assert neha_login.status_code == 200
    print("[PASS] Newly registered user successfully authenticated")

    print("\n========================================================")
    print("SUCCESS: ALL GREEN APPLE SYSTEM INTEGRATION TESTS PASSED!")
    print("========================================================")

if __name__ == "__main__":
    test_full_system_flow()
