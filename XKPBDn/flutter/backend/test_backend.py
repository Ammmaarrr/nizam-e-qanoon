"""Quick integration test for the courtroom backend."""
import json
import sys
import httpx

BASE = "http://127.0.0.1:8000"

def main():
    health = httpx.get(f"{BASE}/health", timeout=10).json()
    print("health:", json.dumps(health, indent=2))

    payload = {
        "side": "defense",
        "round": 1,
        "phase": "opening",
        "user_arg": "My Lord, the prosecution has not established chain of custody.",
        "transcript": "(opening)",
    }
    print("\nTesting /agent/opponent (may take 1-3 min on first load)...")
    r = httpx.post(f"{BASE}/agent/opponent", json=payload, timeout=300)
    print("status:", r.status_code)
    data = r.json()
    print("text:", (data.get("text") or "")[:200])
    if r.status_code != 200 or not data.get("text"):
        sys.exit(1)
    print("\nOK — backend agents responding.")

if __name__ == "__main__":
    main()
