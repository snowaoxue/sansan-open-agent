import os,sys,subprocess,tempfile,base64,json,time
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.hazmat.primitives import hashes
from cryptography.exceptions import InvalidSignature
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root),str(root.parent/"Q7-Dispatch-Wiring-v1"),str(root.parent/"Q7-ReadOnly-Queue-v1")]
from authority import Authority,initialize_empty,pin
from issuer import body
enc=lambda b:base64.b64encode(b).decode()
dec=base64.b64decode
class Public:
    def __init__(self,p):self.p=p
    def ne(self):return self.p.public_numbers().n,65537
    def valid(self,b,s):
        try:self.p.verify(s,b,padding.PKCS1v15(),hashes.SHA256())
        except InvalidSignature:return False
        return True
class TestKey(Public):
    def __init__(self):
        self.k=rsa.generate_private_key(65537,2048)
        super().__init__(self.k.public_key())
        self.count=0
    def sign(self,b):
        self.count+=1
        return self.k.sign(b,padding.PKCS1v15(),hashes.SHA256())
def send(**kw):
    p.stdin.write(json.dumps(kw)+"\n");p.stdin.flush()
    return json.loads(p.stdout.readline())
def expect(label,a,b):
    if a!=b:raise AssertionError((label,a,b))
    print("PASS",label)
def denied(label,req):
    before=d.count
    try:auth.take(*req)
    except ValueError:expect(label,d.count,before);return
    raise AssertionError(label)
def start(k,register=True):
    t=int(time.time())
    j="RO-"+k*32
    m=b"offline\tfixture"
    b=body(j,m,t,t+120)
    a=s.sign(b"Q7-RO/approve\0"+b)
    sig=d.sign(b"Q7-RO/dispatch\0"+b)
    if register:auth.register_local(b,a,sig)
    v=send(op="new",s=enc(s.ne()[0].to_bytes(256,"big")),d=enc(d.ne()[0].to_bytes(256,"big")),sp=pin(s),dp=pin(d),b=enc(b),m=enc(m),a=enc(a),sig=enc(sig))
    return j,(dec(v["req"]),dec(v["sig"]))
def finish(pair):
    return send(op="finish",root=str(ledger),msg=enc(pair[0]),sig=enc(pair[1]))
def fake(req,delta=8):
    t=int(time.time())
    b=req[0]+f"|claimed|{t}|{t+delta}".encode()
    return b,d.sign(b"Q7-RO/grant\0"+b)
env=dict(os.environ,PSModulePath=os.path.join(os.environ["SystemRoot"],r"System32\WindowsPowerShell\v1.0\Modules"))
with tempfile.TemporaryDirectory(dir=root) as td,subprocess.Popen(["powershell.exe","-NoProfile","-NonInteractive","-File",str(root/"pipe.ps1")],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=env) as p:
    try:
        ledger=Path(td)
        v=json.loads(p.stdout.readline())
        q=Public(rsa.RSAPublicNumbers(65537,int.from_bytes(dec(v["n"]),"big")).public_key())
        s,d=TestKey(),TestKey()
        db=ledger/"test.db"
        initialize_empty(db)
        auth=Authority(db,Public(s.p),d,q,(pin(s),pin(d),v["pin"]))
        j,r=start("A",False);denied("unknown no signature",r)
        j,r=start("B");expect("revoke first",auth.revoke_local(j),"revoked");denied("revoked no signature",r)
        j,r=start("C");denied("bad requester",(r[0],bytes(256)))
        grant=auth.take(*r)
        expect("claim first",auth.revoke_local(j),"claimed")
        denied("second claim no signature",r)
        expect("verified grant",finish(grant),j)
        expect("duplicate reply",finish(grant),"NO_PENDING")
        _,r=start("C",False);expect("persistent spend",finish(fake(r)),"SPENT")
        j,r=start("D");expect("wrong binding",finish(grant),"BINDING")
        j,r=start("E");expect("expired",finish(fake(r,0)),"EXPIRED")
        j,r=start("F");g=auth.take(*r);send(op="cancel");expect("disconnect",finish(g),"NO_PENDING")
        j,r=start("1");expect("bad grant signature",finish((fake(r)[0],bytes(256))),"SIGNATURE")
        expect("only one local claim",len(list(ledger.glob("*.claimed"))),1)
    finally:p.stdin.close()
    if p.wait(timeout=5):raise RuntimeError("PS")
