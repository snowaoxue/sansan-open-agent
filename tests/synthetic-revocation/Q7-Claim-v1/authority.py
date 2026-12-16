"""Local trusted host only. No listener. One durable DB per authority, never per connection."""
import re,sqlite3,time
from contextlib import contextmanager
from dispatch import pin,h,check

scope="source,integrity,duplicate"
jobpat=r"RO-[A-F0-9]{32}"
hexpat=r"[a-f0-9]{64}"
def now(): return int(time.time())

@contextmanager
def transaction(db):
    c=sqlite3.connect(db,timeout=1,isolation_level=None)
    try:
        c.execute("PRAGMA synchronous=FULL")
        c.execute("BEGIN IMMEDIATE")
        yield c
        c.commit()
    finally:
        c.close()

def initialize_empty(db):
    # Local provisioning only. Never recreate after loss.
    with transaction(db) as c:
        c.execute("CREATE TABLE tickets(id TEXT PRIMARY KEY,digest TEXT,issued INTEGER,expiry INTEGER,state TEXT NOT NULL)")

class Authority:
    def __init__(self,db,snow_public,dispatcher,q7_public,pins):
        check(tuple(map(pin,(snow_public,dispatcher,q7_public)))==pins and len(set(pins))==3)
        self.db,self.s,self.d,self.q=db,snow_public,dispatcher,q7_public

    def register_local(self,b,approval,dispatch):
        check(len(b)<=256 and re.fullmatch(fr"Q7-RO-TSV-v1\|{jobpat}\|{hexpat}\|[0-9]{{10}}\|[0-9]{{10}}\|{scope}",b.decode("ascii")))
        _,j,_,t,z,_=b.decode("ascii").split("|")
        check(self.s.valid(b"Q7-RO/approve\0"+b,approval) is True)
        check(self.d.valid(b"Q7-RO/dispatch\0"+b,dispatch) is True)
        with transaction(self.db) as c:
            check(int(t)<=now()<int(z)<=int(t)+120)
            c.execute("INSERT INTO tickets VALUES(?,?,?,?,'approved')",(j,h(b),int(t),int(z)))

    def revoke_local(self,j):
        # Authenticated local UI only. Tombstones also block delayed registration.
        check(re.fullmatch(jobpat,j))
        with transaction(self.db) as c:
            c.execute("INSERT OR IGNORE INTO tickets(id,state) VALUES(?,'revoked')",(j,))
            c.execute("UPDATE tickets SET state='revoked' WHERE id=? AND state='approved'",(j,))
            return c.execute("SELECT state FROM tickets WHERE id=?",(j,)).fetchone()[0]

    def take(self,req,sig):
        check(len(req)<=300 and len(sig)==256)
        check(self.q.valid(b"Q7-RO/take\0"+req,sig) is True)
        check(re.fullmatch(fr"take1\|{jobpat}\|{hexpat}\|{hexpat}\|[0-9]{{10}}\|{scope}",req.decode("ascii")))
        _,j,d,nonce,ts,_=req.decode("ascii").split("|")
        with transaction(self.db) as c:
            t=now()
            row=c.execute("SELECT expiry FROM tickets WHERE id=? AND digest=? AND state='approved' AND issued<=?",(j,d,t)).fetchone()
            check(row and int(ts)<=t<int(ts)+15)
            end=min(row[0],t+10,int(ts)+15)
            check(t<end)
            check(c.execute("UPDATE tickets SET state='claimed' WHERE id=? AND state='approved'",(j,)).rowcount==1)
        # Commit before signing. Failure or lost reply burns this ID.
        check(t<=now()<end)
        msg=req+f"|claimed|{t}|{end}".encode("ascii")
        proof=self.d.sign(b"Q7-RO/grant\0"+msg)
        check(t<=now()<end)
        return msg,proof
