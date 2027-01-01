# While the user shows a task: which field has the keyboard, and what is under the mouse, ten times a second.
# It only looks. The content of a password field is never read. It stops when Jarvis stops it, and by itself after six minutes.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -TypeDefinition @'
using System;using System.Runtime.InteropServices;
public static class JarvisMouse{
[StructLayout(LayoutKind.Sequential)]public struct P{public int X;public int Y;}
[DllImport("user32.dll")]public static extern bool GetCursorPos(out P p);
[DllImport("user32.dll")]public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr c);}
'@
try { [void][JarvisMouse]::SetThreadDpiAwarenessContext([IntPtr](-4)) } catch {}
$ae = [System.Windows.Automation.AutomationElement]
function Row($item,[bool]$read) {
    if ($null -eq $item) { return $null }
    $c = $item.Current
    $r = $c.BoundingRectangle
    if ($r.IsEmpty) { return $null }
    $name = [string]$c.Name
    if (!$name -and $c.LabeledBy) { $name = [string]$c.LabeledBy.Current.Name }
    if ($name.Length -gt 120) { $name = $name.Substring(0,120) }
    $value = $null
    if ($read -and !$c.IsPassword) {
        $pattern = $null
        if ($item.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern,[ref]$pattern)) {
            $value = [string]$pattern.Current.Value
            if ($value.Length -gt 500) { $value = $null }
        }
    }
    return ,@($name,$c.ControlType.ProgrammaticName.Replace('ControlType.',''),[int]$r.X,[int]$r.Y,[int]$r.Width,[int]$r.Height,[bool]$c.IsPassword,($item.GetRuntimeId() -join '.'),$value)
}
$until = (Get-Date).AddMinutes(6)
while ((Get-Date) -lt $until) {
    $focus = $null; $under = $null
    try {
        $p = New-Object JarvisMouse+P
        [void][JarvisMouse]::GetCursorPos([ref]$p)
        $under = Row ($ae::FromPoint((New-Object System.Windows.Point $p.X,$p.Y))) $false
    } catch {}
    # Last, so that this answer is as fresh as possible
    try { $focus = Row $ae::FocusedElement $true } catch {}
    [Console]::Out.WriteLine((ConvertTo-Json -Compress -Depth 4 -InputObject @{ focus = $focus; under = $under }))
    [Console]::Out.Flush()
    Start-Sleep -Milliseconds 90
}
