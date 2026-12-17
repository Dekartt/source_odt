param(
    [string]$ModuleId = "M01"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

$Root = "C:\Users\1111\3in1_docs"
$SpecPath = Join-Path $Root "docs\docs_spec.json"
$ScreensDir = Join-Path $Root "dist\assets\screens\$ModuleId"
$AudioDir = Join-Path $Root "sandbox\_audio\$ModuleId"
$WorkDir = Join-Path $Root "sandbox\_video_work\$ModuleId"
$OutVideoDir = Join-Path $Root "dist\videos"
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
New-Item -ItemType Directory -Force -Path $OutVideoDir | Out-Null

$spec = Get-Content -LiteralPath $SpecPath -Encoding UTF8 -Raw | ConvertFrom-Json
$module = $spec.modules | Where-Object { $_.module_id -eq $ModuleId } | Select-Object -First 1
if (-not $module) { throw "Module $ModuleId not found" }

$coordsRaw = Get-Content -LiteralPath (Join-Path $ScreensDir "coords.json") -Encoding UTF8 -Raw | ConvertFrom-Json
$durationsRaw = Get-Content -LiteralPath (Join-Path $AudioDir "durations.json") -Encoding UTF8 -Raw | ConvertFrom-Json

function Add-RoundedRectPath {
    param([System.Drawing.Drawing2D.GraphicsPath]$Path, [float]$X, [float]$Y, [float]$W, [float]$H, [float]$R)
    $d = $R * 2
    if ($d -gt $W) { $d = $W }
    if ($d -gt $H) { $d = $H }
    $Path.AddArc($X, $Y, $d, $d, 180, 90)
    $Path.AddArc($X + $W - $d, $Y, $d, $d, 270, 90)
    $Path.AddArc($X + $W - $d, $Y + $H - $d, $d, $d, 0, 90)
    $Path.AddArc($X, $Y + $H - $d, $d, $d, 90, 90)
    $Path.CloseFigure()
}

function Create-CursorPng {
    param([string]$OutPath)
    $bmp = New-Object System.Drawing.Bitmap(48, 48, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.Clear([System.Drawing.Color]::Transparent)

    $pts = [System.Drawing.PointF[]]@(
        [System.Drawing.PointF]::new(6, 4),
        [System.Drawing.PointF]::new(6, 36),
        [System.Drawing.PointF]::new(14, 28),
        [System.Drawing.PointF]::new(21, 42),
        [System.Drawing.PointF]::new(26, 39),
        [System.Drawing.PointF]::new(19, 25),
        [System.Drawing.PointF]::new(30, 25)
    )
    $shadowPts = @()
    foreach ($p in $pts) { $shadowPts += [System.Drawing.PointF]::new($p.X + 2, $p.Y + 2) }

    $sb = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(95, 0, 0, 0))
    $g.FillPolygon($sb, [System.Drawing.PointF[]]$shadowPts)
    $sb.Dispose()

    $wb = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
    $pen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 22, 34, 48), 2.5)
    $pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $g.FillPolygon($wb, $pts)
    $g.DrawPolygon($pen, $pts)
    $wb.Dispose(); $pen.Dispose(); $g.Dispose()
    $bmp.Save($OutPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

function Create-RipplePng {
    param([string]$OutPath)
    $bmp = New-Object System.Drawing.Bitmap(120, 120, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.Clear([System.Drawing.Color]::Transparent)
    $b = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(70, 255, 140, 26))
    $g.FillEllipse($b, 16, 16, 88, 88)
    $p1 = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(240, 255, 120, 0), 5)
    $g.DrawEllipse($p1, 14, 14, 92, 92)
    $p2 = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(180, 255, 255, 255), 3)
    $g.DrawEllipse($p2, 26, 26, 68, 68)
    $b.Dispose(); $p1.Dispose(); $p2.Dispose(); $g.Dispose()
    $bmp.Save($OutPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

function Create-HighlightPng {
    param([int]$W, [int]$H, [string]$OutPath)
    $pad = 12
    $cw = $W + $pad * 2
    $ch = $H + $pad * 2
    $bmp = New-Object System.Drawing.Bitmap($cw, $ch, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.Clear([System.Drawing.Color]::Transparent)

    $gp1 = New-Object System.Drawing.Drawing2D.GraphicsPath
    Add-RoundedRectPath -Path $gp1 -X 4 -Y 4 -W ($cw - 8) -H ($ch - 8) -R 10
    $penOuter = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(130, 255, 140, 26), 8)
    $g.DrawPath($penOuter, $gp1)

    $gp2 = New-Object System.Drawing.Drawing2D.GraphicsPath
    Add-RoundedRectPath -Path $gp2 -X 8 -Y 8 -W ($cw - 16) -H ($ch - 16) -R 7
    $penInner = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 255, 128, 0), 4)
    $g.DrawPath($penInner, $gp2)

    $gp1.Dispose(); $gp2.Dispose(); $penOuter.Dispose(); $penInner.Dispose(); $g.Dispose()
    $bmp.Save($OutPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    return @{ pad = $pad; w = $cw; h = $ch }
}

function Create-StageBackgroundPng {
    param(
        [string]$ScreenPngPath,
        [string]$ModuleTitle,
        [int]$StepNum,
        [int]$TotalSteps,
        [string]$DialogTitle,
        [string]$Subtitles,
        [string]$OutBgPath
    )
    $W = 1920; $H = 1080
    $bmp = New-Object System.Drawing.Bitmap($W, $H, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::ClearTypeGridFit
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic

    # Canvas background
    $g.Clear([System.Drawing.Color]::FromArgb(255, 238, 242, 246))

    # Top corporate bar
    $hdrBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 31, 100, 166))
    $g.FillRectangle($hdrBrush, 0, 0, $W, 74)
    $tealBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 57, 136, 127))
    $g.FillRectangle($tealBrush, 0, 74, $W, 4)

    # Module badge
    $badgeGp = New-Object System.Drawing.Drawing2D.GraphicsPath
    Add-RoundedRectPath -Path $badgeGp -X 36 -Y 15 -W 78 -H 44 -R 8
    $badgeBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 20, 66, 114))
    $g.FillPath($badgeBrush, $badgeGp)
    $fontBadge = New-Object System.Drawing.Font("Segoe UI", 18, [System.Drawing.FontStyle]::Bold)
    $whiteBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
    $sfCenter = New-Object System.Drawing.StringFormat
    $sfCenter.Alignment = [System.Drawing.StringAlignment]::Center
    $sfCenter.LineAlignment = [System.Drawing.StringAlignment]::Center
    $g.DrawString($ModuleId, $fontBadge, $whiteBrush, [System.Drawing.RectangleF]::new(36, 15, 78, 44), $sfCenter)

    # Title & Step label
    $fontTitle = New-Object System.Drawing.Font("Segoe UI", 19, [System.Drawing.FontStyle]::Bold)
    $fontStep = New-Object System.Drawing.Font("Segoe UI", 15, [System.Drawing.FontStyle]::Regular)
    $lightBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(230, 235, 245, 255))
    $g.DrawString($ModuleTitle, $fontTitle, $whiteBrush, 132, 10)
    $g.DrawString("Шаг $StepNum из $TotalSteps · $DialogTitle", $fontStep, $lightBrush, 132, 42)

    # Step pills on top right
    for ($s = 1; $s -le $TotalSteps; $s++) {
        $px = $W - 44 - ($TotalSteps - $s + 1) * 34
        $pillGp = New-Object System.Drawing.Drawing2D.GraphicsPath
        Add-RoundedRectPath -Path $pillGp -X $px -Y 25 -W 26 -H 24 -R 6
        if ($s -eq $StepNum) {
            $pb = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 255, 140, 26))
        } elseif ($s -lt $StepNum) {
            $pb = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 57, 136, 127))
        } else {
            $pb = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(140, 16, 48, 82))
        }
        $g.FillPath($pb, $pillGp)
        $fontPill = New-Object System.Drawing.Font("Segoe UI", 11, [System.Drawing.FontStyle]::Bold)
        $g.DrawString("$s", $fontPill, $whiteBrush, [System.Drawing.RectangleF]::new($px, 25, 26, 24), $sfCenter)
        $pb.Dispose(); $pillGp.Dispose(); $fontPill.Dispose()
    }

    # Place real LibreOffice screenshot cleanly inside stage (y=94..940, x=48..1872)
    $srcImg = [System.Drawing.Image]::FromFile($ScreenPngPath)
    $maxW = 1820.0; $maxH = 842.0
    $scale = [Math]::Min($maxW / $srcImg.Width, $maxH / $srcImg.Height)
    if ($scale -gt 1.55) { $scale = 1.55 }
    $dstW = [int][Math]::Round($srcImg.Width * $scale)
    $dstH = [int][Math]::Round($srcImg.Height * $scale)
    $dstX = [int][Math]::Round((1920 - $dstW) / 2.0)
    $dstY = [int][Math]::Round(94 + ($maxH - $dstH) / 2.0)

    # Soft shadow behind LibreOffice window
    $shBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(45, 20, 35, 55))
    $g.FillRectangle($shBrush, $dstX + 6, $dstY + 8, $dstW, $dstH)
    $shBrush.Dispose()

    $g.DrawImage($srcImg, $dstX, $dstY, $dstW, $dstH)
    $borderPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(140, 140, 160, 180), 1.5)
    $g.DrawRectangle($borderPen, $dstX, $dstY, $dstW, $dstH)
    $borderPen.Dispose()
    $srcImg.Dispose()

    # Bottom subtitle bar
    $subGp = New-Object System.Drawing.Drawing2D.GraphicsPath
    Add-RoundedRectPath -Path $subGp -X 80 -Y 956 -W 1760 -H 98 -R 14
    $subBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(238, 20, 34, 48))
    $g.FillPath($subBrush, $subGp)
    $fontSub = New-Object System.Drawing.Font("Segoe UI", 22, [System.Drawing.FontStyle]::Bold)
    $g.DrawString($Subtitles, $fontSub, $whiteBrush, [System.Drawing.RectangleF]::new(112, 962, 1696, 86), $sfCenter)

    $subGp.Dispose(); $subBrush.Dispose(); $fontSub.Dispose()
    $hdrBrush.Dispose(); $tealBrush.Dispose(); $badgeGp.Dispose(); $badgeBrush.Dispose()
    $fontBadge.Dispose(); $fontTitle.Dispose(); $fontStep.Dispose(); $lightBrush.Dispose()
    $whiteBrush.Dispose(); $sfCenter.Dispose()

    $bmp.Save($OutBgPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    return @{ dstX = $dstX; dstY = $dstY; scale = $scale }
}

$cursorPng = Join-Path $WorkDir "cursor.png"
$ripplePng = Join-Path $WorkDir "ripple.png"
Create-CursorPng -OutPath $cursorPng
Create-RipplePng -OutPath $ripplePng

# Timeline plan mapping each M01 step to 1 or 2 real screenshot subscenes
$stepPlans = @{
    "M01_S01" = @(
        @{ png = "M01_S01_1_launcher.png"; frac = 0.45; startOffset = @(-260, 140); clickAt = 0.62 }
        @{ png = "M01_S01_2_services.png"; frac = 0.55; startOffset = @(-340, -180); clickAt = 0.72 }
    )
    "M01_S02" = @(
        @{ png = "M01_S02_main.png"; frac = 1.00; startOffset = @(220, 150); clickAt = 0.70 }
    )
    "M01_S03" = @(
        @{ png = "M01_S03_table.png"; frac = 1.00; startOffset = @(320, 180); clickAt = 0.68 }
    )
    "M01_S04" = @(
        @{ png = "M01_S04_1_editor_empty.png"; frac = 0.30; startOffset = @(180, 120); clickAt = 0.78 }
        @{ png = "M01_S04_2_editor_filled.png"; frac = 0.70; startOffset = @(-220, -140); clickAt = 0.76 }
    )
    "M01_S05" = @(
        @{ png = "M01_S05_1_confirm.png"; frac = 0.68; startOffset = @(-280, -160); clickAt = 0.70 }
        @{ png = "M01_S05_2_done.png"; frac = 0.32; startOffset = @(-180, -70); clickAt = 0.68 }
    )
}

$inv = [System.Globalization.CultureInfo]::InvariantCulture
$totalSteps = $module.steps.Count
$segmentFiles = @()
$stepIdx = 0

foreach ($step in $module.steps) {
    $stepIdx++
    $sid = [string]$step.step_id
    $durInfo = $durationsRaw.$sid
    $wavPath = [string]$durInfo.wav_path
    $audioDur = [double]$durInfo.duration_sec
    # Lead-in 0.3s + tail 0.7s padding => smooth breathing room between steps
    $segDur = [Math]::Round($audioDur + 1.0, 3)

    $subPlans = $stepPlans[$sid]
    $subVideos = @()
    $subIdx = 0
    $accDur = 0.0

    foreach ($sp in $subPlans) {
        $subIdx++
        $isLastSub = ($subIdx -eq $subPlans.Count)
        if ($isLastSub) {
            $subDur = [Math]::Round($segDur - $accDur, 3)
        } else {
            $subDur = [Math]::Round($segDur * $sp.frac, 3)
            $accDur += $subDur
        }

        $pngName = $sp.png
        $screenPath = Join-Path $ScreensDir $pngName
        $bgPath = Join-Path $WorkDir "${sid}_${subIdx}_bg.png"
        $placement = Create-StageBackgroundPng `
            -ScreenPngPath $screenPath `
            -ModuleTitle ([string]$module.title) `
            -StepNum $stepIdx `
            -TotalSteps $totalSteps `
            -DialogTitle ([string]$step.dialog_title) `
            -Subtitles ([string]$step.subtitles) `
            -OutBgPath $bgPath

        $cInfo = $coordsRaw.$pngName
        $tx = [int][Math]::Round($placement.dstX + $cInfo.target.x * $placement.scale)
        $ty = [int][Math]::Round($placement.dstY + $cInfo.target.y * $placement.scale)
        $tw = [Math]::Max(16, [int][Math]::Round($cInfo.target.w * $placement.scale))
        $th = [Math]::Max(16, [int][Math]::Round($cInfo.target.h * $placement.scale))

        $hlPath = Join-Path $WorkDir "${sid}_${subIdx}_hl.png"
        $hlMeta = Create-HighlightPng -W $tw -H $th -OutPath $hlPath

        $cx = $tx + $tw / 2.0
        $cy = $ty + $th / 2.0
        $sx = [Math]::Max(40, [Math]::Min(1850, $cx + $sp.startOffset[0]))
        $sy = [Math]::Max(100, [Math]::Min(920, $cy + $sp.startOffset[1]))

        # Cursor arrow tip is at (6, 4) in 48x48 PNG
        $x0 = [Math]::Round($sx - 6, 1).ToString($inv)
        $y0 = [Math]::Round($sy - 4, 1).ToString($inv)
        $x1 = [Math]::Round($cx - 6, 1).ToString($inv)
        $y1 = [Math]::Round($cy - 4, 1).ToString($inv)

        $tMoveStart = 0.35
        $tClick = [Math]::Round($subDur * $sp.clickAt, 3)
        $tMoveDur = [Math]::Max(0.7, [Math]::Min(1.6, ($tClick - $tMoveStart) * 0.75))
        $tMoveEnd = $tMoveStart + $tMoveDur

        $tMs = $tMoveStart.ToString($inv)
        $tMd = $tMoveDur.ToString($inv)
        $tMe = $tMoveEnd.ToString($inv)
        $tHlOn = [Math]::Round($tMoveStart + 0.15, 3).ToString($inv)
        $tClk0 = $tClick.ToString($inv)
        $tClk1 = [Math]::Round($tClick + 0.42, 3).ToString($inv)
        $subDurStr = $subDur.ToString($inv)

        $hlX = ($tx - $hlMeta.pad).ToString($inv)
        $hlY = ($ty - $hlMeta.pad).ToString($inv)
        $ripX = [int][Math]::Round($cx - 60)
        $ripY = [int][Math]::Round($cy - 60)

        $cursorXExpr = "if(lt(t,$tMs),$x0,if(lt(t,$tMe),$x0+($x1-$x0)*(0.5-0.5*cos(PI*(t-$tMs)/$tMd)),$x1))"
        $cursorYExpr = "if(lt(t,$tMs),$y0,if(lt(t,$tMe),$y0+($y1-$y0)*(0.5-0.5*cos(PI*(t-$tMs)/$tMd)),$y1))"

        $inlineFilter = "[0:v][1:v]overlay=x=${hlX}:y=${hlY}:enable='gte(t,${tHlOn})'[v1];[v1][2:v]overlay=x=${ripX}:y=${ripY}:enable='between(t,${tClk0},${tClk1})'[v2];[v2][3:v]overlay=x='${cursorXExpr}':y='${cursorYExpr}':shortest=1,format=yuv420p[vout]"

        $subMp4 = Join-Path $WorkDir "${sid}_${subIdx}_v.mp4"
        & ffmpeg -y -v error `
            -framerate 30 -loop 1 -t $subDurStr -i $bgPath `
            -framerate 30 -loop 1 -t $subDurStr -i $hlPath `
            -framerate 30 -loop 1 -t $subDurStr -i $ripplePng `
            -framerate 30 -loop 1 -t $subDurStr -i $cursorPng `
            -filter_complex $inlineFilter `
            -map "[vout]" -r 30 -video_track_timescale 30000 -c:v libx264 -crf 20 -pix_fmt yuv420p $subMp4
        if ($LASTEXITCODE -ne 0) { throw "ffmpeg failed on subscene ${sid}_${subIdx}" }
        $subVideos += $subMp4
    }

    # Concat subscene video tracks for this step (if >1), then mux with padded Microsoft Irina WAV
    $stepVideoOnly = Join-Path $WorkDir "${sid}_vonly.mp4"
    if ($subVideos.Count -eq 1) {
        Copy-Item -LiteralPath $subVideos[0] -Destination $stepVideoOnly -Force
    } else {
        $subConcatTxt = Join-Path $WorkDir "${sid}_subconcat.txt"
        $lines = $subVideos | ForEach-Object { "file '" + ($_ -replace "'", "'\''") + "'" }
        [System.IO.File]::WriteAllText($subConcatTxt, ($lines -join "`n"), (New-Object System.Text.UTF8Encoding($false)))
        & ffmpeg -y -v error -f concat -safe 0 -i $subConcatTxt -c copy $stepVideoOnly
        if ($LASTEXITCODE -ne 0) { throw "ffmpeg subconcat failed on $sid" }
    }

    $stepFinalMp4 = Join-Path $WorkDir "${sid}_full.mp4"
    & ffmpeg -y -v error `
        -i $stepVideoOnly `
        -i $wavPath `
        -filter_complex "[1:a]adelay=300|300,apad,loudnorm=I=-16:TP=-1.5:LRA=11[aout]" `
        -map 0:v -map "[aout]" -shortest -c:v copy -c:a aac -b:a 192k -ac 2 -ar 44100 $stepFinalMp4
    if ($LASTEXITCODE -ne 0) { throw "ffmpeg audio mux failed on $sid" }

    $segmentFiles += $stepFinalMp4
    Write-Output "Built step segment $sid (${segDur}s) -> $stepFinalMp4"
}

$finalConcatTxt = Join-Path $WorkDir "final_concat.txt"
$finalLines = $segmentFiles | ForEach-Object { "file '" + ($_ -replace "'", "'\''") + "'" }
[System.IO.File]::WriteAllText($finalConcatTxt, ($finalLines -join "`n"), (New-Object System.Text.UTF8Encoding($false)))

$outMp4 = Join-Path $OutVideoDir "$ModuleId.mp4"
& ffmpeg -y -v error -f concat -safe 0 -i $finalConcatTxt -c copy -movflags +faststart $outMp4
if ($LASTEXITCODE -ne 0) { throw "ffmpeg final concat failed" }

Write-Output "DONE: Built $outMp4"
