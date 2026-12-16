#Requires -Version 5.1
. "$PSScriptRoot\..\Q7-ReadOnly-Queue-v1\Queue.ps1"
$script:pendingClaim=$null
function CancelROClaim { $script:pendingClaim=$null }
function NewROClaim($snow,$mac,$q7,$sp,$mp,$qp,[byte[]]$body,[byte[]]$approval,[byte[]]$dispatch,[byte[]]$material){
 CancelROClaim
 if($sp -eq $mp -or $qp -in @($sp,$mp) -or $body.Length -gt 256 -or !$material.Length -or $material.Length -gt 4194304){throw 'ROLE'}
 $body=$body.Clone()
 if($utf.GetString($body) -cnotmatch '\AQ7-RO-TSV-v1\|(RO-[A-F0-9]{32})\|([0-9a-f]{64})\|([0-9]{10})\|([0-9]{10})\|source,integrity,duplicate\z'){throw 'TYPE'}
 $id=$Matches[1];$mh=$Matches[2];$t=[long]$Matches[3];$end=[long]$Matches[4]
 AssertRole $snow $sp approve $body $approval
 AssertRole $mac $mp dispatch $body $dispatch
 if((Digest $material) -cne $mh){throw 'INPUT'}
 $pub=$q7.ExportParameters($false)
 if($q7.KeySize -ne 2048 -or [Convert]::ToBase64String($pub.Exponent) -cne 'AQAB' -or (Digest $utf.GetBytes(('RSA:'+ [Convert]::ToBase64String($pub.Modulus)+':AQAB'))) -cne $qp){throw 'Q7_PIN'}
 $rng=[Security.Cryptography.RandomNumberGenerator]::Create()
 $buf=[byte[]]::new(32)
 try{$rng.GetBytes($buf)}finally{$rng.Dispose()}
 $nonce=(Digest $buf)
 $stamp=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
 if($t -gt $stamp -or $stamp -ge $end -or $end-$t -gt 120){throw 'TIME'}
 $digest=Digest $body
 $req="take1|$id|$digest|$nonce|$stamp|source,integrity,duplicate"
 $sig=$q7.SignData($utf.GetBytes("Q7-RO/take"+[char]0+$req),[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pkcs1)
 $script:pendingClaim=@{id=$id;req=$req;digest=$digest;mh=$mh;stamp=$stamp;end=$end;key=$mac;pin=$mp;elapsed=[Diagnostics.Stopwatch]::StartNew()}
 [pscustomobject]@{msg=$utf.GetBytes($req);sig=$sig}
}
function CompleteROClaim([string]$ledger,[byte[]]$body,[byte[]]$material,[byte[]]$reply,[byte[]]$proof){
 $p=$script:pendingClaim
 CancelROClaim
 if(!$p){throw 'NO_PENDING'}
 if(!$reply -or $reply.Length -gt 340 -or $proof.Length -ne 256 -or (Digest $body) -cne $p.digest -or (Digest $material) -cne $p.mh){throw 'MISMATCH'}
 AssertRole $p.key $p.pin grant $reply $proof
 $pattern='\A'+[regex]::Escape($p.req)+'\|claimed\|([0-9]{10})\|([0-9]{10})\z'
 if($utf.GetString($reply) -cnotmatch $pattern){throw 'BINDING'}
 $t=[long]$Matches[1];$z=[long]$Matches[2]
 CheckPath $ledger $true
 $path=Join-Path $ledger ($p.id+'.claimed')
 $now=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
 if($t -lt $p.stamp -or $t -gt $now -or $now -ge $z -or $z -gt $p.end -or $z-$t -gt 10 -or $z-$p.stamp -gt 15 -or $p.elapsed.Elapsed.TotalSeconds -ge 15){throw 'EXPIRED'}
 if([IO.File]::Exists($path)){throw 'SPENT'}
 $f=[IO.File]::Open($path,'CreateNew','Write','None')
 try{$f.Write($reply,0,$reply.Length);$f.Flush($true)}finally{$f.Dispose()}
 if([DateTimeOffset]::UtcNow.ToUnixTimeSeconds() -ge $z -or $p.elapsed.Elapsed.TotalSeconds -ge 15){throw 'EXPIRED'}
 [pscustomobject]@{Id=$p.id;BodyHash=$p.digest;Expires=$z}
}
