"""
Green Apple - Server Launcher
Starts the Uvicorn ASGI server with automatic reload for development.
"""
import uvicorn
import os
import sys

if __name__ == "__main__":
    print("=" * 60)
    print("[GREEN APPLE] Universal Patient Health Record Network")
    print("   Interoperable * Consent-Driven * Cryptographically Audited")
    print("=" * 60)
    print("Starting server at: http://127.0.0.1:8000")
    print("=" * 60)
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
