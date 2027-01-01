# Lists the buttons, fields and texts Windows knows in one window, or presses one of them that the user said yes to.
# Only a window handle, a mode, an element number and its name reach this fixed script.
$ErrorActionPreference = 'Stop'
try {
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $ae = [System.Windows.Automation.AutomationElement]
    $win = $ae::FromHandle([IntPtr]([long]$env:JARVIS_HWND))
    function Row($item) {
        $c = $item.Cached
        $r = $c.BoundingRectangle
        if ($r.IsEmpty -or $r.Width -lt 2 -or $r.Height -lt 2) { return $null }
        $name = [string]$c.Name
        if ($name.Length -gt 300) { $name = $name.Substring(0,300) }
        return ,@($name,$c.ControlType.ProgrammaticName.Replace('ControlType.',''),[int]$r.X,[int]$r.Y,[int]$r.Width,[int]$r.Height,[bool]$c.IsPassword,[bool]$c.IsEnabled,($item.GetRuntimeId() -join '.'))
    }
    $request = New-Object System.Windows.Automation.CacheRequest
    foreach ($p in 'NameProperty','ControlTypeProperty','BoundingRectangleProperty','IsPasswordProperty','IsEnabledProperty','IsOffscreenProperty','RuntimeIdProperty') { $request.Add($ae::$p) }
    $request.Push()
    try {
        if ($env:JARVIS_MODE -eq 'focus') {
            $items = @($ae::FocusedElement)
        } else {
            $shown = [System.Windows.Automation.PropertyCondition]::new($ae::IsOffscreenProperty,$false)
            $items = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants,$shown)
        }
    } finally { $request.Pop() }
    if ($env:JARVIS_MODE -eq 'press') {
        foreach ($item in $items) {
            if (($item.GetRuntimeId() -join '.') -ne $env:JARVIS_ID) { continue }
            if (([string]$item.Current.Name).Trim() -ne $env:JARVIS_NAME -or !$item.Current.IsEnabled -or $item.Current.IsPassword) { 'changed'; return }
            $pattern = $null
            if ($item.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)) {
                # A button that opens a dialog may not return before the dialog is closed.
                [Console]::Out.WriteLine('pressing'); [Console]::Out.Flush()
                $pattern.Invoke(); 'pressed'; return
            }
            if ($item.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)) { $pattern.Toggle(); 'pressed'; return }
            if ($item.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pattern)) { $pattern.Select(); 'pressed'; return }
            if ($item.TryGetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern,[ref]$pattern)) { $pattern.Expand(); 'pressed'; return }
            'mouse'; return
        }
        'changed'; return
    }
    $w = $win.Current.BoundingRectangle
    $rows = New-Object System.Collections.ArrayList
    foreach ($item in $items) {
        if ($rows.Count -ge 500) { break }
        $row = Row $item
        if ($row) { [void]$rows.Add($row) }
    }
    ConvertTo-Json -Compress -Depth 4 -InputObject @{ window = @([int]$w.X,[int]$w.Y,[int]$w.Width,[int]$w.Height); items = $rows }
} catch { 'unavailable' }
