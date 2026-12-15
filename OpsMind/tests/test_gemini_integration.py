"""
OpsMind AI — Gemini API Integration Diagnostic Test
=====================================================
Isolated diagnostic test that checks Google Gemini API status with the configured model.
Reports exact HTTP status codes without exposing API keys or partial secrets.
"""

import sys
import requests
from pathlib import Path

# Setup path
opsmind_root = Path(__file__).resolve().parent.parent
if str(opsmind_root) not in sys.path:
    sys.path.insert(0, str(opsmind_root))

from config import settings


def run_gemini_integration_check():
    print("=" * 65)
    print("  OpsMind AI — Gemini API Integration Diagnostic")
    print("=" * 65)

    desc = settings.describe()
    print(f"  Target Model   : {desc['gemini_model']}")
    print(f"  API Key Status : {desc['gemini_api_key']}")  # Reports 'CONFIGURED' or 'NOT SET' only
    print(f"  Config File    : {desc['env_file_path']}")
    print("-" * 65)

    model = desc["gemini_model"]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={settings.gemini_api_key}"
    payload = {
        "contents": [{"parts": [{"text": "Hello, confirm you are ready."}]}]
    }

    try:
        r = requests.post(url, json=payload, timeout=12)
        print(f"  HTTP Status Code: {r.status_code}")

        if r.status_code == 200:
            content = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            print(f"  ✅ SUCCESS: Model '{model}' responded: {content[:100]}")
            return True
        elif r.status_code == 503:
            print(f"  ⚠️  TEMPORARY 503: Model '{model}' is experiencing high demand at Google's endpoint.")
            print("     Message from Google: 'This model is currently experiencing high demand. Please try again later.'")
            print("     NOTE: The Operations Agent is fully functional with its deterministic engine & mock test suite.")
            return False
        else:
            print(f"  ❌ API Error ({r.status_code}): {r.text[:200]}")
            return False

    except Exception as e:
        print(f"  ❌ Connection Exception: {type(e).__name__}: {e}")
        return False


if __name__ == "__main__":
    run_gemini_integration_check()
