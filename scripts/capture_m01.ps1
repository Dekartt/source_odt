param(
    [string]$OutDir = "C:\Users\1111\3in1_docs\dist\assets\screens\M01"
)

$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

Add-Type @"
using System;
using System.Runtime.InteropServices;

public static class Win32Helper {
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT {
        public int Left;
        public int Top;
        public int Right;
        public int Bottom;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct POINT {
        public int X;
        public int Y;
    }

    [DllImport("user32.dll")]
    public static extern bool SetForegroundWindow(IntPtr hWnd);

    [DllImport("user32.dll")]
    public static extern bool BringWindowToTop(IntPtr hWnd);

    [DllImport("user32.dll")]
    public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);

    [DllImport("user32.dll")]
    public static extern bool GetClientRect(IntPtr hWnd, out RECT lpRect);

    [DllImport("user32.dll")]
    public static extern bool ClientToScreen(IntPtr hWnd, ref POINT lpPoint);

    [DllImport("dwmapi.dll")]
    public static extern int DwmGetWindowAttribute(IntPtr hwnd, int dwAttribute, out RECT pvAttribute, int cbAttribute);

    [DllImport("user32.dll")]
    public static extern bool SetCursorPos(int X, int Y);

    [DllImport("user32.dll")]
    public static extern void mouse_event(uint dwFlags, int dx, int dy, uint dwData, UIntPtr dwExtraInfo);

    public const uint MOUSEEVENTF_LEFTDOWN = 0x0002;
    public const uint MOUSEEVENTF_LEFTUP = 0x0004;

    public static void LeftClick(int x, int y) {
        SetCursorPos(x, y);
        System.Threading.Thread.Sleep(100);
        mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, UIntPtr.Zero);
        System.Threading.Thread.Sleep(60);
        mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, UIntPtr.Zero);
    }

    public static RECT GetVisibleRect(IntPtr hwnd) {
        RECT r;
        int hr = DwmGetWindowAttribute(hwnd, 9, out r, Marshal.SizeOf(typeof(RECT)));
        if (hr != 0 || (r.Right - r.Left) <= 0 || (r.Bottom - r.Top) <= 0) {
            GetWindowRect(hwnd, out r);
        }
        return r;
    }

    public static int[] GetClientOriginAndSize(IntPtr hwnd) {
        RECT cr;
        GetClientRect(hwnd, out cr);
        POINT pt = new POINT { X = 0, Y = 0 };
        ClientToScreen(hwnd, ref pt);
        return new int[] { pt.X, pt.Y, cr.Right - cr.Left, cr.Bottom - cr.Top };
    }
}
"@

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

function Get-LoPids {
    return @(Get-Process -Name "*soffice*" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)
}

function Find-LoWindowByTitle {
    param(
        [string]$TitleSubstring,
        [int]$TimeoutSec = 25
    )
    $root = [System.Windows.Automation.AutomationElement]::RootElement
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        $loPids = Get-LoPids
        if ($loPids.Count -gt 0) {
            $wins = $root.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)
            foreach ($w in $wins) {
                try {
                    if ($loPids -contains $w.Current.ProcessId) {
                        $nm = [string]$w.Current.Name
                        if ($nm -like "*$TitleSubstring*") {
                            $r = $w.Current.BoundingRectangle
                            if ($r.Width -gt 80 -and $r.Height -gt 60) {
                                return $w
                            }
                        }
                        # Also inspect direct/nested Window elements inside SALFRAME
                        $winCond = New-Object System.Windows.Automation.PropertyCondition(
                            [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
                            [System.Windows.Automation.ControlType]::Window
                        )
                        $children = $w.FindAll([System.Windows.Automation.TreeScope]::Descendants, $winCond)
                        foreach ($ch in $children) {
                            try {
                                $cnm = [string]$ch.Current.Name
                                if ($cnm -like "*$TitleSubstring*") {
                                    $cr = $ch.Current.BoundingRectangle
                                    if ($cr.Width -gt 80 -and $cr.Height -gt 60) {
                                        return $ch
                                    }
                                }
                            } catch {}
                        }
                    }
                } catch {}
            }
        }
        Start-Sleep -Milliseconds 350
    }
    throw "Timeout waiting for LibreOffice window containing: '$TitleSubstring'"
}

function Get-DialogMetrics {
    param(
        [System.Windows.Automation.AutomationElement]$WinEl,
        [double]$ModelW,
        [double]$ModelH
    )
    $hwnd = [IntPtr]$WinEl.Current.NativeWindowHandle
    $visRect = [Win32Helper]::GetVisibleRect($hwnd)
    $cli = [Win32Helper]::GetClientOriginAndSize($hwnd)
    if ($cli[2] -le 0 -or $cli[3] -le 0) {
        # Fallback to BoundingRectangle if NativeWindowHandle has no separate client
        $br = $WinEl.Current.BoundingRectangle
        $vx = [int]$br.X; $vy = [int]$br.Y; $vw = [int]$br.Width; $vh = [int]$br.Height
        $cx = $vx + 9; $cy = $vy + 38; $cw = $vw - 18; $ch = $vh - 47
    } else {
        $vx = $visRect.Left; $vy = $visRect.Top
        $vw = $visRect.Right - $visRect.Left
        $vh = $visRect.Bottom - $visRect.Top
        $cx = $cli[0]; $cy = $cli[1]; $cw = $cli[2]; $ch = $cli[3]
    }
    return [PSCustomObject]@{
        Hwnd = $hwnd
        VisX = $vx; VisY = $vy; VisW = $vw; VisH = $vh
        ClientX = $cx; ClientY = $cy; ClientW = $cw; ClientH = $ch
        ScaleX = ($cw / $ModelW)
        ScaleY = ($ch / $ModelH)
    }
}

function Map-ControlRect {
    param(
        $Metrics,
        [double]$Ax, [double]$Ay, [double]$Aw, [double]$Ah
    )
    $sx = [int][Math]::Round($Metrics.ClientX + $Ax * $Metrics.ScaleX)
    $sy = [int][Math]::Round($Metrics.ClientY + $Ay * $Metrics.ScaleY)
    $sw = [int][Math]::Round($Aw * $Metrics.ScaleX)
    $sh = [int][Math]::Round($Ah * $Metrics.ScaleY)
    $imgX = $sx - $Metrics.VisX
    $imgY = $sy - $Metrics.VisY
    return [PSCustomObject]@{
        ScreenX = $sx; ScreenY = $sy
        CenterX = [int][Math]::Round($sx + $sw / 2.0)
        CenterY = [int][Math]::Round($sy + $sh / 2.0)
        ImgX = $imgX; ImgY = $imgY; ImgW = $sw; ImgH = $sh
    }
}

function Capture-DialogPng {
    param(
        $Metrics,
        [string]$FileName
    )
    if ($Metrics.Hwnd -ne [IntPtr]::Zero) {
        [Win32Helper]::SetForegroundWindow($Metrics.Hwnd) | Out-Null
        [Win32Helper]::BringWindowToTop($Metrics.Hwnd) | Out-Null
    }
    # Move cursor out of interactive buttons so random hover tooltips never appear on captures
    [Win32Helper]::SetCursorPos(([Math]::Max(5, $Metrics.VisX + 12)), ([Math]::Max(5, $Metrics.VisY + 12))) | Out-Null
    Start-Sleep -Milliseconds 450
    $x = [Math]::Max(0, $Metrics.VisX)
    $y = [Math]::Max(0, $Metrics.VisY)
    $screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $w = [Math]::Min($Metrics.VisW, $screen.Width - $x)
    $h = [Math]::Min($Metrics.VisH, $screen.Height - $y)

    $bmp = New-Object System.Drawing.Bitmap($w, $h)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($x, $y, 0, 0, (New-Object System.Drawing.Size($w, $h)))
    $g.Dispose()
    $outPath = Join-Path $OutDir $FileName
    $bmp.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    [Console]::WriteLine("Captured $FileName (${w}x${h}) client=($($Metrics.ClientW)x$($Metrics.ClientH)) scale=($([Math]::Round($Metrics.ScaleX,3)), $([Math]::Round($Metrics.ScaleY,3))) vis=($x,$y)")
    return @{ path = $outPath; width = $w; height = $h; visX = $x; visY = $y; rawVisX = $Metrics.VisX; rawVisY = $Metrics.VisY }
}

function Paste-FieldText {
    param([string]$Text)
    [System.Windows.Forms.Clipboard]::SetText($Text)
    Start-Sleep -Milliseconds 80
    [System.Windows.Forms.SendKeys]::SendWait("^a")
    Start-Sleep -Milliseconds 80
    [System.Windows.Forms.SendKeys]::SendWait("^v")
    Start-Sleep -Milliseconds 150
}

function Fix-ImgBox {
    param($Box, $CapInfo)
    # Adjust ImgX/ImgY if VisX/VisY was clamped at 0
    $dx = $CapInfo.rawVisX - $CapInfo.visX
    $dy = $CapInfo.rawVisY - $CapInfo.visY
    return @{
        x = $Box.ImgX + $dx
        y = $Box.ImgY + $dy
        w = $Box.ImgW
        h = $Box.ImgH
    }
}

# Clean any leftover soffice or sandbox user files so first-run SelectUserServices appears cleanly
Get-Process -Name "*soffice*" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500
python C:\Users\1111\3in1_docs\scripts\setup_sandbox.py

$coords = @{}

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = "C:\Program Files\LibreOffice\program\soffice.exe"
$psi.Arguments = '"-env:UserInstallation=file:///C:/Users/1111/3in1_docs/sandbox/_lo_profile" --norestore --nologo "C:\Users\1111\3in1_docs\sandbox\Registrator.odt"'
$psi.UseShellExecute = $false
$psi.EnvironmentVariables["USERNAME"] = "user1"
$psi.EnvironmentVariables["USER"] = "user1"
$psi.EnvironmentVariables["LOGNAME"] = "user1"

$proc = [System.Diagnostics.Process]::Start($psi)

try {
    # 1. Suite Launcher
    $wSuite = Find-LoWindowByTitle -TitleSubstring "3in1" -TimeoutSec 40
    Start-Sleep -Milliseconds 600
    $mSuite = Get-DialogMetrics -WinEl $wSuite -ModelW 620 -ModelH 300
    $cap1 = Capture-DialogPng -Metrics $mSuite -FileName "M01_S01_1_launcher.png"
    $btnAbsent = Map-ControlRect -Metrics $mSuite -Ax 16 -Ay 66 -Aw 385 -Ah 43
    $coords["M01_S01_1_launcher.png"] = @{
        img_w = $cap1.width; img_h = $cap1.height
        target = Fix-ImgBox $btnAbsent $cap1
        label = "Список отсутствующих"
    }

    [Console]::WriteLine("[Step 1] 3in1 Launcher: Vis=($($mSuite.VisX),$($mSuite.VisY),$($mSuite.VisW)x$($mSuite.VisH)) Client=($($mSuite.ClientX),$($mSuite.ClientY),$($mSuite.ClientW)x$($mSuite.ClientH)) -> Click absent ($($btnAbsent.CenterX),$($btnAbsent.CenterY))")
    [Win32Helper]::LeftClick($btnAbsent.CenterX, $btnAbsent.CenterY)

    # 2. SelectUserServices (4 zones <= 10 -> columnCount=1, dlgWidth=500, dlgHeight=220)
    $wSvc = Find-LoWindowByTitle -TitleSubstring "Выбор служб" -TimeoutSec 25
    Start-Sleep -Milliseconds 500
    $mSvc = Get-DialogMetrics -WinEl $wSvc -ModelW 500 -ModelH 220
    [Win32Helper]::SetForegroundWindow($mSvc.Hwnd) | Out-Null
    [Win32Helper]::BringWindowToTop($mSvc.Hwnd) | Out-Null
    Start-Sleep -Milliseconds 200
    $chkSvc0 = Map-ControlRect -Metrics $mSvc -Ax 12 -Ay 67 -Aw 466 -Ah 10
    $btnSaveSvc = Map-ControlRect -Metrics $mSvc -Ax (500 - 157) -Ay (220 - 34) -Aw 94 -Ah 22

    # Check "Служба главного инженера" (square box sits at top of control: ScreenX+14, ScreenY+8)
    $chkX = $chkSvc0.ScreenX + 14
    $chkY = $chkSvc0.ScreenY + 8
    [Console]::WriteLine("Click svc0 at ($chkX, $chkY); client=($($mSvc.ClientX), $($mSvc.ClientY), $($mSvc.ClientW)x$($mSvc.ClientH))")
    [Win32Helper]::LeftClick($chkX, $chkY)
    Start-Sleep -Milliseconds 350
    $cap2 = Capture-DialogPng -Metrics $mSvc -FileName "M01_S01_2_services.png"
    $coords["M01_S01_2_services.png"] = @{
        img_w = $cap2.width; img_h = $cap2.height
        target = Fix-ImgBox $btnSaveSvc $cap2
        secondary = Fix-ImgBox $chkSvc0 $cap2
        label = "Сохранить выбор"
    }

    # Click "Сохранить выбор"
    [Console]::WriteLine("Click Сохранить выбор at ($($btnSaveSvc.CenterX), $($btnSaveSvc.CenterY))")
    [Win32Helper]::LeftClick($btnSaveSvc.CenterX, $btnSaveSvc.CenterY)

    # 3. Main Menu (500 x 350)
    $wMain = Find-LoWindowByTitle -TitleSubstring "Формирование списка отсутствующих руководителей" -TimeoutSec 20
    Start-Sleep -Milliseconds 500
    $mMain = Get-DialogMetrics -WinEl $wMain -ModelW 500 -ModelH 350
    $btnFill = Map-ControlRect -Metrics $mMain -Ax 20 -Ay 76 -Aw 296 -Ah 30
    $cap3 = Capture-DialogPng -Metrics $mMain -FileName "M01_S02_main.png"
    $coords["M01_S02_main.png"] = @{
        img_w = $cap3.width; img_h = $cap3.height
        target = Fix-ImgBox $btnFill $cap3
        label = "Заполнить сведения об отсутствующих руководителях"
    }

    [Console]::WriteLine("[Step 2] MainMenu: Vis=($($mMain.VisX),$($mMain.VisY),$($mMain.VisW)x$($mMain.VisH)) Client=($($mMain.ClientX),$($mMain.ClientY),$($mMain.ClientW)x$($mMain.ClientH)) -> Click cmdFill ($($btnFill.CenterX),$($btnFill.CenterY))")
    [Win32Helper]::LeftClick($btnFill.CenterX, $btnFill.CenterY)

    # 4. BuildRangeFillDialog (615 x 345)
    $wRange = Find-LoWindowByTitle -TitleSubstring "Сведения об отсутствующих руководителях" -TimeoutSec 20
    Start-Sleep -Milliseconds 600
    $mRange = Get-DialogMetrics -WinEl $wRange -ModelW 615 -ModelH 345
    # Row 1 = Иванов Иван Иванович (rowY = 96 + 1*29 = 125)
    $btnAdd1 = Map-ControlRect -Metrics $mRange -Ax 8 -Ay 125 -Aw 13 -Ah 27
    $cap4 = Capture-DialogPng -Metrics $mRange -FileName "M01_S03_table.png"
    $coords["M01_S03_table.png"] = @{
        img_w = $cap4.width; img_h = $cap4.height
        target = Fix-ImgBox $btnAdd1 $cap4
        label = "+"
    }

    [Console]::WriteLine("[Step 3] RangeTable: Vis=($($mRange.VisX),$($mRange.VisY),$($mRange.VisW)x$($mRange.VisH)) Client=($($mRange.ClientX),$($mRange.ClientY),$($mRange.ClientW)x$($mRange.ClientH)) -> Click add1 ($($btnAdd1.CenterX),$($btnAdd1.CenterY))")
    [Win32Helper]::LeftClick($btnAdd1.CenterX, $btnAdd1.CenterY)

    # 5. ShowRangeAbsenceEditor (480 x 304)
    $wEd = Find-LoWindowByTitle -TitleSubstring "Период отсутствия и замещение" -TimeoutSec 15
    Start-Sleep -Milliseconds 500
    $mEd = Get-DialogMetrics -WinEl $wEd -ModelW 480 -ModelH 304
    $cap5 = Capture-DialogPng -Metrics $mEd -FileName "M01_S04_1_editor_empty.png"

    $fldFrom = Map-ControlRect -Metrics $mEd -Ax 122 -Ay 64 -Aw 340 -Ah 20
    $fldTo = Map-ControlRect -Metrics $mEd -Ax 122 -Ay 94 -Aw 340 -Ah 20
    $fldReason = Map-ControlRect -Metrics $mEd -Ax 122 -Ay 125 -Aw 340 -Ah 20
    $fldFio = Map-ControlRect -Metrics $mEd -Ax 122 -Ay 156 -Aw 340 -Ah 20
    $fldPos = Map-ControlRect -Metrics $mEd -Ax 122 -Ay 187 -Aw 340 -Ah 22
    $btnEdSave = Map-ControlRect -Metrics $mEd -Ax 321 -Ay 267 -Aw 67 -Ah 23

    $coords["M01_S04_1_editor_empty.png"] = @{
        img_w = $cap5.width; img_h = $cap5.height
        target = Fix-ImgBox $fldFrom $cap5
        label = "Поля периода и замещения"
    }

    # Fill fields cleanly inside LibreOffice dialog
    # DateField: click left edge of date box, select day digits via Home + Shift+Right+Right, type 21 / 25
    [Win32Helper]::LeftClick(($fldFrom.ScreenX + 12), $fldFrom.CenterY)
    Start-Sleep -Milliseconds 120
    [System.Windows.Forms.SendKeys]::SendWait("{HOME}+{RIGHT}+{RIGHT}21")
    Start-Sleep -Milliseconds 150

    [Win32Helper]::LeftClick(($fldTo.ScreenX + 12), $fldTo.CenterY)
    Start-Sleep -Milliseconds 120
    [System.Windows.Forms.SendKeys]::SendWait("{HOME}+{RIGHT}+{RIGHT}25")
    Start-Sleep -Milliseconds 150

    [Win32Helper]::LeftClick(($fldReason.ScreenX + 40), $fldReason.CenterY)
    Paste-FieldText "Отпуск"

    [Win32Helper]::LeftClick(($fldFio.ScreenX + 40), $fldFio.CenterY)
    Paste-FieldText "Петров Пётр Петрович"

    [Win32Helper]::LeftClick(($fldPos.ScreenX + 40), $fldPos.CenterY)
    Paste-FieldText "заместитель начальника цеха"

    $cap6 = Capture-DialogPng -Metrics $mEd -FileName "M01_S04_2_editor_filled.png"
    $coords["M01_S04_2_editor_filled.png"] = @{
        img_w = $cap6.width; img_h = $cap6.height
        target = Fix-ImgBox $btnEdSave $cap6
        label = "Сохранить"
    }

    [Console]::WriteLine("[Step 4] AbsenceEditor: Vis=($($mEd.VisX),$($mEd.VisY),$($mEd.VisW)x$($mEd.VisH)) Client=($($mEd.ClientX),$($mEd.ClientY),$($mEd.ClientW)x$($mEd.ClientH)) -> Click Save ($($btnEdSave.CenterX),$($btnEdSave.CenterY))")
    [Win32Helper]::LeftClick($btnEdSave.CenterX, $btnEdSave.CenterY)

    # 6. Range dialog refreshed -> Confirm button
    $wRange2 = Find-LoWindowByTitle -TitleSubstring "Сведения об отсутствующих руководителях" -TimeoutSec 15
    Start-Sleep -Milliseconds 700
    $mRange2 = Get-DialogMetrics -WinEl $wRange2 -ModelW 615 -ModelH 345
    $btnConfirm = Map-ControlRect -Metrics $mRange2 -Ax 344 -Ay 307 -Aw 199 -Ah 25
    $cap7 = Capture-DialogPng -Metrics $mRange2 -FileName "M01_S05_1_confirm.png"
    $coords["M01_S05_1_confirm.png"] = @{
        img_w = $cap7.width; img_h = $cap7.height
        target = Fix-ImgBox $btnConfirm $cap7
        label = "Подтвердить правильность внесения данных"
    }

    [Console]::WriteLine("[Step 5] RangeConfirm: Vis=($($mRange2.VisX),$($mRange2.VisY),$($mRange2.VisW)x$($mRange2.VisH)) Client=($($mRange2.ClientX),$($mRange2.ClientY),$($mRange2.ClientW)x$($mRange2.ClientH)) -> Click Confirm ($($btnConfirm.CenterX),$($btnConfirm.CenterY))")
    [Win32Helper]::LeftClick($btnConfirm.CenterX, $btnConfirm.CenterY)

    # 7. Confirmation MsgBox "Готово"
    $wDone = Find-LoWindowByTitle -TitleSubstring "Готово" -TimeoutSec 15
    Start-Sleep -Milliseconds 400
    $hwndDone = [IntPtr]$wDone.Current.NativeWindowHandle
    $visDone = [Win32Helper]::GetVisibleRect($hwndDone)
    $mDone = [PSCustomObject]@{
        Hwnd = $hwndDone
        VisX = $visDone.Left; VisY = $visDone.Top
        VisW = ($visDone.Right - $visDone.Left); VisH = ($visDone.Bottom - $visDone.Top)
        ClientX = $visDone.Left; ClientY = $visDone.Top; ClientW = ($visDone.Right - $visDone.Left); ClientH = ($visDone.Bottom - $visDone.Top)
        ScaleX = 1.0; ScaleY = 1.0
    }
    $cap8 = Capture-DialogPng -Metrics $mDone -FileName "M01_S05_2_done.png"
    # Find bottom OK button inside MsgBox (avoid title-bar Close X at top-right)
    $allBtns = $wDone.FindAll(
        [System.Windows.Automation.TreeScope]::Descendants,
        (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button))
    )
    $btnOkEl = $null
    foreach ($b in $allBtns) {
        try {
            $br = $b.Current.BoundingRectangle
            if (($br.Y - $cap8.visY) -gt 50) {
                $btnOkEl = $b
                break
            }
        } catch {}
    }
    if ($btnOkEl) {
        $okr = $btnOkEl.Current.BoundingRectangle
        $coords["M01_S05_2_done.png"] = @{
            img_w = $cap8.width; img_h = $cap8.height
            target = @{
                x = [int]($okr.X - $cap8.visX)
                y = [int]($okr.Y - $cap8.visY)
                w = [int]$okr.Width
                h = [int]$okr.Height
            }
            label = "ОК"
        }
    } else {
        $coords["M01_S05_2_done.png"] = @{
            img_w = $cap8.width; img_h = $cap8.height
            target = @{ x = [int]($cap8.width - 110); y = [int]($cap8.height - 52); w = 88; h = 32 }
            label = "ОК"
        }
    }

    $coordsJson = $coords | ConvertTo-Json -Depth 5
    [System.IO.File]::WriteAllText((Join-Path $OutDir "coords.json"), $coordsJson, (New-Object System.Text.UTF8Encoding($false)))
    Write-Output "Saved coords.json successfully!"
} finally {
    Get-Process -Name "*soffice*" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}
