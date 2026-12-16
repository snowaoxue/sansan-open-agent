"""Offline wiring. Trusted host provides pinned RSA handles and private ledger only."""
import base64, hashlib, json, os, re, time
from pathlib import Path

def h(b):
    return hashlib.sha256(b).hexdigest()

def check(ok):
    if not ok:
        raise ValueError("DENIED")

def pin(k):
    n,e=k.ne()
    check(n.bit_length()==2048 and e==65537)
    return h(b"RSA:"+base64.b64encode(n.to_bytes(256,"big"))+b":AQAB")

def claim(root,name,data):
    with (root/name).open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    fd=os.open(str(root),os.O_RDONLY|os.O_DIRECTORY) if os.name=="posix" else None
    if fd is not None:
        try: os.fsync(fd)
        finally: os.close(fd)
