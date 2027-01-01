# Reads the text in one picture with the text recognition of Windows. The picture comes in as base64 and is never written to disk.
# Gives back [[[word, x, y, width, height], ...], ...], one list for each line.
$ErrorActionPreference = 'Stop'
try {
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
    $reader = New-Object System.IO.StreamReader ([Console]::OpenStandardInput())
    $raw = [Convert]::FromBase64String($reader.ReadLine())
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
    $null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime]
    $null = [Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
    $asTask = @([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
    function Wait-Result($work,$type) {
        $t = $asTask.MakeGenericMethod($type).Invoke($null,@($work))
        [void]$t.Wait(6000)
        return $t.Result
    }
    $memory = New-Object System.IO.MemoryStream (,$raw)
    $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($memory)
    $decoder = Wait-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Wait-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
    $result = Wait-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $lines = New-Object System.Collections.ArrayList
    foreach ($line in $result.Lines) {
        $words = New-Object System.Collections.ArrayList
        foreach ($word in $line.Words) {
            $b = $word.BoundingRect
            [void]$words.Add(@([string]$word.Text,[int]$b.X,[int]$b.Y,[int]$b.Width,[int]$b.Height))
        }
        [void]$lines.Add($words)
    }
    ConvertTo-Json -Compress -Depth 5 -InputObject $lines
} catch { '[]' }
