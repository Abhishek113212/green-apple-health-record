# 🍏 Green Apple — Interoperable & Consent-Driven Digital Health Record Network

> *"Why can't doctors access patient medical histories across hospitals?"*  
> **Green Apple** solves fragmented healthcare records by giving patients sovereign ownership over their data, enabling real-time granular consent across hospitals, instant emergency break-glass protocols, and tamper-evident cryptographic audit ledgers.

---

## 💡 The Core Problem & Green Apple's Solution

### The Current Reality
Suppose **Rahul Sharma** visited:
- 🏥 **Hospital A (City Care)**: Blood tests + Type 2 Diabetes diagnosis & Metformin Rx
- 🏥 **Hospital B (Metro Heart)**: 12-Lead ECG + Hypertension diagnosis & Telmisartan Rx
- 🏥 **Hospital C (Apex Super Speciality)**: Pre-op surgical consultation & previous appendectomy

Today, the doctor at Hospital C **cannot see** records from Hospital A or Hospital B. Patients are forced to carry physical paper files or undergo redundant tests.

### With Green Apple's Network
```
                 PATIENT (Rahul Sharma)
                           │
                           ▼
                 ┌───────────────────┐
                 │  Universal Health │
                 │ ID (UPHID / QR)   │
                 └─────────┬─────────┘
                           │
             ┌─────────────┼─────────────┐
             ▼             ▼             ▼
        Hospital A    Hospital B    Hospital C
       (Labs/Diabetes)  (ECG/Rx)     (Surgery)
             │             │             │
             └─────────────┼─────────────┘
                           ▼
                 SECURE HEALTH MESH
                           │
                           ▼
                   AUTHORIZED DOCTOR
             (Real-time Scoped Consent)
```

---

## 🚀 Key Features

| Feature | Capabilities |
| :--- | :--- |
| 🆔 **Universal Health ID (UPHID)** | Unique identity (`GA-IND-2026-9042`) and scannable QR code linking multi-hospital data. |
| 🔐 **Granular Consent Engine** | Doctor requests access $\rightarrow$ Patient receives real-time mobile push $\rightarrow$ Patient grants customized department permissions & time limit. |
| 🗂️ **Unified Medical Timeline** | Color-coded aggregated timeline showing diagnoses, lab biomarkers, medications, and surgical reports from all hospitals. |
| 🚨 **Emergency "Break-Glass" Access** | Trauma/ER protocol for unconscious patients with mandatory justification, instant SMS/family alerts, and high-priority red logging. |
| 🛡️ **Cryptographic Audit Ledger** | SHA-256 hash-chained ledger tracking every record view, export, consent update, and emergency access with one-click cryptographic integrity verification. |
| 📊 **Clinical Intelligence & Biomarkers** | Interactive trend charts (Fasting Glucose, HbA1c, Blood Pressure) and severe allergy alerts (e.g. *Penicillin Anaphylaxis*). |
| 🎭 **Live Split-Screen Demo Mode** | Built-in side-by-side interactive presenter simulator designed for hackathon pitches. |

---

## 🛠️ Quick Start & Setup

### Prerequisites
- **Python 3.10+** (Tested on Python 3.14)
- Modern web browser (Chrome, Edge, Firefox, Safari)

### 1. Install Dependencies
```bash
pip install fastapi uvicorn websockets pydantic jinja2 python-multipart httpx
```

### 2. Run the Application
```bash
python run.py
```
*Or directly with uvicorn:*
```bash
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Open the Web Application
Open your browser to:
👉 **[http://127.0.0.1:8000](http://127.0.0.1:8000)**

---

## 🏆 Hackathon 5-Step Live Pitch Guide

1. **Step 1 — The Problem (Doctor Desk)**:
   - Navigate to **"Doctor Desk (Hospital C)"**.
   - Show that Dr. Ananya Roy sees that Rahul's previous records from Hospital A & B are **Locked by Consent**.
2. **Step 2 — Doctor Requests Access**:
   - Click **"Send Real-Time Consent Request to Rahul"** with purpose *"Pre-operative evaluation"*.
3. **Step 3 — Patient Real-Time Authorization**:
   - Navigate to **"Patient Portal (Rahul)"** (or open the **"2-Screen Live Demo Mode"**).
   - An audio chime rings and an instant consent modal appears!
   - Customize permissions (e.g., allow Cardiology, Labs, Prescriptions) and click **"Authorize & Grant Access"** with celebratory confetti.
4. **Step 4 — Cross-Hospital Timeline Unlocked**:
   - Return to the Doctor Desk: the entire multi-hospital timeline, lab trend charts (HbA1c & Glucose), and allergy warnings are **dynamically unlocked**!
5. **Step 5 — Cryptographic Audit Integrity**:
   - Navigate to **"Audit & Cryptographic Ledger"**.
   - Click **"Verify Ledger Integrity"** to demonstrate SHA-256 hash chaining.
6. **Bonus — Emergency Break-Glass**:
   - Navigate to **"Emergency Break-Glass"** tab to demonstrate trauma room override with mandatory justification.

---

## 🧪 Running Automated Tests
```bash
python test_app.py
```
All system integration tests verify database initialization, privacy boundary enforcement, WebSocket event dispatching, and cryptographic chain validation.
