"""Host-only adapter. No signer or filesystem publisher supplied by the queue."""
import re,time
from dispatch import pin,h,check,claim

def body(job,m,t,end):
    check(re.fullmatch("RO-[A-F0-9]{32}",job))
    check(type(m)==bytes and 0<len(m)<=4194304)
    check(type(t)==type(end)==int and 10**9<=t<=int(time.time())<end<10**10 and end-t<=120)
    return f"Q7-RO-TSV-v1|{job}|{h(m)}|{t}|{end}|source,integrity,duplicate".encode("ascii")

def issue(ledger,snow,imac,pins,job,m,t,end,approval):
    check((pin(snow),pin(imac))==pins and len(set(pins))==2)
    b=body(job,m,t,end)
    check(snow.valid(b"Q7-RO/approve\0"+b,approval) is True)
    claim(ledger,job+".issued",b)
    raw=b"Q7-RO/dispatch\0"+b
    sig=imac.sign(raw)
    check(imac.valid(raw,sig) is True)
    return b,approval,sig,m
