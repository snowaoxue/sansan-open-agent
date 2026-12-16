. "$PSScriptRoot\Claim.ps1"
function dec($x){return ,([Convert]::FromBase64String($x))}
function enc($x){[Convert]::ToBase64String($x)}
function pubkey($x){
 $p=[Security.Cryptography.RSAParameters]::new()
 $p.Modulus=dec $x
 $p.Exponent=dec 'AQAB'
 $k=[Security.Cryptography.RSA]::Create()
 $k.ImportParameters($p)
 return $k
}
function emit($v){[Console]::WriteLine(($v|ConvertTo-Json -Compress))}
$q=[Security.Cryptography.RSACng]::new(2048)
try{
 $n=enc $q.ExportParameters($false).Modulus
 $qp=Digest $utf.GetBytes("RSA:"+$n+":AQAB")
 emit @{n=$n;pin=$qp}
 while($line=[Console]::ReadLine()){
  $x=$line|ConvertFrom-Json
  if($x.op -eq 'new'){
   $b=dec $x.b;$m=dec $x.m
   $r=NewROClaim (pubkey $x.s) (pubkey $x.d) $q $x.sp $x.dp $qp $b (dec $x.a) (dec $x.sig) $m
   emit @{req=(enc $r.msg);sig=(enc $r.sig)}
  }elseif($x.op -eq 'cancel'){CancelROClaim;emit 'CANCELLED'}
  elseif($x.op -eq 'finish'){
   try{$v=CompleteROClaim $x.root $b $m (dec $x.msg) (dec $x.sig);emit $v.Id}
   catch{emit $_.Exception.Message}
  }else{throw 'TEST_OP'}
 }
}finally{$q.Dispose()}
