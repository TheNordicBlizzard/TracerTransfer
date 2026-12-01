param([string]$BaseDirectory='C:\ProgramData\TracerTransfer-Delivery',[switch]$ValidateOnly)
$ErrorActionPreference='Stop'
$id='TracerTransferDelivery'
$p=[IO.Path]::GetFullPath($BaseDirectory)
while($p){if(Test-Path -LiteralPath $p){if((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Links/junctions forbidden'}};$p=[IO.Path]::GetDirectoryName($p)}
$wrapper="$BaseDirectory\$id.exe"
if((Get-FileHash $wrapper -Algorithm SHA256).Hash -ne '923111C7142B3DC783A3C722B19B8A21BCB78222D7A136AC33F0CA8A29F4CB66'){throw 'WinSW pinned hash mismatch'}
$service=Get-CimInstance Win32_Service -Filter "Name='$id'"
if($service -and ![String]::Equals([IO.Path]::GetFullPath($service.PathName.Trim('"')),[IO.Path]::GetFullPath($wrapper),[StringComparison]::OrdinalIgnoreCase)){throw 'Service path mismatch'}
$state=Get-Content "$BaseDirectory\install-state.json" -Raw | ConvertFrom-Json
if($state.ServiceSid -notmatch '^S-1-5-80-(\d+-){4}\d+$'){throw 'Invalid recorded service SID'}
$p=[IO.Path]::GetFullPath($state.OutputDirectory)
while($p){if(Test-Path -LiteralPath $p){if((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Output links/junctions forbidden'}};$p=[IO.Path]::GetDirectoryName($p)}
if($ValidateOnly){Write-Output 'PASS: uninstall validated without changes; data/output will be preserved';exit 0}
if(!([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Administrator token required'}
$taskName=$id+'-AutoUpdate'
$applyLock=$null
if(Test-Path -LiteralPath "$BaseDirectory\updater\apply.lock"){
    $applyLock=[IO.File]::Open("$BaseDirectory\updater\apply.lock",'Open','ReadWrite','None')
}
try{
$task=Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue
if($task){
    $expected=Join-Path ([IO.Path]::GetFullPath($BaseDirectory)) 'bin\TracerEntregador.exe'
    if(@($task.Actions).Count -ne 1 -or $task.Actions.Execute -ne $expected -or $task.Actions.Arguments -cne ('--update --base-directory "'+[IO.Path]::GetFullPath($BaseDirectory).TrimEnd('\')+'"')){throw 'Unexpected updater task; inspect manually'}
    if($task.State -eq 'Running'){throw 'Update task active; wait for completion before uninstall'}
    Unregister-ScheduledTask -TaskName $taskName -TaskPath '\' -Confirm:$false
    if(Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue){throw 'Update task removal failed'}
}
if($service){
    if($service.State -ne 'Stopped'){Stop-Service $id}
    (Get-Service $id).WaitForStatus('Stopped',[TimeSpan]::FromSeconds(60))
    & $wrapper uninstall
    if($LASTEXITCODE -ne 0){throw 'WinSW uninstall failed'}
}
if(Get-Service $id -ErrorAction SilentlyContinue){throw 'Service still registered'}
# Known files only, then the empty folder: an elevated recursive delete could follow a planted junction.
function RemoveStatusFolder([string]$Path){
    if(!(Test-Path -LiteralPath $Path)){return}
    if((Get-Item -LiteralPath $Path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Status folder link forbidden'}
    if((Get-Acl -LiteralPath $Path).GetOwner([Security.Principal.SecurityIdentifier]).Value -notin @('S-1-5-18','S-1-5-32-544')){throw 'Status folder has an untrusted owner; inspect it manually'}
    Get-ChildItem -LiteralPath $Path -Force -File | Where-Object {$_.Name -eq 'status.json' -or $_.Name -like 'status-*.tmp'} | ForEach-Object {[IO.File]::Delete($_.FullName)}
    [IO.Directory]::Delete($Path)
}
# Startup notice (Enable-Notice.ps1): close it and remove its logon entry and public status.
$noticeExe=Join-Path ([IO.Path]::GetFullPath($BaseDirectory)) 'bin\TracerEntregador.exe'
Get-CimInstance Win32_Process -Filter "Name='TracerEntregador.exe'" | Where-Object {$_.ExecutablePath -eq $noticeExe -and $_.CommandLine -match '(^|\s)--notice(\s|$)'} | ForEach-Object {Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue}
Remove-ItemProperty -Path 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run' -Name 'TracerTransferDeliveryNotice' -ErrorAction SilentlyContinue
$noticeStatus=[IO.Path]::GetFullPath($BaseDirectory).TrimEnd('\')+'\public'
RemoveStatusFolder $noticeStatus
# Remove only our SID; do not restore an old full ACL over later admin changes.
$acl=Get-Acl -LiteralPath $state.OutputDirectory
foreach($rule in @($acl.Access)){
    if(!$rule.IsInherited -and $rule.AccessControlType -eq 'Allow' -and $rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -eq $state.ServiceSid){
        $acl.RemoveAccessRuleSpecific($rule)
    }
}
Set-Acl -LiteralPath $state.OutputDirectory -AclObject $acl
$remaining=@((Get-Acl -LiteralPath $state.OutputDirectory).Access|Where-Object {!$_.IsInherited -and $_.AccessControlType -eq 'Allow' -and $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -eq $state.ServiceSid})
if($remaining.Count){throw 'Service removed but output SID cleanup needs inspection'}
Write-Output 'PASS: service removed. Output, original files, DPAPI identity and journal preserved; revoke device centrally if retiring. No data purge performed.'
}finally{if($applyLock){$applyLock.Dispose()}}
