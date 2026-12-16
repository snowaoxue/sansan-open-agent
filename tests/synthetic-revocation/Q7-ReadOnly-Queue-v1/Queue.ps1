#Requires -Version 5.1
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$utf=[Text.UTF8Encoding]::new($false,$true)
$core=Join-Path $PSScriptRoot '..\QiqiBridge-02\WorkerCore.ps1'
if((Get-FileHash -LiteralPath $core).Hash -cne '0009EF7B52A74DAF500DD2590873184443871056ADECE111F19DFEBA0F734995'){throw 'CORE'}
. $core
function AssertRole([Security.Cryptography.RSA]$key,$pin,[string]$role,[byte[]]$msg,[byte[]]$sig){
 $p=$key.ExportParameters($false)
 $s='RSA:'+ [Convert]::ToBase64String($p.Modulus)+':'+[Convert]::ToBase64String($p.Exponent)
 if($key.KeySize -ne 2048 -or [Convert]::ToBase64String($p.Exponent) -cne 'AQAB' -or (Digest $utf.GetBytes($s)) -cne $pin){throw 'PIN'}
 $raw=[byte[]]($utf.GetBytes("Q7-RO/$role"+[char]0)+$msg)
 if(!$key.VerifyData($raw,$sig,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pkcs1)){throw 'SIGNATURE'}
}
# Local trusted host supplies directory and keys. Never take either from the inbox.
function InvokeReadOnlyBatch($root,$snow,$imac,[string]$snowPin,[string]$imacPin,[byte[]]$msg,[byte[]]$proof,[byte[]]$sig,[byte[]]$data){
 if($msg.Length -gt 256 -or !$data.Length -or $data.Length -gt 4194304 -or $snowPin -eq $imacPin){throw 'BOUNDARY'}
 $msg=$msg.Clone()
 $data=$data.Clone()
 if($utf.GetString($msg) -cnotmatch '\AQ7-RO-TSV-v1\|(RO-[A-F0-9]{32})\|([0-9a-f]{64})\|([0-9]{10})\|([0-9]{10})\|source,integrity,duplicate\z'){throw 'TYPE'}
 $id=$Matches[1];$mh=$Matches[2];$t=[long]$Matches[3];$end=[long]$Matches[4]
 AssertRole $snow $snowPin approve $msg $proof
 AssertRole $imac $imacPin dispatch $msg $sig
 if((Digest $data) -cne $mh){throw 'INPUT'}
 CheckPath $root $true
 $permit=Join-Path $root "permit\$id.active"
 $spent=Join-Path $root "ledger\$id.spent"
 CheckPath (Join-Path $root 'ledger') $true
 if([IO.File]::Exists($spent)){throw 'REPLAY'}
 if(![IO.File]::Exists($permit)){throw 'NO_LIVE_APPROVAL'}
 $handle=[IO.File]::Open($permit,'Open','Read','None')
 try{
  CheckPath $permit $false
  $buf=[byte[]]::new(64)
  if($handle.Length -ne 64 -or $handle.Read($buf,0,64) -ne 64 -or $utf.GetString($buf) -cne (Digest $msg)){throw 'REVOKED'}
  $now=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
  if($t -gt $now -or $end -le $now -or $end-$t -gt 120){throw 'TIME'}
  $f=[IO.File]::Open($spent,'CreateNew','Write','None')
  try{$f.Write($buf,0,64);$f.Flush($true)}finally{$f.Dispose()}
 }finally{$handle.Dispose()}
 if([DateTimeOffset]::UtcNow.ToUnixTimeSeconds() -ge $end){throw 'TIME'}
 Audit $data $id $mh
}
# Authorization check only. No task API.
function AssertRORecovery($key,$trustedPin,$snowPin,$imacPin,[string]$nonce,[byte[]]$sig){
 if($nonce -cnotmatch '\A[a-f0-9]{64}\z' -or $trustedPin -in @($snowPin,$imacPin)){throw 'ROLE'}
 $msg=$utf.GetBytes("start_if_stopped|Q7-RO-Worker-v1|$nonce|120")
 AssertRole $key $trustedPin recover $msg $sig
}
