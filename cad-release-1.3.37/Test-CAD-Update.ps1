param([Parameter(Mandatory=$true)][string]$Candidate,[Parameter(Mandatory=$true)][string]$Digest,[Parameter(Mandatory=$true)][string]$EmbeddedDigest)
$ErrorActionPreference='Stop'
$root=Join-Path $env:RUNNER_TEMP ('cad-1333-' + [guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory $root
$target=Join-Path $root 'CADDesigner2D.exe'
$oldZip=Join-Path $root 'previous.zip'
$staged=Join-Path $root 'CADDesigner2D.exe.new'
$backup=Join-Path $root 'previous.exe'
$catalogUrl='https://raw.githubusercontent.com/maikbrehmer89-droid/Maik-Software-Freigaben/main/cad-designer-2d.json'
$releaseBase='https://github.com/maikbrehmer89-droid/Maik-Software-Freigaben/releases/download'
$prev="$releaseBase/cad-designer-2d-v1.3.36/CAD_Designer_2D_V1_3_36_Update.zip"
Invoke-WebRequest -UseBasicParsing $prev -OutFile $oldZip
if((Get-FileHash $oldZip).Hash -ne '3013499739674e304cf53cdaedc8f22cad78ab60d829529bcf34ef921202b6e2'){throw 'Previous public ZIP mismatch'}
Expand-Archive $oldZip $root
$oldHash=(Get-FileHash $target).Hash
Set-Content (Join-Path $root 'settings.ini') 'settings to preserve'
Set-Content (Join-Path $root 'drawing.dxf') 'drawing to preserve'
$old=Start-Process $target -PassThru -WorkingDirectory $root
$new=$null
$oldHelper=Join-Path $root 'CAD-Update-Backups/CADUpdate-1.3.36.ps1'
try {
 for($i=0;$i -lt 100 -and !(Test-Path $oldHelper);$i++){Start-Sleep -Milliseconds 200}
 if(!(Test-Path $oldHelper)){throw 'Original updater not extracted on startup'}
 $old.Refresh()
 if($old.HasExited -or $old.MainWindowTitle -notlike '*1.3.36*'){throw 'Original executable did not start'}
 $null=$old.CloseMainWindow()
 if(!$old.WaitForExit(10000)){throw 'Original program could not close'}
 . $oldHelper -FunctionsOnly
 $catalog=Invoke-RestMethod -UseBasicParsing $catalogUrl
 $catalog.releases += [pscustomobject]@{
  app_id='cad-designer-2d'; plattformen=@('windows-x64'); freigabe='freigegeben'; format='zip'
  version='1.3.37'; sha256=$Digest; installation_getestet=$true
  download_url="$releaseBase/cad-designer-2d-v1.3.37/CAD_Designer_2D_V1_3_37_Update.zip"
 }
 $release=Find-CadRelease $catalog ([version]'1.3.36')
 if($release.version -ne '1.3.37' -or (Find-CadRelease $catalog ([version]'1.3.37'))){throw 'Original updater does not offer exactly the newer candidate'}
 $badZip=Join-Path $root 'invalid.zip'
 Set-Content $badZip 'invalid download'
 $badDetected=$false
 try { Get-VerifiedCadBinary $release $badZip $staged } catch { $badDetected=($_.Exception.Message -like '*Prüfsumme*') }
 if(!$badDetected -or (Test-Path $staged)){throw 'Corrupt payload not rejected'}
 Get-VerifiedCadBinary $release $Candidate $staged
 $newHash=(Get-FileHash $staged).Hash
 $new=Install-CadBinary $staged $target $backup
 $new.Refresh()
 if($new.MainWindowTitle -notlike '*1.3.37*'){throw 'Candidate version did not start'}
 if((Get-FileHash $target).Hash -ne $newHash -or (Get-FileHash $backup).Hash -ne $oldHash){throw 'Replacement or backup mismatch'}
 $newHelper=Join-Path $root 'CAD-Update-Backups/CADUpdate-1.3.37.ps1'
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
 [DllImport("user32.dll",CharSet=CharSet.Unicode,EntryPoint="FindWindowW")] public static extern IntPtr FindWindow(string cls,string title);
 [DllImport("user32.dll")] static extern IntPtr GetDC(IntPtr h);
 [DllImport("user32.dll")] static extern int ReleaseDC(IntPtr h,IntPtr dc);
 [DllImport("gdi32.dll")] static extern uint GetPixel(IntPtr dc,int x,int y);
 public static uint Pixel(IntPtr h,int x,int y) {
   var dc=GetDC(h); if(dc==IntPtr.Zero) return UInt32.MaxValue;
   try { return GetPixel(dc,x,y); } finally { ReleaseDC(h,dc); }
 }
 [StructLayout(LayoutKind.Sequential)] public struct Rect { public int L,T,R,B; }
 [StructLayout(LayoutKind.Sequential)] public struct Point { public int X,Y; }
 [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h,ref Point p);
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
 # The normal application window paints a vector MB crest and a separate wordmark.
 $crestPixels=0;$wordPixels=0;$nameX=$r.R-244
 for($x=$nameX-96;$x -lt $nameX-14;$x+=2){for($y=4;$y -lt 63;$y++){
   if([CadUi]::Pixel($h,$x,$y) -eq [uint32]0x3F8EFA){$crestPixels++}
 }}
 for($x=$nameX;$x -lt $nameX+226;$x+=2){for($y=23;$y -lt 48;$y+=2){
   $v=[CadUi]::Pixel($h,$x,$y)
   if($v -ne [uint32]::MaxValue -and ($v -band 255) -gt 180 -and (($v -shr 8) -band 255) -gt 180 -and (($v -shr 16) -band 255) -gt 180){$wordPixels++}
 }}
 if($crestPixels -lt 20 -or $wordPixels -lt 40){throw "Missing crest or readable wordmark: $crestPixels / $wordPixels"}
 Write-Host 'PASS: orange vector crest and white wordmark visible in the real Windows masthead.'
 $longCaptionPixels=0
 for($x=$nameX+109;$x -lt $nameX+210;$x++){for($y=10;$y -lt 22;$y++){
   $v=[CadUi]::Pixel($h,$x,$y)
   if($v -ne [uint32]::MaxValue -and ($v -band 255) -gt 140 -and (($v -shr 8) -band 255) -gt 68 -and (($v -shr 16) -band 255) -lt 105){$longCaptionPixels++}
 }}
 if($longCaptionPixels -lt 8){throw "The longer software and design caption is missing in the actual masthead"}
 Write-Host 'PASS: expanded software and design caption visible.'
 $subtitlePixels=0
 for($x=108;$x -lt 452;$x++){for($y=57;$y -lt 65;$y++){
   $rgb=[CadUi]::Pixel($h,$x,$y)
   if($rgb -ne [uint32]::MaxValue -and ($rgb -band 255) -gt 120 -and (($rgb -shr 8) -band 255) -gt 120 -and (($rgb -shr 16) -band 255) -gt 120){$subtitlePixels++}
 }}
 if($subtitlePixels -lt 45){throw "Subtitle not readable above masthead separator ($subtitlePixels pixels)"}
 Write-Host 'PASS: masthead subtitle still draws below the old clipping boundary.'
 $start=178+24*$(if($r.R -lt 1100){22}else{30})
 $freeX=$start+48
 $angleX=$start+$(if($start+198 -le $r.R-4){148}else{121})
 $cx=($r.R-1)/2;$cy=($r.B+141)/2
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
  Click $freeX 113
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
 Click $angleX 113
 Click ($cx+60) $cy
 Click $cx ($cy-50)
 if([math]::Abs([double](ReadField 1860)-90) -gt .03){throw 'First angle was not 90 degrees'}
 InputField 1860 '145';Key 1860 13
 if([CadUi]::GetDlgItem($h,1860) -ne [IntPtr]::Zero){throw 'Angle editor did not commit'}
 Click $angleX 113; Click ($cx+60) $cy; Click ($cx-41) ($cy-29)
 if([math]::Abs([double](ReadField 1860)-145) -gt .03){throw 'The revised lines do not form 145 degrees'}
 Key 1860 27
 if([CadUi]::GetDlgItem($h,1860) -ne [IntPtr]::Zero){throw 'Angle editor did not cancel'}
 Click $freeX 113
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

 Click (8+$(if($r.R -lt 1100){22}else{30})+10) 113
 Click ($cx-365) ($cy-132)
 # The view switch must affect only rendering. Use the actual window drawing,
 # a native horizontal line and the existing upper semicircle.
 $fineBtn=[int]($r.R-566)
 function CanvasPalette([string]$mode) {
   # This box is clear of geometry and big enough to include non-grid pixels.
   $wanted=$(if($mode -eq 'fine'){[uint32]0x372A20}else{[uint32]0x1E1912})
   for($xx=$r.R-185;$xx -le $r.R-175;$xx++){
     for($yy=233;$yy -le 248;$yy++){
       if([CadUi]::Pixel($h,$xx,$yy) -eq $wanted){return $true}
     }
   }
   return $false
 }
 function BrightAround([int]$x,[int]$y) {
   for($a=$x-2;$a -le $x+2;$a++){for($b=$y-2;$b -le $y+2;$b++){
     $rgb=[CadUi]::Pixel($h,$a,$b)
     if($rgb -ne [uint32]::MaxValue -and ($rgb -band 255) -gt 125 -and (($rgb -shr 8) -band 255) -gt 125 -and (($rgb -shr 16) -band 255) -gt 125){return $true}
   }}
   return $false
 }
 # This window width keeps the Update button in the status bar; the fine toggle
 # is to the left of the zoom indicator. Both supported layouts are probed.
 if(!(CanvasPalette 'fine')){throw 'Native canvas did not show the fine view palette'}
 if(!(BrightAround ($cx+60) $cy)){throw 'Native fine line not present'}
 if(!(BrightAround ($cx-280) ($cy-145))){throw 'Native upper arc not rendered in the expected direction'}
 Click $fineBtn ($r.B-18)
 if(!(CanvasPalette 'classic')){
   Click ($r.R-415) ($r.B-18)
   $fineBtn=[int]($r.R-415)
   if(!(CanvasPalette 'classic')){throw 'Fine view switch did not restore standard colors'}
 }
 if(!(BrightAround ($cx+60) $cy)){throw 'Standard line not present after view switch'}
 Click $fineBtn ($r.B-18)
 if(!(CanvasPalette 'fine')){throw 'Fine view switch did not restore fine colors'}
 Write-Host 'PASS: fine and standard palettes, one native contour, upper arc orientation, and view switch.'
 # Independent line below the existing drawing. Integer pointer deltas are millimetres at zoom 1.
 MakeLine 160 (-140) 100 0
 Click (8+$(if($r.R -lt 1100){22}else{30})+10) 113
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
 Click 730 81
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
 # On the normal Messen screen, use the known upper arc as the first point and
 # hover the lower horizontal edge. Its extension intersects the vertical
 # projection from the first point, well outside any drawing geometry.
 Click (52+24*$(if($r.R -lt 1100){22}else{30})) 113
 Click ($cx-280) ($cy-120)
 Mouse 512 ($cx+60) $cy
 Start-Sleep -Milliseconds 125
 Mouse 512 ($cx-277) ($cy+3)
 Start-Sleep -Milliseconds 175
 function CountGuidePixels([int]$y) {
   $n=0
   for($xx=[int]($cx-250);$xx -lt $cx-180;$xx++){
     $hit=$false
     for($yy=$y-1;$yy -le $y+1;$yy++){
       if([CadUi]::Pixel($h,$xx,$yy) -eq [uint32]0x96C732){$hit=$true}
     }
     if($hit){$n++}
   }
   return $n
 }
 $guidePixels=CountGuidePixels $cy
 if($guidePixels -lt 8 -or $guidePixels -ge 67){throw "No dashed green extension before click ($guidePixels pixels)"}
 Click ($cx-277) ($cy+3)
 Mouse 512 14 55
 Start-Sleep -Milliseconds 140
 if((CountGuidePixels $cy) -lt 8){throw 'No selected extension after completed measurement'}
 Click 561 22
 Mouse 512 ($cx+60) $cy
 Mouse 512 ($cx-277) ($cy+3)
 Start-Sleep -Milliseconds 175
 if((CountGuidePixels $cy) -ne 0){throw 'Guide still visible after disabling extension tracking'}
 Click 52 22
 Click ($cx+250) ($cy+90)
 AssertLine 100 210 (-90)
 Write-Host 'PASS: measurement guide appears dashed, point can be captured, guide toggle clears it, drawing remains unchanged.'
 # High zoom at a known world point, including half-pixel client centres.
 $qx=[int]($cx-200);$qy=[int]($cy+80)
 $screen=New-Object 'CadUi+Point';$screen.X=$qx;$screen.Y=$qy
 if(![CadUi]::ClientToScreen($h,[ref]$screen)){throw 'Client-to-screen lookup failed'}
 $wheelPt=[IntPtr](($screen.Y -shl 16) -bor ($screen.X -band 65535))
 $null=[CadUi]::PostMessage($h,522,[IntPtr](5400 -shl 16),$wheelPt)
 Start-Sleep -Milliseconds 200
 # The destination of the integer world point after cursor-centred zoom to 200.
 $qx=[int]($qx+($cx-$qx-200)*200)
 $qy=[int]($qy+($cy-$qy+80)*200)
 $step=$(if($r.R -lt 1100){22}else{30})
 Click (8+2*$step+10) 113
 Drag $qx $qy ($qx+200) $qy
 AssertLine 1 (-200) (-80)
 Drag ($qx+400) $qy ($qx+400) ($qy-200)
 AssertLine 1 (-198) (-80)
 Click (8+$step+10) 113
 function MainKey([int]$code) {
   $null=[CadUi]::PostMessage($h,256,[IntPtr]$code,[IntPtr]::Zero)
   Start-Sleep -Milliseconds 105
 }
 # W+A move only the view 48 px down/right on screen.
 MainKey 87;MainKey 65
 Click ($qx+448) ($qy-52)
 AssertLine 1 (-198) (-80)
 Click ($qx+148) ($qy+48)
 AssertLine 1 (-200) (-80)
 # Click a toolbar action that does not alter the view, then reverse WASD.
 Click (8+$step+10) 113
 MainKey 83;MainKey 68
 Click ($qx+400) ($qy-100)
 AssertLine 1 (-198) (-80)
 Click ($qx+100) $qy
 AssertLine 1 (-200) (-80)
 # Middle-button panning still works (a viewport displacement, not a CAD translation).
 Mouse 519 $qx $qy 16;Mouse 512 ($qx+31) ($qy+24) 16;Mouse 520 ($qx+31) ($qy+24)
 Start-Sleep -Milliseconds 125
 Click ($qx+141) ($qy+24)
 AssertLine 1 (-200) (-80)
 $null=$new.CloseMainWindow()
 if(!$new.WaitForExit(10000)){throw 'Candidate did not close normally'}
 # Use the normal command-line opening path (also used by Explorer).
 $fixture=Join-Path $root 'scale-audit.dxf'
 $pairs=@(
  0,'SECTION',2,'HEADER',9,'$INSUNITS',70,4,0,'ENDSEC',
  0,'SECTION',2,'ENTITIES',
  0,'LINE',10,0,20,0,11,10,21,0,
  0,'LINE',10,0,20,0,11,0,21,20,
  0,'DIMENSION',1,'100',70,32,13,0,23,0,14,10,24,0,50,0,
  0,'DIMENSION',1,'200',70,32,13,0,23,0,14,0,24,20,50,90,
  0,'ENDSEC',0,'EOF'
 )
 Set-Content -Encoding Ascii $fixture $pairs
 $orig=(Get-FileHash $fixture).Hash
 foreach($decision in @(7,6)){
  $importer=Start-Process $target -ArgumentList ('"'+$fixture+'"') -PassThru -WorkingDirectory $root
  try {
   $dialog=[IntPtr]::Zero
   for($k=0;$k -lt 100;$k++){
    $dialog=[CadUi]::FindWindow('#32770','Importmaßstab: Korrektur anwenden?')
    if($dialog -ne [IntPtr]::Zero){break}
    if($importer.HasExited){throw 'CAD exited while opening scale fixture'}
    Start-Sleep -Milliseconds 100
   }
   if($dialog -eq [IntPtr]::Zero){throw 'The scale mismatch did not produce the confirmation dialog'}
   $null=[CadUi]::PostMessage($dialog,273,[IntPtr]$decision,[CadUi]::GetDlgItem($dialog,$decision))
   for($k=0;$k -lt 80;$k++){
    if([CadUi]::FindWindow('#32770','Importmaßstab: Korrektur anwenden?') -eq [IntPtr]::Zero){break}
    Start-Sleep -Milliseconds 100
   }
   if([CadUi]::FindWindow('#32770','Importmaßstab: Korrektur anwenden?') -ne [IntPtr]::Zero){throw 'Scale confirmation did not close'}
   if($importer.HasExited){throw 'CAD exited after the scale confirmation'}
   $importer.Refresh()
   $null=$importer.CloseMainWindow()
   if(!$importer.WaitForExit(6000)){throw 'CAD did not close after scale confirmation'}
  } finally {if(!$importer.HasExited){$importer.Kill();$importer.WaitForExit()}}
 }
 if((Get-FileHash $fixture).Hash -ne $orig){throw 'Import modified the original DXF'}
 Write-Host 'PASS: real DXF opened through Windows startup, scale discrepancy detected, No and Yes handled, input DXF unchanged.'
 $mixed=Join-Path $root 'two-views.dxf'
 $pairs=@(
  0,'SECTION',2,'HEADER',9,'$INSUNITS',70,4,0,'ENDSEC',
  0,'SECTION',2,'ENTITIES',
  0,'LINE',10,0,20,0,11,10,21,0,
  0,'LINE',10,40,20,0,11,50,21,0,
  0,'DIMENSION',1,'<>',70,32,13,0,23,0,14,10,24,0,50,0,42,20,
  1001,'ACAD',1000,'DSTYLE',1002,'{',1070,144,1040,2,1002,'}',
  0,'DIMENSION',1,'<>',70,32,13,40,23,0,14,50,24,0,50,0,42,10,
  0,'ENDSEC',0,'EOF'
 )
 Set-Content -Encoding Ascii $mixed $pairs
 $orig=(Get-FileHash $mixed).Hash
 $importer=Start-Process $target -ArgumentList ('"'+$mixed+'"') -PassThru -WorkingDirectory $root
 try {
  $warning=[IntPtr]::Zero
  for($k=0;$k -lt 100;$k++){
   $warning=[CadUi]::FindWindow('#32770','Achtung: Ansichtsmaßstab erkannt')
   if($warning -ne [IntPtr]::Zero){break}
   Start-Sleep -Milliseconds 100
  }
  if($warning -eq [IntPtr]::Zero){throw 'No visible warning on mixed-scale DXF import'}
  Start-Sleep -Milliseconds 350
  $null=[CadUi]::PostMessage($warning,16,[IntPtr]::Zero,[IntPtr]::Zero)
  for($k=0;$k -lt 40;$k++){
   if([CadUi]::FindWindow('#32770','Achtung: Ansichtsmaßstab erkannt') -eq [IntPtr]::Zero){break}
   Start-Sleep -Milliseconds 100
  }
  if([CadUi]::FindWindow('#32770','Achtung: Ansichtsmaßstab erkannt') -ne [IntPtr]::Zero){throw 'Import warning did not close'}
  for($k=0;$k -lt 100;$k++){
   $importer.Refresh();$h=$importer.MainWindowHandle
   if($h -ne [IntPtr]::Zero){break};Start-Sleep -Milliseconds 100
  }
  if($h -eq [IntPtr]::Zero){throw 'Mixed-scale CAD window not found'}
  $null=[CadUi]::ShowWindow($h,9)
  $null=[CadUi]::MoveWindow($h,15,15,1470,900,$true)
  Start-Sleep -Milliseconds 500
  $r=New-Object 'CadUi+Rect';$null=[CadUi]::GetClientRect($h,[ref]$r)
  $step=$(if($r.R -lt 1100){22}else{30})
  $scaleX=745
  $cx=($r.R-1)/2;$cy=($r.B+141)/2
  Write-Host "Mixed fixture client: $($r.R) x $($r.B)"
  $z=[math]::Min(20,($r.R-195)/51)
  function MarkerIn([int]$x,[int]$y,[int]$range) {
   for($xx=[math]::Max(1,$x-$range);$xx -le [math]::Min($r.R-2,$x+$range);$xx++){
    for($yy=$y-38;$yy -le $y-15;$yy++){
     if([CadUi]::Pixel($h,$xx,$yy) -eq [uint32]0x4BCBFF){return $xx}
    }
   }
   return -1
  }
  # Import fits in the initial maximized window; the test then restores it,
  # so its fitted endpoint can differ slightly from the final-width estimate.
  $estimate=[int]($cx-25*$z)
  $markX=MarkerIn $estimate $cy 32
  if($markX -lt 0){throw "Yellow arrow missing near affected dimension anchor ($estimate, $cy)"}
  Write-Host "PASS: arrow at x=$markX near expected anchor x=$estimate."
  if((MarkerIn ([int]($cx+15*$z)) $cy 32) -ge 0){throw 'Arrow appeared at an unrelated drawing view'}
  MainKey 65
  if((MarkerIn ($markX+48) $cy 5) -lt 0){throw 'Arrow did not follow drawing when panning'}
  MainKey 68
  Click ($cx-20*$z) $cy
  if([math]::Abs([double](ReadField 101)-10) -gt .011){throw 'Opening and dismissing the import warning must not scale the drawing'}
  Write-Host 'PASS: visible import warning before any selection, dismissing it leaves the geometry untouched.'
  Click (18+15*$step) 113 # Select the normal BEREICH tool.
  Drag 30 180 ($cx-20) ($r.B-40)
  foreach($decision in @(7,6)){
   Click $scaleX 153
   $dialog=[IntPtr]::Zero
   for($k=0;$k -lt 45;$k++){
    $dialog=[CadUi]::FindWindow('#32770','Ansichtsmaßstab: nur Auswahl korrigieren?')
    if($dialog -ne [IntPtr]::Zero){break};Start-Sleep -Milliseconds 100
   }
   if($dialog -eq [IntPtr]::Zero){throw 'Selected view scale factor was not recognized'}
   $null=[CadUi]::PostMessage($dialog,273,[IntPtr]$decision,[CadUi]::GetDlgItem($dialog,$decision))
   Start-Sleep -Milliseconds 250
  }
  if((MarkerIn $markX $cy 5) -ge 0){throw 'Arrow still visible after correcting its view'}
  $z=[math]::Min(20,($r.R-195)/51); $left=($cx-20*$z); $right=($cx+20*$z)
  Click $left $cy
  if([math]::Abs([double](ReadField 101)-20) -gt .011){throw 'Selected view did not scale to 20 mm'}
  Click $right $cy
  if([math]::Abs([double](ReadField 101)-10) -gt .011){throw 'Other view was incorrectly changed'}
  $importer.Refresh();$null=$importer.CloseMainWindow()
  if(!$importer.WaitForExit(6000)){throw 'CAD did not close after applying the view scale'}
 } finally {if(!$importer.HasExited){$importer.Kill();$importer.WaitForExit()}}
 if((Get-FileHash $mixed).Hash -ne $orig){throw 'Original mixed-view DXF was modified'}
 Write-Host 'PASS: mixed-view DSTYLE x2 recognized, No/Yes confirmed, selected view reached 20 mm, unselected remained 10 mm.'
 Set-Content $staged 'intentionally not an executable'
 $rollback=Join-Path $root 'rollback.exe'
 $failed=$false
 try { $unexpected=Install-CadBinary $staged $target $rollback }
 catch { $failed=($_.Exception.Message -like '*vorherige Version*') }
 if(!$failed -or (Get-FileHash $target).Hash -ne $newHash){throw 'Rollback did not restore expected executable'}
 if((Get-Content (Join-Path $root 'settings.ini')) -ne 'settings to preserve' -or
    (Get-Content (Join-Path $root 'drawing.dxf')) -ne 'drawing to preserve'){throw 'Data files changed'}
 Write-Host 'PASS: original catalog updater, hash rejection, update, startup, four freehand lines, 90 to 145 degrees, Esc, radius 25 semicircle, endpoint 1/2, stable anchor, body drag, Esc, undo, 200x pointer zoom, WASD, middle-button pan, stable geometry, rollback, data.'
} finally {
 foreach($p in @($old,$new,$unexpected)){if($p -and !$p.HasExited){$p.Kill();$p.WaitForExit()}}
 Get-Process CADDesigner2D -ErrorAction SilentlyContinue | Where-Object Path -eq $target | Stop-Process -Force
}
