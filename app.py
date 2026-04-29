import json
import hashlib
from pathlib import Path
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

POLICY_PATH = Path("policy.json")
ACTION_POLICY_PATH = Path("action_policy.json")

CONFIDENCE_ORDER = {
    "low": 1,
    "medium": 2,
    "high": 3
}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_json(data):
    encoded = json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def evaluate_policy(manifest, policy):
    reasons = []

    trust_score = float(manifest.get("trust_score", 0))
    confidence = manifest.get("confidence", "low")
    claims = manifest.get("claims", {})
    upstream_error = manifest.get("upstream_error", False)

    if upstream_error and policy.get("on_upstream_error") == "reject":
        reasons.append("upstream_error is true and policy requires reject")

    if trust_score < policy["min_trust_score"]:
        reasons.append("trust_score is below policy minimum")

    if policy["require_identity"] and not claims.get("identity", False):
        reasons.append("identity is required but missing")

    if policy["require_timestamp"] and not claims.get("timestamp", False):
        reasons.append("timestamp is required but missing")

    required_conf = policy["min_confidence"]
    if CONFIDENCE_ORDER.get(confidence, 0) < CONFIDENCE_ORDER[required_conf]:
        reasons.append("confidence is below policy minimum")

    if upstream_error:
        decision = "error"
    elif reasons:
        decision = "reject"
    elif trust_score < 1.0:
        decision = "pending"
    else:
        decision = "accept"

    return {
        "stage": 306,
        "policy_engine": True,
        "decision": decision,
        "reasons": reasons,
        "policy": policy,
        "manifest_sha256": sha256_json(manifest),
        "policy_sha256": sha256_json(policy),
        "input_manifest": manifest
    }


def action_gate(decision_result, action_policy):
    decision = decision_result.get("decision", "error")

    try:
        action = action_policy["rules"][decision]
    except Exception:
        if action_policy.get("fail_closed", True):
            decision = "error"
            action = "block"
        else:
            action = "warn"

    return {
        "stage": 306,
        "action_gate": True,
        "decision": decision,
        "action": action,
        "allowed": action == "allow",
        "warning": action == "warn",
        "blocked": action == "block",
        "fail_closed": action_policy.get("fail_closed", True),
        "action_policy": action_policy,
        "action_policy_sha256": sha256_json(action_policy),
        "decision_result": decision_result
    }


HTML = """
<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <title>Stage306 REMEDA Verification Action Gate</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 1000px; margin: 40px auto; padding: 0 20px; background:#f8fafc; color:#0f172a; }
    .card { background:white; border:1px solid #e5e7eb; border-radius:16px; padding:24px; margin:18px 0; box-shadow:0 8px 24px rgba(15,23,42,.06); }
    textarea { width:100%; height:230px; font-family:monospace; }
    button { padding:12px 18px; border-radius:10px; border:0; background:#0f172a; color:white; font-weight:700; cursor:pointer; }
    pre { background:#020617; color:#e5e7eb; padding:18px; border-radius:12px; overflow:auto; }
    .allow { color:#15803d; font-weight:900; }
    .warn { color:#ca8a04; font-weight:900; }
    .block { color:#b91c1c; font-weight:900; }
  </style>
</head>
<body>
  <h1>Stage306 REMEDA Verification Action Gate</h1>
  <p>Stage306は、検証結果を実際の行動に変換します。</p>

  <div class="card">
    <h2>Action Rules</h2>
    <pre>{{ action_policy }}</pre>
  </div>

  <div class="card">
    <h2>Manifest Input</h2>
    <form method="post" action="/gate">
      <textarea name="manifest">{
  "trust_score": 1.0,
  "confidence": "high",
  "upstream_error": false,
  "claims": {
    "execution": true,
    "identity": true,
    "integrity": true,
    "timestamp": true,
    "workflow": "auto-observed"
  }
}</textarea>
      <br><br>
      <button type="submit">Action Gateで判定する</button>
    </form>
  </div>

  {% if result %}
  <div class="card">
    <h2>Action:
      <span class="{{ result['action'] }}">{{ result['action']|upper }}</span>
    </h2>
    <pre>{{ result_json }}</pre>
  </div>
  {% endif %}
</body>
</html>
"""


@app.route("/", methods=["GET"])
def index():
    action_policy = load_json(ACTION_POLICY_PATH)
    return render_template_string(
        HTML,
        action_policy=json.dumps(action_policy, ensure_ascii=False, indent=2),
        result=None
    )


@app.route("/gate", methods=["POST"])
def gate_form():
    manifest = json.loads(request.form["manifest"])
    policy = load_json(POLICY_PATH)
    action_policy = load_json(ACTION_POLICY_PATH)

    decision_result = evaluate_policy(manifest, policy)
    result = action_gate(decision_result, action_policy)

    return render_template_string(
        HTML,
        action_policy=json.dumps(action_policy, ensure_ascii=False, indent=2),
        result=result,
        result_json=json.dumps(result, ensure_ascii=False, indent=2)
    )


@app.route("/api/gate", methods=["POST"])
def gate_api():
    manifest = request.get_json(force=True)
    policy = load_json(POLICY_PATH)
    action_policy = load_json(ACTION_POLICY_PATH)

    decision_result = evaluate_policy(manifest, policy)
    return jsonify(action_gate(decision_result, action_policy))


@app.route("/api/action-policy", methods=["GET"])
def get_action_policy():
    return jsonify(load_json(ACTION_POLICY_PATH))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=3060, debug=True)
