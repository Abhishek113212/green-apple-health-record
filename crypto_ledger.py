"""
Green Apple - Cryptographic Audit Ledger & Integrity Engine
Implements tamper-evident SHA-256 hash chaining for all health data access events.
"""
import hashlib
import json
from datetime import datetime, timezone
from typing import Dict, Any, Tuple, List

GENESIS_HASH = "0000000000000000000000000000000000000000000000000000000000000000"

def compute_hash(data: Dict[str, Any], prev_hash: str) -> str:
    """Computes SHA-256 hash combining event data payload and previous hash in the chain."""
    canonical_str = json.dumps(data, sort_keys=True, separators=(',', ':'))
    combined = f"{prev_hash}|{canonical_str}"
    return hashlib.sha256(combined.encode('utf-8')).hexdigest()

def compute_record_signature(record_data: Dict[str, Any]) -> str:
    """Generates unique deterministic SHA-256 hash for a medical record's clinical content."""
    relevant_fields = {
        "patient_uphid": record_data.get("patient_uphid"),
        "hospital_id": record_data.get("hospital_id"),
        "record_type": record_data.get("record_type"),
        "title": record_data.get("title"),
        "date": record_data.get("date"),
        "diagnosis": record_data.get("diagnosis"),
        "details": record_data.get("details"),
    }
    canonical_str = json.dumps(relevant_fields, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(canonical_str.encode('utf-8')).hexdigest()

def verify_audit_chain(audit_entries: List[Dict[str, Any]]) -> Tuple[bool, str, int]:
    """
    Validates the cryptographic integrity of the entire audit chain.
    Returns: (is_valid, message, verified_count)
    """
    if not audit_entries:
        return True, "Audit log is empty (Genesis state).", 0
    
    current_prev_hash = GENESIS_HASH
    for idx, entry in enumerate(audit_entries):
        # Extract payload excluding hash and id
        payload = {
            "timestamp": entry.get("timestamp"),
            "actor_id": entry.get("actor_id"),
            "actor_name": entry.get("actor_name"),
            "actor_role": entry.get("actor_role"),
            "patient_uphid": entry.get("patient_uphid"),
            "action": entry.get("action"),
            "details": entry.get("details"),
            "ip_address": entry.get("ip_address"),
            "is_emergency": bool(entry.get("is_emergency", False))
        }
        
        expected_prev = entry.get("prev_hash")
        recorded_hash = entry.get("hash")
        
        if expected_prev != current_prev_hash:
            return False, f"Broken chain link at entry #{idx+1} (ID: {entry.get('id')}). PrevHash mismatch.", idx
            
        calculated_hash = compute_hash(payload, current_prev_hash)
        if calculated_hash != recorded_hash:
            return False, f"Hash integrity failure at entry #{idx+1} (ID: {entry.get('id')}). Expected {calculated_hash[:12]}..., got {recorded_hash[:12]}...", idx
            
        current_prev_hash = recorded_hash
        
    return True, f"Cryptographic integrity verified across all {len(audit_entries)} audit entries.", len(audit_entries)
