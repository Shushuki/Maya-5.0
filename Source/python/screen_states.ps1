# What is switched on, picked or filled in, in one window: the number that Windows gives a thing, and one word.
# Only looks, never presses. What stands in a field is not passed on, only whether there is something in it, and password fields are left out.
$ErrorActionPreference = 'Stop'
try {
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $ae = [System.Windows.Automation.AutomationElement]
    $win = $ae::FromHandle([IntPtr]([long]$env:JARVIS_HWND))
    $toggle = [System.Windows.Automation.TogglePattern]::ToggleStateProperty
    $picked = [System.Windows.Automation.SelectionItemPattern]::IsSelectedProperty
    $value = [System.Windows.Automation.ValuePattern]::ValueProperty
    $edit = [System.Windows.Automation.ControlType]::Edit
    $request = New-Object System.Windows.Automation.CacheRequest
    foreach ($p in $ae::ControlTypeProperty,$ae::IsPasswordProperty,$ae::RuntimeIdProperty,$toggle,$picked,$value) { $request.Add($p) }
    $request.Push()
    try {
        $shown = [System.Windows.Automation.PropertyCondition]::new($ae::IsOffscreenProperty,$false)
        $items = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants,$shown)
    } finally { $request.Pop() }
    $rows = @{}
    foreach ($item in $items) {
        if ($rows.Count -ge 500) { break }
        if ($item.Cached.IsPassword) { continue }
        $word = ''
        $t = $item.GetCachedPropertyValue($toggle,$true)
        $s = $item.GetCachedPropertyValue($picked,$true)
        if ($t -is [System.Windows.Automation.ToggleState]) { $word = @{ On='on'; Off='off'; Indeterminate='partly on' }[[string]$t] }
        elseif ($s -is [bool]) { if ($s) { $word = 'picked' } }
        elseif ($item.Cached.ControlType -eq $edit) {
            $v = $item.GetCachedPropertyValue($value,$true)
            if ($v -is [string]) { $word = if ($v) { 'filled in' } else { 'empty' } }
        }
        if ($word) { $rows[($item.GetRuntimeId() -join '.')] = $word }
    }
    ConvertTo-Json -Compress -InputObject $rows
} catch { 'unavailable' }
