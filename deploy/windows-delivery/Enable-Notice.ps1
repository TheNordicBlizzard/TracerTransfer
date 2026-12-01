param([string]$BaseDirectory='C:\ProgramData\TracerTransfer-Delivery',[switch]$ValidateOnly,[switch]$Remove)
# One-time, opt-in: lets the logged-on user see the startup notice of the delivery service.
# Grants Users read/execute on bin only; data, journal and identity stay private.
$ErrorActionPreference='Stop'
$id='TracerTransferDelivery'
$runKey='HKLM:\Software\Microsoft\Windows\CurrentVersion\Run'
$runName='TracerTransferDeliveryNotice'
function RealPath([string]$Path){
    $p=[IO.Path]::GetFullPath($Path)
    while($p){if(Test-Path -LiteralPath $p){if((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Links/junctions forbidden'}};$p=[IO.Path]::GetDirectoryName($p)}
}
RealPath $BaseDirectory
$wrapper="$BaseDirectory\$id.exe"
if((Get-FileHash $wrapper -Algorithm SHA256).Hash -ne '923111C7142B3DC783A3C722B19B8A21BCB78222D7A136AC33F0CA8A29F4CB66'){throw 'WinSW pinned hash mismatch'}
$b=[IO.Path]::GetFullPath($BaseDirectory).TrimEnd('\')
# Inside the protected base: ordinary users cannot create, swap or link this folder.
$status="$b\public"
$bin="$b\bin"
$exe="$bin\TracerEntregador.exe"
# conhost --headless: the executable is a console program and must not flash a window.
$command='"'+$env:WINDIR+'\System32\conhost.exe" --headless "'+$exe+'" --notice --data-dir "'+$b+'\data"'
$service=Get-CimInstance Win32_Service -Filter "Name='$id'"
if(!$service -or ![String]::Equals([IO.Path]::GetFullPath($service.PathName.Trim('"')),[IO.Path]::GetFullPath($wrapper),[StringComparison]::OrdinalIgnoreCase)){throw 'Service identity/path mismatch'}
$state=Get-Content "$b\install-state.json" -Raw | ConvertFrom-Json
if($state.ServiceSid -notmatch '^S-1-5-80-(\d+-){4}\d+$'){throw 'Invalid recorded service SID'}
RealPath $exe
RealPath $status
if(!(Test-Path -LiteralPath $exe -PathType Leaf)){throw 'Installed delivery executable missing'}
$trusted=@('S-1-5-18','S-1-5-32-544')
if(Test-Path -LiteralPath $status){
    # Never adopt a folder that was not created by an administrator.
    if((Get-Acl -LiteralPath $status).GetOwner([Security.Principal.SecurityIdentifier]).Value -notin $trusted){throw 'Existing status folder has an untrusted owner; inspect it manually'}
}
if($ValidateOnly){Write-Output 'PASS: notice setup validated without changes';exit 0}
if(!([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Administrator token required'}
function Invoke-Icacls([string[]]$Arguments){
    & "$env:WINDIR\System32\icacls.exe" @Arguments | Out-Null
    if($LASTEXITCODE -ne 0){throw 'icacls failed'}
}
# Known files only, then the empty folder: an elevated recursive delete could follow a planted junction.
function RemoveStatusFolder([string]$Path){
    if(!(Test-Path -LiteralPath $Path)){return}
    if((Get-Item -LiteralPath $Path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Status folder link forbidden'}
    if((Get-Acl -LiteralPath $Path).GetOwner([Security.Principal.SecurityIdentifier]).Value -notin @('S-1-5-18','S-1-5-32-544')){throw 'Status folder has an untrusted owner; inspect it manually'}
    Get-ChildItem -LiteralPath $Path -Force -File | Where-Object {$_.Name -eq 'status.json' -or $_.Name -like 'status-*.tmp'} | ForEach-Object {[IO.File]::Delete($_.FullName)}
    [IO.Directory]::Delete($Path)
}
if($Remove){
    Remove-ItemProperty -Path $runKey -Name $runName -ErrorAction SilentlyContinue
    Get-CimInstance Win32_Process -Filter "Name='TracerEntregador.exe'" | Where-Object {$_.ExecutablePath -eq $exe -and $_.CommandLine -match '(^|\s)--notice(\s|$)'} | ForEach-Object {Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue}
    Invoke-Icacls @($bin,'/remove:g','*S-1-5-32-545')
    RemoveStatusFolder $status
    Write-Output 'PASS: startup notice removed; service, data and journal untouched'
    exit 0
}
if(!(Test-Path -LiteralPath $status)){New-Item -ItemType Directory -Path $status | Out-Null}
$acl=New-Object Security.AccessControl.DirectorySecurity
$acl.SetAccessRuleProtection($true,$false)
$acl.SetOwner((New-Object Security.Principal.SecurityIdentifier('S-1-5-32-544')))
$grants=@(@('S-1-5-18','FullControl'),@('S-1-5-32-544','FullControl'),@($state.ServiceSid,'Modify'),@('S-1-5-32-545','ReadAndExecute'))
foreach($grant in $grants){
    $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule((New-Object Security.Principal.SecurityIdentifier($grant[0])),$grant[1],'ContainerInherit,ObjectInherit','None','Allow')))
}
Set-Acl -LiteralPath $status -AclObject $acl
# Anything planted before the ACL was applied would stay writable by whoever created it.
foreach($child in Get-ChildItem -LiteralPath $status -Force){
    $owner=(Get-Acl -LiteralPath $child.FullName).GetOwner([Security.Principal.SecurityIdentifier]).Value
    if($child.PSIsContainer -or $owner -notin ($trusted+'S-1-5-19')){throw 'Unexpected content in status folder; inspect it manually'}
}
# Inheritable on the folder: an update moves a new file into bin, which must keep this access.
Invoke-Icacls @($bin,'/grant','*S-1-5-32-545:(OI)(CI)RX')
New-ItemProperty -Path $runKey -Name $runName -Value $command -PropertyType String -Force | Out-Null
# Read back before claiming success.
if((Get-ItemProperty -Path $runKey -Name $runName).$runName -cne $command){throw 'Startup entry verification failed'}
$readback=Get-Acl -LiteralPath $status
if(!$readback.AreAccessRulesProtected -or $readback.GetOwner([Security.Principal.SecurityIdentifier]).Value -notin $trusted){throw 'Status folder verification failed'}
foreach($path in @($status,$bin,$exe)){
    foreach($rule in (Get-Acl -LiteralPath $path).Access){
        $sid=$rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        $writes=[Security.AccessControl.FileSystemRights]'Write,Delete,DeleteSubdirectoriesAndFiles,ChangePermissions,TakeOwnership'
        if($sid -eq 'S-1-5-32-545' -and $rule.AccessControlType -eq 'Allow' -and ($rule.FileSystemRights -band $writes)){throw 'Users must not have write access'}
    }
}
Write-Output 'PASS: startup notice enabled for the next logon; status appears after the next delivery cycle'
