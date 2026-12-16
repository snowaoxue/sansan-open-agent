function CheckPath([string]$path,[bool]$folder){
 if($path -notmatch '^[A-Za-z]:\\' -or $path -match '\\\.\.?\\'){throw 'LOCAL_PATH_REQUIRED'}
 $file=[IO.FileInfo]::new($path)
 $a=[IO.File]::GetAttributes($path)
 if(($a -band 1024) -or ([bool]($a -band 16) -ne $folder)){throw 'PATH_REJECTED'}
 $parent=$file.Directory
 while($parent){if($parent.Attributes -band 1024){throw 'LINK_REJECTED'};$parent=$parent.Parent}
}
function ReadSmall($path,$limit){
 CheckPath $path $false
 $h=[IO.File]::Open($path,'Open','Read','Read')
 try{
  if($h.Length -lt 1 -or $h.Length -gt $limit){throw 'SIZE_LIMIT'}
  $buf=[byte[]]::new($h.Length)
  if($h.Read($buf,0,$buf.Length) -ne $buf.Length){throw 'SHORT_READ'}
  return ,$buf
 }finally{$h.Dispose()}
}
function Digest([byte[]]$bytes){
 $sha=[Security.Cryptography.SHA256]::Create()
 try{return [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}
}
function PutOnce($target,[string]$value){
 if([IO.File]::Exists($target)){
  if($utf.GetString((ReadSmall $target 2097152)) -cne $value){throw 'OUTPUT_CONFLICT'}
  return
 }
 $tmp=$target+'.'+[guid]::NewGuid().ToString('N')+'.tmp'
 $stream=[IO.File]::Open($tmp,'CreateNew','Write','None')
 try{$bytes=$utf.GetBytes($value);$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
 [IO.File]::Move($tmp,$target)
}
function Audit([byte[]]$data,$id,$hash){
 $lines=$utf.GetString($data).TrimStart([char]65279).TrimEnd([char]10,[char]13) -split '\r?\n'
 if($lines.Count -gt 2000){throw 'ROW_LIMIT'}
 $seen=@{};$issues=[Collections.Generic.List[object]]::new();$i=0
 foreach($line in $lines){
  $i++
  $pair=$line -split "\t",2
  $why=@();$first=0
  $uri=$null
  if(![Uri]::TryCreate($pair[0],[UriKind]::Absolute,[ref]$uri) -or $uri.Scheme -notin 'https','http' -or !$uri.Host -or $uri.UserInfo){$why+='SOURCE_FORMAT'}
  if($pair.Count -ne 2 -or [string]::IsNullOrWhiteSpace($pair[1])){$why+='EMPTY_TEXT'}
  else{
   $text=($pair[1].Normalize().Trim() -replace '\s+',' ')
   $key=Digest ($utf.GetBytes($text))
   if($seen.ContainsKey($key)){$why+='DUPLICATE';$first=$seen[$key]}else{$seen[$key]=$i}
  }
  if($why.Count){$issues.Add([ordered]@{row=$i;flags=$why;first_row=$first})}
 }
 [ordered]@{job=$id;node='QIQI';version='audit-tsv-1';input_SHA256=$hash;rows=$i;unique_texts=$seen.Count;flagged=$issues.Count;issues=$issues.ToArray()} | ConvertTo-Json -Depth 6 -Compress
}

