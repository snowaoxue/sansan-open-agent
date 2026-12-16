"""Cloud-only synthetic artifact exchange. Never reads local household configuration."""
import hashlib
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from job_ledger import Ledger, initialize

BASE = ROOT / "tests" / "three-role"
PROFILE = BASE / "home-profile.synthetic.json"

def need(condition, label):
    if not condition:
        raise RuntimeError(label)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")

def emit_output(key, value):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as dest:
        dest.write(f"{key}={value}\n")

def load_artifact(path, expected):
    raw = path.read_bytes()
    need(digest(raw) == expected, "artifact digest mismatch")
    return raw

phase = sys.argv[1]
role = {"dispatch":"coordinator","work":"worker","verify":"coordinator","observe":"observer"}[phase]
profile_bytes = PROFILE.read_bytes()
profile = json.loads(profile_bytes)
# Compare the canonical fixture across platforms, not checkout line endings.
profile_digest = digest(canonical(profile))
node = profile["nodes"][role]
need(os.environ["RUNNER_ARCH"].lower() == node["arch"], "architecture mismatch")
expected_os = {"macOS":"macOS","Windows":"Windows","Linux":"Linux"}[node["system"]]
need(os.environ["RUNNER_OS"] == expected_os, "operating system mismatch")
need(os.environ["PROFILE_RUNNER"] == node["runner"], "runner label mismatch")
need(profile["fixtures"]["jobs"] == "synthetic-only" and profile["fixtures"]["no_real_network_endpoints"], "not a synthetic profile")

out = ROOT / "smoke-out"
out.mkdir(exist_ok=True)
if phase == "dispatch":
    need("dispatch" in node["role"], "coordinator role")
    raw = canonical({"id":"synthetic-profile-01","input":"example payload","profile_sha256":profile_digest})
    (out / "job.json").write_bytes(raw)
    emit_output("job_sha256", digest(raw))
    print("PASS Linux coordinator dispatched one synthetic artifact using the profile")
elif phase == "work":
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    raw = load_artifact(ROOT / "job-in" / "job.json", os.environ["JOB_SHA256"])
    job = json.loads(raw)
    need("claim-approved-job" in node["role"], "worker role mismatch")
    need(job["profile_sha256"] == profile_digest, "canonical profile digest mismatch")
    with TemporaryDirectory() as td:
        db = Path(td) / "ledger.sqlite"
        initialize(db)
        ledger = Ledger(db)
        ledger.enqueue(job["id"], raw)
        need(ledger.claim(job["id"], raw), "claim")
        receipt = canonical({"id":job["id"],"job_sha256":digest(raw),"status":"done"})
        ledger.record_result(job["id"], raw, receipt)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pub = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        sig = key.sign(receipt, padding.PKCS1v15(), hashes.SHA256())
    (out / "receipt.json").write_bytes(receipt)
    (out / "receipt.sig").write_bytes(sig)
    (out / "public.der").write_bytes(pub)
    emit_output("pub_sha256", digest(pub))
    print("PASS Windows consumed the Linux coordinator artifact, recorded one claim, and signed one receipt")
elif phase == "verify":
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    bundle = ROOT / "receipt-in"
    pub = load_artifact(bundle / "public.der", os.environ["PUB_SHA256"])
    receipt = (bundle / "receipt.json").read_bytes()
    serialization.load_der_public_key(pub).verify((bundle / "receipt.sig").read_bytes(), receipt, padding.PKCS1v15(), hashes.SHA256())
    need(json.loads(receipt) == {"id":"synthetic-profile-01","job_sha256":os.environ["JOB_SHA256"],"status":"done"}, "receipt binding")
    (out / "status.json").write_bytes(receipt)
    emit_output("status_sha256", digest(receipt))
    print("PASS Linux coordinator independently verified and bound the Windows receipt")
else:
    need(not node["can_dispatch"] and not node["can_control_worker"], "observer role in profile")
    need(set(node["role"]) == {"read-status", "read-receipt"}, "read-only profile role")
    raw = load_artifact(ROOT / "status-in" / "status.json", os.environ["STATUS_SHA256"])
    need(json.loads(raw)["status"] == "done", "wrong state")
    print("PASS ARM Linux read the verified status; real observer permissions are not proven")
