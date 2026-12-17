param(
    [string]$ModuleId = "M01"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech

$Root = "C:\Users\1111\3in1_docs"
$SpecPath = Join-Path $Root "docs\docs_spec.json"
$DictPath = Join-Path $Root "docs\pronunciation_dict.json"
$OutDir = Join-Path $Root "sandbox\_audio\$ModuleId"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$spec = Get-Content -LiteralPath $SpecPath -Encoding UTF8 -Raw | ConvertFrom-Json
$dict = Get-Content -LiteralPath $DictPath -Encoding UTF8 -Raw | ConvertFrom-Json

# Collect all pronunciation pairs
$pairs = @()
foreach ($catProp in $dict.categories.PSObject.Properties) {
    foreach ($item in $catProp.Value) {
        $pairs += [PSCustomObject]@{
            Term = [string]$item.term
            Spoken = ([string]$item.spoken) -replace ([string][char]0x0301), ""
        }
    }
}
$pairs = $pairs | Sort-Object { $_.Term.Length } -Descending

function Normalize-TtsText {
    param([string]$Text, $Pairs)
    $result = $Text
    foreach ($p in $Pairs) {
        $t = $p.Term
        $s = $p.Spoken
        $escaped = [regex]::Escape($t)
        # Word-like boundaries supporting Cyrillic and Latin; preserve case sensitivity for abbreviations
        $pattern = "(?<![\p{L}\p{N}_])$escaped(?![\p{L}\p{N}_])"
        $result = [regex]::Replace($result, $pattern, $s)
    }
    # Clean up remaining typographic symbols and grammar edge cases for smooth Russian TTS reading
    $result = $result -replace "на назначение исполняющий обязанности", "на назначение исполняющего обязанности"
    $result = $result -replace "полное фамилию, имя, отчество", "полные фамилию, имя, отчество"
    $result = $result -replace "→", ", затем "
    $result = $result -replace "«|»", ""
    $result = $result -replace "\s+—\s+", " — "
    return $result
}

$module = $spec.modules | Where-Object { $_.module_id -eq $ModuleId } | Select-Object -First 1
if (-not $module) {
    throw "Module $ModuleId not found in docs_spec.json"
}

$ffprobe = (Get-Command ffprobe -ErrorAction SilentlyContinue).Source
if (-not $ffprobe) {
    $ffmpegDir = Split-Path -Parent (Get-Command ffmpeg).Source
    $ffprobe = Join-Path $ffmpegDir "ffprobe.exe"
}

$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $synth.SelectVoice("Microsoft Irina Desktop")
    $synth.Rate = 0
    $synth.Volume = 100

    $durations = @{}
    foreach ($step in $module.steps) {
        $sid = [string]$step.step_id
        $rawText = [string]$step.voiceover
        $ttsText = Normalize-TtsText -Text $rawText -Pairs $pairs
        $wavPath = Join-Path $OutDir "$sid.wav"

        $synth.SetOutputToWaveFile($wavPath)
        $synth.Speak($ttsText)
        $synth.SetOutputToNull()

        $durOut = & $ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 $wavPath
        $dur = [double]::Parse($durOut.Trim(), [System.Globalization.CultureInfo]::InvariantCulture)
        $durations[$sid] = [PSCustomObject]@{
            step_id = $sid
            wav_path = $wavPath
            duration_sec = [math]::Round($dur, 3)
            tts_text = $ttsText
        }
        Write-Output ("[$sid] {0:N2}s | {1}" -f $dur, $ttsText)
    }

    $durJsonPath = Join-Path $OutDir "durations.json"
    $jsonStr = $durations | ConvertTo-Json -Depth 4
    [System.IO.File]::WriteAllText($durJsonPath, $jsonStr, (New-Object System.Text.UTF8Encoding($false)))
    Write-Output "Saved durations to $durJsonPath"
} finally {
    $synth.Dispose()
}
