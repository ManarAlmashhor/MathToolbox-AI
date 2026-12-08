$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
$image = New-Object Drawing.Bitmap(1100, 700)
$gfx = [Drawing.Graphics]::FromImage($image)
$gfx.Clear([Drawing.Color]::White)
$gfx.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$font = New-Object Drawing.Font("Segoe UI", 32)
$lines = @("CS301 Integration Exercise", "Method: Simpson 1/3", "f(x) = x * x", "Lower bound: 0", "Upper bound: 2", "Subintervals: 4")
for ($i = 0; $i -lt $lines.Count; $i++) {
    $gfx.DrawString($lines[$i], $font, [Drawing.Brushes]::Black, 65, (52+85*$i))
}
$gfx.Dispose()
$image.Save((Join-Path $PSScriptRoot "simpson_exercise.png"), [Drawing.Imaging.ImageFormat]::Png)
$image.Dispose()

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesisStream,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() |
    Where-Object { $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and
                    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation' + [char]96 + '1' } |
    Select-Object -First 1
$synth = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::new()
$synth.Voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices |
    Where-Object Language -eq "en-US" | Select-Object -First 1
$op = $synth.SynthesizeTextToStreamAsync("Use bisection for x cubed minus x minus two. Between one and two. Tolerance zero point zero zero one.")
$task = $asTask.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($op))
$audio = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($task.GetAwaiter().GetResult())
$target = [IO.File]::Create((Join-Path $PSScriptRoot "bisection_exercise.wav"))
try { $audio.CopyTo($target) } finally { $target.Dispose(); $audio.Dispose(); $synth.Dispose() }
