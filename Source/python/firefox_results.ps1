# Read accessible level-three links in the foreground Firefox document.
# This script never types, changes focus or launches a browser.
$ErrorActionPreference = 'Stop'
try {
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $handle = [IntPtr]([long]$env:JARVIS_HWND)
    $index = [int]$env:JARVIS_INDEX
    if ($index -lt 1 -or $index -gt 10) { return 'unclear' }
    $win = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
    $proc = Get-Process -Id $win.Current.ProcessId
    if ($proc.ProcessName -ne 'firefox' -or $win.Current.ClassName -ne 'MozillaWindowClass') { return 'missing' }
    $ae = [System.Windows.Automation.AutomationElement]
    $tree = [System.Windows.Automation.TreeScope]::Descendants
    function Read-Value($item) {
        $pattern = $null
        if ($item.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern,[ref]$pattern)) {
            return $pattern.Current.Value
        }
        return ''
    }
    function Match-Control($control) {
        return [System.Windows.Automation.PropertyCondition]::new($ae::ControlTypeProperty,$control)
    }
    $address = $win.FindFirst($tree,[System.Windows.Automation.PropertyCondition]::new($ae::AutomationIdProperty,'urlbar-input'))
    $docs = $win.FindAll($tree,(Match-Control ([System.Windows.Automation.ControlType]::Document)))
    $doc = $null
    foreach ($item in $docs) {
        if ($item.Current.IsOffscreen) { continue }
        $url = Read-Value $item
        if (!$url -and $null -ne $address) { $url = Read-Value $address }
        if ($url -match '^(?:https://)?(?:www\.)?google\.(?:com|no)/search\?') {
            $doc = $item
            break
        }
    }
    if (!$doc) { return 'unavailable' }
    $links = $doc.FindAll($tree,(Match-Control ([System.Windows.Automation.ControlType]::Hyperlink)))
    $found = @{}
    $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
    function Is-Heading($item) {
        if (!$item) { return $false }
        $level = $item.GetCurrentPropertyValue($ae::HeadingLevelProperty)
        return ([string]$level -in @('Level3','80053','3'))
    }
    foreach ($link in $links) {
        if (!$link.Current.IsEnabled -or !$link.Current.Name) { continue }
        $target = Read-Value $link
        if ($target -notmatch '^https?://' -or $target -match '(?i)googleadservices|doubleclick|/aclk\?|/pagead/|google\.(no|com)/search\?') { continue }
        if ($found.ContainsKey($target)) { continue }
        $heading = (Is-Heading $link) -or (Is-Heading ($walker.GetParent($link)))
        if (!$heading) {
            foreach ($child in $link.FindAll($tree,[System.Windows.Automation.Condition]::TrueCondition)) {
                if (Is-Heading $child) { $heading = $true; break }
            }
        }
        if (!$heading) { continue }
        $found[$target]=$true
        if ($found.Count -ne $index) { continue }
        if ($doc.Current.IsOffscreen -or (Read-Value $link) -ne $target) { return 'changed' }
        $focus = $ae::FocusedElement
        while ($null -ne $focus -and $focus.Current.NativeWindowHandle -ne $handle.ToInt64()) {
            $focus = $walker.GetParent($focus)
        }
        if (!$focus) { return 'changed' }
        $invoke = $link.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
        $invoke.Invoke()
        return 'opened'
    }
    if (!$found.Count) { return 'unavailable' }
    return 'absent'
} catch {
    return 'unavailable'
}
