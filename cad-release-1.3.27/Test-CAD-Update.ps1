param([Parameter(Mandatory=$true)][string]$Candidate,[Parameter(Mandatory=$true)][string]$Digest,[Parameter(Mandatory=$true)][string]$EmbeddedDigest)
$ErrorActionPreference='Stop'
$root=Join-Path $env:RUNNER_TEMP ('cad-1326-' + [guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory $root
$target=Join-Path $root 'CADDesigner2D.exe'
$oldZip=Join-Path $root 'previous.zip'
$staged=Join-Path $root 'CADDesigner2D.exe.new'
$backup=Join-Path $root 'previous.exe'
$catalogUrl='https://raw.githubusercontent.com/maikbrehmer89-droid/Maik-Software-Freigaben/main/cad-designer-2d.json'
$releaseBase='https://github.com/maikbrehmer89-droid/Maik-Software-Freigaben/releases/download'
$prev="$releaseBase/cad-designer-2d-v1.3.26/CAD_Designer_2D_V1_3_26_Update.zip"
Invoke-WebRequest -UseBasicParsing $prev -OutFile $oldZip
if((Get-FileHash $oldZip).Hash -ne '5c61125d762b64cd001f0b86380d11349f7014ad33aabaea79fd52a2db47353c'){throw 'Previous public ZIP mismatch'}
Expand-Archive $oldZip $root
$oldHash=(Get-FileHash $target).Hash
Set-Content (Join-Path $root 'settings.ini') 'settings to preserve'
Set-Content (Join-Path $root 'drawing.dxf') 'drawing to preserve'
$old=Start-Process $target -PassThru -WorkingDirectory $root
$new=$null
$oldHelper=Join-Path $root 'CAD-Update-Backups/CADUpdate-1.3.26.ps1'
try {
 for($i=0;$i -lt 100 -and !(Test-Path $oldHelper);$i++){Start-Sleep -Milliseconds 200}
 if(!(Test-Path $oldHelper)){throw 'Original updater not extracted on startup'}
 $old.Refresh()
 if($old.HasExited -or $old.MainWindowTitle -notlike '*1.3.26*'){throw 'Original executable did not start'}
 $null=$old.CloseMainWindow()
 if(!$old.WaitForExit(10000)){throw 'Original program could not close'}
 . $oldHelper -FunctionsOnly
 $catalog=Invoke-RestMethod -UseBasicParsing $catalogUrl
 $catalog.releases += [pscustomobject]@{
  app_id='cad-designer-2d'; plattformen=@('windows-x64'); freigabe='freigegeben'; format='zip'
  version='1.3.27'; sha256=$Digest; installation_getestet=$true
  download_url="$releaseBase/cad-designer-2d-v1.3.27/CAD_Designer_2D_V1_3_27_Update.zip"
 }
 $release=Find-CadRelease $catalog ([version]'1.3.26')
 if($release.version -ne '1.3.27' -or (Find-CadRelease $catalog ([version]'1.3.27'))){throw 'Original updater does not offer exactly the newer candidate'}
 $badZip=Join-Path $root 'invalid.zip'
 Set-Content $badZip 'invalid download'
 $badDetected=$false
 try { Get-VerifiedCadBinary $release $badZip $staged } catch { $badDetected=($_.Exception.Message -like '*Prüfsumme*') }
 if(!$badDetected -or (Test-Path $staged)){throw 'Corrupt payload not rejected'}
 Get-VerifiedCadBinary $release $Candidate $staged
 $newHash=(Get-FileHash $staged).Hash
 $new=Install-CadBinary $staged $target $backup
 $new.Refresh()
 if($new.MainWindowTitle -notlike '*1.3.27*'){throw 'Candidate version did not start'}
 if((Get-FileHash $target).Hash -ne $newHash -or (Get-FileHash $backup).Hash -ne $oldHash){throw 'Replacement or backup mismatch'}
 $newHelper=Join-Path $root 'CAD-Update-Backups/CADUpdate-1.3.27.ps1'
 for($i=0;$i -lt 70 -and !(Test-Path $newHelper);$i++){Start-Sleep -Milliseconds 200}
 if((Get-FileHash $newHelper).Hash -ne $EmbeddedDigest){throw 'Embedded updater hash mismatch'}
 $tokens=$null;$errors=$null
 $null=[System.Management.Automation.Language.Parser]::ParseFile($newHelper,[ref]$tokens,[ref]$errors)
 if($errors.Count){throw 'Embedded updater is not valid Windows PowerShell'}
 . $newHelper -FunctionsOnly
 if($exe -ne $target){throw 'New updater resolves wrong installation path'}
 Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;
public static class CadUi {
 [StructLayout(LayoutKind.Sequential)] public struct Rect { public int L,T,R,B; }
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h,int cmd);
 [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h,int x,int y,int w,int z,bool update);
 [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h,out Rect r);
 [DllImport("user32.dll")] public static extern IntPtr GetDlgItem(IntPtr h,int id);
 [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,uint msg,IntPtr wp,IntPtr lp);
 [DllImport("user32.dll",CharSet=CharSet.Unicode,EntryPoint="SendMessageW")] public static extern IntPtr SendText(IntPtr h,uint msg,IntPtr wp,string data);
 [DllImport("user32.dll",CharSet=CharSet.Unicode,EntryPoint="SendMessageW")] public static extern IntPtr ReadText(IntPtr h,uint msg,IntPtr wp,StringBuilder data);
}
'@
 $h=$new.MainWindowHandle
 $null=[CadUi]::ShowWindow($h,9)
 $null=[CadUi]::MoveWindow($h,15,15,1470,900,$true)
 Start-Sleep -Milliseconds 450
 $r=New-Object 'CadUi+Rect';$null=[CadUi]::GetClientRect($h,[ref]$r)
 if($r.R -lt 865 -or $r.B -lt 500){throw 'Smoke window not large enough'}
 $start=178+24*$(if($r.R -lt 1100){22}else{30})
 $freeX=$start+48
 $angleX=$start+$(if($start+198 -le $r.R-4){148}else{121})
 $cx=($r.R-1)/2;$cy=($r.B+131)/2
 function Mouse([int]$msg,[int]$x,[int]$y,[int]$buttons=0) {
  if(![CadUi]::PostMessage($h,$msg,[IntPtr]$buttons,[IntPtr](($y -shl 16) -bor ($x -band 65535)))){throw 'Mouse post failed'}
 }
 function Click([int]$x,[int]$y) { Mouse 513 $x $y 1;Mouse 514 $x $y;Start-Sleep -Milliseconds 110 }
 function InputField([int]$id,[string]$v) {
  $hw=[CadUi]::GetDlgItem($h,$id);if($hw -eq [IntPtr]::Zero){throw "Field missing: $id"}
  $null=[CadUi]::SendText($hw,12,[IntPtr]::Zero,$v)
 }
 function ReadField([int]$id) {
  $hw=[CadUi]::GetDlgItem($h,$id);if($hw -eq [IntPtr]::Zero){throw "Field missing: $id"}
  $b=New-Object System.Text.StringBuilder 80
  $null=[CadUi]::ReadText($hw,13,[IntPtr]80,$b)
  $b.ToString().Replace(',','.')
 }
 function Key([int]$id,[int]$code) {
  $hw=[CadUi]::GetDlgItem($h,$id);if($hw -eq [IntPtr]::Zero){throw "Key field missing: $id"}
  $null=[CadUi]::PostMessage($hw,256,[IntPtr]$code,[IntPtr]::Zero)
  Start-Sleep -Milliseconds 140
 }
 function MakeLine([int]$x,[int]$y,[int]$length,[int]$angle) {
  Click $freeX 103
  Mouse 513 180 400 1;Mouse 512 271 401 1;Mouse 514 280 401
  Start-Sleep -Milliseconds 180
  if([double](ReadField 101) -lt 50){throw 'Freehand line not recognized'}
  InputField 101 $length;InputField 102 $angle;InputField 103 $x;InputField 104 $y
  Key 101 13
  if([math]::Abs([double](ReadField 101)-$length) -gt .011){throw 'Freehand line dimension did not commit'}
 }
 MakeLine 0 0 120 0
 MakeLine 0 0 100 90
 MakeLine 0 100 120 0
 MakeLine 120 100 100 -90
 Click $angleX 103
 Click ($cx+60) $cy
 Click $cx ($cy-50)
 if([math]::Abs([double](ReadField 1860)-90) -gt .03){throw 'First angle was not 90 degrees'}
 InputField 1860 '145';Key 1860 13
 if([CadUi]::GetDlgItem($h,1860) -ne [IntPtr]::Zero){throw 'Angle editor did not commit'}
 Click $angleX 103; Click ($cx+60) $cy; Click ($cx-41) ($cy-29)
 if([math]::Abs([double](ReadField 1860)-145) -gt .03){throw 'The revised lines do not form 145 degrees'}
 Key 1860 27
 if([CadUi]::GetDlgItem($h,1860) -ne [IntPtr]::Zero){throw 'Angle editor did not cancel'}
 Click $freeX 103
 $ax=285;$ay=430;$radius=55
 Mouse 513 ($ax+$radius) $ay 1
 for($i=1;$i -lt 24;$i++){
  $a=$i*[math]::PI/24
  Mouse 512 ($ax+$radius*[math]::Cos($a)) ($ay-$radius*[math]::Sin($a)) 1
 }
 Mouse 514 ($ax-$radius) $ay
 Start-Sleep -Milliseconds 200
 if([math]::Abs([double](ReadField 102)-180) -gt .1){throw 'Semicircle not recognized'}
 InputField 101 '25';InputField 103 '-280';InputField 104 '120';Key 101 13
 if([math]::Abs([double](ReadField 101)-25) -gt .02){throw 'Semicircle radius did not commit'}
 # Independent line below the existing drawing. Integer pointer deltas are millimetres at zoom 1.
 MakeLine 160 (-140) 100 0
 Click (8+$(if($r.R -lt 1100){22}else{30})+10) 103
 $gx=[int]($cx+160); $gy=[int]($cy+140)
 function Drag([int]$x,[int]$y,[int]$u,[int]$v) {
   Mouse 513 $x $y 1;Mouse 512 $u $v 1;Mouse 514 $u $v
   Start-Sleep -Milliseconds 140
 }
 function AssertLine([double]$len,[double]$x,[double]$y) {
   foreach($p in @(@(101,$len),@(103,$x),@(104,$y))){
     $actual=[double](ReadField $p[0])
     if([math]::Abs($actual-$p[1]) -gt .011){throw "Wrong line value $($p[0]): $actual, expected $($p[1])"}
   }
 }
 Drag ($gx+100) $gy ($gx+120) ($gy+50)
 AssertLine 130 160 (-140)
 Click 730 71
 Click ($gx+50) $gy
 AssertLine 100 160 (-140)
 Drag $gx $gy ($gx+20) ($gy-60)
 AssertLine 100 180 (-80)
 Mouse 513 ($gx+20) ($gy-60) 1
 Mouse 512 ($gx+30) ($gy-30) 1
 $null=[CadUi]::PostMessage($h,256,[IntPtr]27,[IntPtr]::Zero)
 Mouse 514 ($gx+30) ($gy-30)
 Start-Sleep -Milliseconds 140
 AssertLine 100 180 (-80)
 Drag ($gx+60) ($gy-30) ($gx+90) ($gy-20)
 AssertLine 100 210 (-90)
 $null=$new.CloseMainWindow()
 if(!$new.WaitForExit(10000)){throw 'Candidate did not close normally'}
 Set-Content $staged 'intentionally not an executable'
 $rollback=Join-Path $root 'rollback.exe'
 $failed=$false
 try { $unexpected=Install-CadBinary $staged $target $rollback }
 catch { $failed=($_.Exception.Message -like '*vorherige Version*') }
 if(!$failed -or (Get-FileHash $target).Hash -ne $newHash){throw 'Rollback did not restore expected executable'}
 if((Get-Content (Join-Path $root 'settings.ini')) -ne 'settings to preserve' -or
    (Get-Content (Join-Path $root 'drawing.dxf')) -ne 'drawing to preserve'){throw 'Data files changed'}
 Write-Host 'PASS: original catalog updater, hash rejection, update, startup, four freehand lines, 90 to 145 degrees, Esc, radius 25 semicircle, endpoint 1/2, stable anchor, body drag, Esc, undo, rollback, data.'
} finally {
 foreach($p in @($old,$new,$unexpected)){if($p -and !$p.HasExited){$p.Kill();$p.WaitForExit()}}
 Get-Process CADDesigner2D -ErrorAction SilentlyContinue | Where-Object Path -eq $target | Stop-Process -Force
}
