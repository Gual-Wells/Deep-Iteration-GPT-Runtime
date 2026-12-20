#requires -Version 7.2
[CmdletBinding()]
param(
 [string]$BindingPath,
 [ValidateSet('gpt-5.4-nano','gpt-5.4-mini','gpt-6.3-astra')][string]$Model='gpt-5.4-mini',
 [ValidateRange(16,65536)][int]$MaxOutput=2048,
 [ValidateSet('none','low','medium','high','xhigh')][string]$Effort,
 [ValidateRange(0.000001,100)][decimal]$MaxUsd=0.25,
 [switch]$Estimate, [switch]$Usage,
 [Parameter(ValueFromPipeline)][string]$Text
)
begin { $buffer=[Text.StringBuilder]::new() }
process { [void]$buffer.AppendLine($Text) }
end {
 $ErrorActionPreference='Stop'
 if($Usage -and $Estimate){throw 'Select one mode'}
 function Assert-PrivatePath([string]$path) {
    if($path -notmatch '^D:\\' -or $path.Substring(3) -match '[:/]' -or $path -cne [IO.Path]::GetFullPath($path)){
        throw 'Use a trusted absolute path on the local D drive'
    }
    $here='D:\'
    foreach($part in $path.Substring(3).Split('\')) {
        if(!$part -or $part -match '[. ]$'){throw 'Invalid path'}
        $here=[IO.Path]::Combine($here,$part)
        if ([IO.File]::GetAttributes($here) -band [IO.FileAttributes]::ReparsePoint){throw 'Reparse point blocked'}
    }
    if(![IO.File]::Exists($here)){throw 'Expected a regular file'}
 }
 if(!$Estimate){
    if(!$BindingPath){throw 'Provide a private binding or use -Estimate'}
    Assert-PrivatePath $BindingPath
    $binding=[IO.File]::ReadAllText($BindingPath) | ConvertFrom-Json
    $ledger=$binding.ledger
    Assert-PrivatePath $ledger
    if($ledger -notmatch '\.jsonl$' -or $ledger -in $BindingPath,$binding.file){throw 'Invalid usage ledger'}
 }
 if($Usage){
    $last=@{}
    foreach($line in [IO.File]::ReadLines($ledger)){ $row=$line|ConvertFrom-Json; $last[$row.id]=$row }
    $total=0.0; $unknown=0; $done=0
    foreach($row in $last.Values){if($null -eq $row.estimated_usd){$unknown++}else{$total+=$row.estimated_usd}; if($row.status -eq 'completed'){$done++}}
    [ordered]@{attempts=$last.Count; completed=$done;unknown_cost=$unknown; estimated_usd=[math]::Round($total,9)}|ConvertTo-Json -Compress
    return
 }
 $promptText=$buffer.ToString().Trim()
 if(!$promptText -or $promptText -match 'sk-[\w-]{24,}'){throw 'Empty prompt or possible secret'}
 $ri,$rc,$ro=@{'gpt-5.4-nano'=@(0.20,0.02,1.25);'gpt-5.4-mini'=@(0.75,0.075,4.50);'gpt-6.3-astra'=@(8,0.40,40)}[$Model]
 $bound=[Text.Encoding]::UTF8.GetByteCount($promptText)+512
 if($bound+$MaxOutput -gt 250000){throw 'Split the input'}
 if($Effort -eq 'none' -and $Model -eq 'gpt-6.3-astra'){throw 'Select low or higher'}
 $cap=($bound*$ri+$MaxOutput*$ro)/1e6
 if($Estimate -or $cap -gt $MaxUsd){
    @{model=$Model;conservative_usd=$cap;limit=$MaxUsd}|ConvertTo-Json -Compress
    if($cap -gt $MaxUsd){throw 'Local request budget exceeded'}
    return
 }
 $org=$binding.org
 $project=$binding.project
 $file=$binding.file
 if($org -cnotmatch '^org-[a-zA-Z0-9_-]+$' -or $project -cnotmatch '^proj_[a-zA-Z0-9_-]+$'){throw 'Invalid API project binding'}
 Assert-PrivatePath $file
 $key=[regex]::Match([IO.File]::ReadAllText($file),'(?m)^\s*OPENAI_API_KEY\s*=\s*["'']?(sk-proj-[a-zA-Z0-9_-]{32,})').Groups[1].Value
 if(!$key){throw 'No existing project key'}
 $data=@{model=$Model;input=$promptText;max_output_tokens=$MaxOutput;store=$false;stream=$true;service_tier='default'}
 if($Effort){$data.reasoning=@{effort=$Effort}}
 $record=[ordered]@{id=[guid]::NewGuid().ToString('N');model=$Model;reserved_usd=$cap;status='pending'}
 function Write-UsageEntry {
    $record.utc=[datetime]::UtcNow.ToString('o')
    [IO.File]::AppendAllText($ledger,($record|ConvertTo-Json -Compress)+[Environment]::NewLine)
 }
 $handler=[Net.Http.HttpClientHandler]::new()
 $handler.AllowAutoRedirect=$false
 $client=[Net.Http.HttpClient]::new($handler)
 $client.Timeout=[TimeSpan]::FromSeconds(180)
 $req=[Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::Post,'https://api.openai.com/v1/responses')
 $req.Headers.Authorization=[Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer',$key)
 $req.Headers.Add('OpenAI-Organization',$org)
 $req.Headers.Add('OpenAI-Project',$project)
 $req.Headers.UserAgent.ParseAdd('OpenAI-Delegate/1.0')
 $req.Content=[Net.Http.StringContent]::new(($data|ConvertTo-Json -Compress),[Text.Encoding]::UTF8,'application/json')
 $key=$null
 Write-UsageEntry
 $record.status='unknown'
 $res=$null; $sr=$null
 try {
    $res=$client.SendAsync($req,[Net.Http.HttpCompletionOption]::ResponseHeadersRead).GetAwaiter().GetResult()
    $record.http=[int]$res.StatusCode
    if(!$res.IsSuccessStatusCode){
        $record.status='http_error'
        $msg=$res.Content.ReadAsStringAsync().GetAwaiter().GetResult() | ConvertFrom-Json -ErrorAction Ignore
        foreach($prop in 'code','type','param'){if($msg.error.$prop -cmatch '^[a-z0-9_.]{1,64}$'){ $record[$prop]=$msg.error.$prop }}
    } else {
        if($project -cnotin $res.Headers.GetValues('openai-project')){throw 'Project mismatch'}
        $sr=[IO.StreamReader]::new($res.Content.ReadAsStream(),[Text.Encoding]::UTF8)
        while($null -ne ($line=$sr.ReadLineAsync().WaitAsync([TimeSpan]::FromSeconds(180)).GetAwaiter().GetResult())){
            if(!$line.StartsWith('data: ')){continue}
            if($line -eq 'data: [DONE]'){break}
            $ev=$line.Substring(6)|ConvertFrom-Json -Depth 80
            if($ev.type -in 'response.output_text.delta','response.refusal.delta'){[Console]::Out.Write([string]$ev.delta);[Console]::Out.Flush()}
            if($ev.type -in 'response.completed','response.incomplete','response.failed'){
                $u=$ev.response.usage
                if($u){
                   $record.input_tokens=$u.input_tokens
                   $record.output_tokens=$u.output_tokens
                   $record.cached_tokens=$u.input_tokens_details.cached_tokens
                   $record.estimated_usd=[math]::Round((($u.input_tokens-$record.cached_tokens)*$ri+$record.cached_tokens*$rc+$u.output_tokens*$ro)/1e6,9)
                   $record.status=$ev.response.status
                }
                break
            }
        }
    }
 } catch {
    $record.error=$_.Exception.GetBaseException().GetType().Name
    $record.line=$_.InvocationInfo.ScriptLineNumber
 } finally {
    if($sr){$sr.Dispose()};if($res){$res.Dispose()};$req.Dispose();$client.Dispose()
    Write-UsageEntry
    [Console]::Out.WriteLine()
    [Console]::Error.WriteLine(($record|ConvertTo-Json -Compress))
 }
 if($record.status -ne 'completed'){throw 'Incomplete API request. Check sanitized status above.'}
}
