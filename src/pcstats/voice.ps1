# Opens a new chat in the Claude app and presses its voice button. Claude has no
# link or shortcut for voice, so this finds the button by name through Windows'
# accessibility interface. Prints one word, voice.py says what they mean.
#   -DryRun    does everything but press the button
param([switch]$DryRun, [int]$TimeoutS = 25)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes

$Auto = [System.Windows.Automation.AutomationElement]
$Tree = [System.Windows.Automation.TreeScope]
$Kind = [System.Windows.Automation.ControlType]
$InvokeId = [System.Windows.Automation.InvokePattern]::Pattern
$ValueId = [System.Windows.Automation.ValuePattern]::Pattern

function New-Match($property, $value) {
    New-Object System.Windows.Automation.PropertyCondition($property, $value)
}

function Get-ClaudeWindow {
    # Claude Code is called claude.exe too, only the app is in WindowsApps
    $ids = @(Get-Process claude -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -like '*\WindowsApps\Claude_*' } | ForEach-Object { $_.Id })
    $Auto::RootElement.FindAll($Tree::Children, (New-Match $Auto::ClassNameProperty 'Chrome_WidgetWin_1')) |
        Where-Object { $ids -contains $_.Current.ProcessId }
}

function Find-Button($window, $name) {
    $both = New-Object System.Windows.Automation.AndCondition(
        (New-Match $Auto::ControlTypeProperty $Kind::Button), (New-Match $Auto::NameProperty $name))
    $window.FindFirst($Tree::Descendants, $both)
}

function Test-NewChat($window) {
    foreach ($page in $window.FindAll($Tree::Descendants, (New-Match $Auto::ControlTypeProperty $Kind::Document))) {
        $value = $null
        if ($page.TryGetCurrentPattern($ValueId, [ref]$value) -and
            $value.Current.Value -match '^https://claude\.ai/new([?#]|$)') { return $true }
    }
    $false
}

foreach ($window in Get-ClaudeWindow) {
    if (Find-Button $window 'End call') { 'busy'; return }
}

Start-Process 'claude://claude.ai/new'
$end = (Get-Date).AddSeconds($TimeoutS)
$opened = $false
while ((Get-Date) -lt $end) {
    Start-Sleep -Milliseconds 400
    try {
        foreach ($window in Get-ClaudeWindow) {
            if (-not (Test-NewChat $window)) { continue }
            $opened = $true
            $button = Find-Button $window 'Use voice mode'
            if ($button -and $button.Current.IsEnabled) {
                if ($DryRun) { 'ready'; return }
                $button.GetCurrentPattern($InvokeId).Invoke()
                'started'
                return
            }
        }
    } catch [System.Windows.Automation.ElementNotAvailableException] {
        # the page changed while we were looking, look again
    }
}
if ($opened) { 'nobutton' } else { 'nochat' }
