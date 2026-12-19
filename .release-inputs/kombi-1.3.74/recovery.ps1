[CmdletBinding()]
param([string]$Out)
$ErrorActionPreference='Stop'
$src=Join-Path $PSScriptRoot 'Restore.cs'
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$dir=Join-Path $Out 'Rueckkehr'
[void](New-Item -ItemType Directory -Path $dir)
$exe=Join-Path $dir 'Kombi_174_Rueckkehr_zu_173.exe'
& $csc /nologo /target:winexe /platform:x64 /r:System.Windows.Forms.dll "/out:$exe" $src
if ($LASTEXITCODE -ne 0) { throw 'Recovery compile failed' }
$tmp=Join-Path $Out 'RecoveryTest'
[void](New-Item -ItemType Directory -Path $tmp)
$back=Join-Path $tmp 'CAD-Update-Backups'
[void](New-Item -ItemType Directory -Path $back)
$target=Join-Path $tmp 'CADDesigner2D.exe'
Copy-Item (Join-Path $Out 'candidate.exe') $target
Copy-Item (Join-Path $Out 'baseline.exe') (Join-Path $back 'CutDesigner-1.3.73-0123456789abcdef0123456789abcdef.exe')
$job=Join-Path $tmp 'unchanged-order.txt'; Set-Content -LiteralPath $job -Value 'not touched'
$jobHash=(Get-FileHash -LiteralPath $job).Hash
$p=Start-Process -FilePath $exe -Wait -PassThru -ArgumentList @('--test-restore',('"{0}"' -f $target))
if ($p.ExitCode -ne 0) { throw 'Recovery GUI helper failed its copy test' }
if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath (Join-Path $Out 'baseline.exe')).Hash) { throw 'Restored bytes differ' }
if ((Get-FileHash -LiteralPath $job).Hash -ne $jobHash) { throw 'Unexpected modification' }
'1. CAD Designer schließen. 2. ZIP entpacken und Kombi_174_Rueckkehr_zu_173.exe öffnen. 3. Die installierte CADDesigner2D.exe auswählen. Die Sicherung aus dem normalen Update auf 1.3.74 wird verwendet. Zeichnungen und Aufträge bleiben unverändert.' | Set-Content -Encoding UTF8 (Join-Path $dir 'BITTE ZUERST LESEN.txt')
Compress-Archive -Path "$dir\*" -DestinationPath (Join-Path $Out 'Kombi_1.3.74_Rueckkehr.zip')
'PASS exact Windows recovery utility, backup preservation and unrelated file untouched'
