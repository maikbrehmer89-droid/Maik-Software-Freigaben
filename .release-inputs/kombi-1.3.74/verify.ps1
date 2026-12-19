[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$CandidateExe,
    [Parameter(Mandatory=$true)][string]$BaselineExe,
    [string]$CandidateZip
)
$ErrorActionPreference='Stop'
function CheckHash([string]$path,[string]$expected) {
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $expected) {
        throw "Unexpected file: $([IO.Path]::GetFileName($path))"
    }
}
$oldHash='b88abe7a76d4baffb489b4416f659f34d27702b8a50238a62b67084803454f67'
$newHash='8a74be781d9f5dfaa1ae9637ef14080bc3e49cb94c8d1494621628b90045ba7d'
$zipHash='d0b7921e3a14505f21ff626dceeac6efa4b53ca450e155a79bc1eb93d4a22dd9'
$CandidateExe=(Resolve-Path -LiteralPath $CandidateExe).Path
$BaselineExe=(Resolve-Path -LiteralPath $BaselineExe).Path
CheckHash $CandidateExe $newHash
CheckHash $BaselineExe $oldHash
# Private FunctionsOnly load: does not call the live catalog or updater window.
. (Join-Path $PSScriptRoot 'updater-ref.ps1') -FunctionsOnly
Add-Type -AssemblyName System.Windows.Forms
$root=[IO.Path]::Combine([IO.Path]::GetTempPath(),('Cut174-RollbackQA-'+[guid]::NewGuid().ToString('N')))
[void][IO.Directory]::CreateDirectory($root)
$tokens=[Collections.Generic.List[string]]::new()
$active=[Collections.Generic.List[string]]::new()
$profile=[IO.Path]::Combine($root,'IsolatedProfile')
[void][IO.Directory]::CreateDirectory($profile)
[void][IO.Directory]::CreateDirectory((Join-Path $profile 'Desktop'))
[void][IO.Directory]::CreateDirectory((Join-Path $profile 'Documents'))
$all=@('USERPROFILE','HOME','LOCALAPPDATA','APPDATA','TEMP','TMP','CUT_UPDATE_READY_TOKEN','CUT_UPDATE_TARGET','CUT_UPDATE_VERSION')
$envBefore=@{}
foreach($var in $all) {
    $envBefore[$var]=[Environment]::GetEnvironmentVariable($var,'Process')
    [Environment]::SetEnvironmentVariable($var,$profile,'Process')
}
foreach($var in @('CUT_UPDATE_READY_TOKEN','CUT_UPDATE_TARGET','CUT_UPDATE_VERSION')) {
    [Environment]::SetEnvironmentVariable($var,$null,'Process')
}
function New-TestToken {
    $token=[guid]::NewGuid().ToString('N')
    $tokens.Add($token)
    [void][IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) "CutUpdate-$token"))
    $token
}
function Setup-Copies([string]$case){
    $child=Join-Path $root $case
    [void][IO.Directory]::CreateDirectory($child)
    $target=Join-Path $child 'CADDesigner2D.exe'
    $stage=Join-Path $child 'candidate.exe'
    $backup=Join-Path $child 'backup-13173.exe'
    [IO.File]::Copy($BaselineExe,$target,$false)
    [IO.File]::Copy($CandidateExe,$stage,$false)
    $active.Add($target)
    @{target=$target;stage=$stage;backup=$backup}
}
function Close-TestCopy([string]$target){
    foreach ($proc in @(Find-CutProcesses $target)) {
        if ($proc.Path -eq $target) {
            $proc.Kill()
            if(-not $proc.WaitForExit(10000)){throw 'QA EXE did not exit'}
        }
    }
}
try {
    if($CandidateZip){
        CheckHash $CandidateZip $zipHash
        $rel=@{sha256=$zipHash;exe_sha256=$newHash}
        $expanded=Join-Path $root 'expanded.exe'
        Expand-VerifiedCut $rel $CandidateZip $expanded
        CheckHash $expanded $newHash
        $bad=Join-Path $root 'broken.zip'
        [IO.File]::WriteAllText($bad,'bad zip')
        $entered=$false
        try { Expand-VerifiedCut $rel $bad (Join-Path $root 'should-not-exist.exe'); $entered=$true } catch {}
        if($entered -or (Test-Path -LiteralPath (Join-Path $root 'should-not-exist.exe'))){throw 'Bad ZIP accepted'}
        'PASS exact candidate ZIP and tampered package rejection'
    }
    $first=Setup-Copies 'success'
    Install-CutRelease $first.stage $first.target $first.backup (New-TestToken) '1.3.74' 110
    CheckHash $first.target $newHash
    CheckHash $first.backup $oldHash
    'PASS Windows update copy 1.3.73 to 1.3.74 and exact original backup'
    Close-TestCopy $first.target
    Restore-CutBackup $first.backup $first.target
    CheckHash $first.target $oldHash
    'PASS explicit Windows restore to exact 1.3.73 bytes'
    $second=Setup-Copies 'recovery'
    # Deliberately wrong readiness version on this isolated QA copy.
    $rolled=$false
    try { Install-CutRelease $second.stage $second.target $second.backup (New-TestToken) '99.99.99' 25 }
    catch {
        if(-not $_.Exception.Message.StartsWith('Die vorherige Version wurde wiederhergestellt')) { throw }
        $rolled=$true
    }
    if(-not $rolled){throw 'Expected automatic rollback was not observed'}
    CheckHash $second.target $oldHash
    CheckHash $second.backup $oldHash
    'PASS automatic Windows rollback on invalid registration; original SHA restored'
} finally {
    foreach($target in $active){try{Close-TestCopy $target}catch{}}
    foreach($var in $all){[Environment]::SetEnvironmentVariable($var,$envBefore[$var],'Process')}
    # Temp folder is dedicated to this test. Never remove the supplied inputs.
    if([IO.Directory]::Exists($root)){try{[IO.Directory]::Delete($root,$true)}catch{}}
}
