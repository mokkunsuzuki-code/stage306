# Stage306 REMEDA Verification Action Gate

Stage306 connects verification results to real actions.

Stage305 answered:

> Is this manifest acceptable?

Stage306 answers:

> What should the system do next?

---

## Core Concept

Verification alone is not enough.

Stage306 transforms:

```text
verification → decision → action
Action Rules
{
  "policy_id": "remeda-action-gate-v1",
  "stage": 306,
  "rules": {
    "accept": "allow",
    "pending": "warn",
    "reject": "block",
    "error": "block"
  },
  "fail_closed": true
}
Meaning
Decision	Action
accept	allow
pending	warn
reject	block
error	block
Why this matters

Before Stage306:

reject → just a result

After Stage306:

reject → block execution
error  → fail-closed

This is the point where REMEDA becomes usable as a real control layer.

Fail-Closed

If the system cannot determine a safe action, it blocks.

unknown / error → block

This prevents unsafe continuation.

Run locally
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py

Open:

open http://127.0.0.1:3060
API
curl -X POST http://127.0.0.1:3060/api/gate \
  -H "Content-Type: application/json" \
  -d '{
    "trust_score": 1.0,
    "confidence": "high",
    "upstream_error": false,
    "claims": {
      "execution": true,
      "identity": true,
      "integrity": true,
      "timestamp": true
    }
  }'
License

MIT License

Copyright (c) 2025 Motohiro Suzuki
