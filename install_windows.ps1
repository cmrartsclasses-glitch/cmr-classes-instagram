$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Python 3 is required. Install it from python.org and enable Add Python to PATH.' }
python -m venv .venv
& "$Root\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$Root\.venv\Scripts\python.exe" -m pip install -r requirements.txt
if (-not (Test-Path "$Root\.env")) { Copy-Item "$Root\.env.example" "$Root\.env"; Write-Host 'Created .env. Edit it before publishing.' }
$Python = "$Root\.venv\Scripts\python.exe"
$DailyName = 'CMR CLASSES Daily Instagram Post'
$DailyAction = New-ScheduledTaskAction -Execute $Python -Argument "`"$Root\cmr_bot.py`" run" -WorkingDirectory $Root
$DailyTrigger = New-ScheduledTaskTrigger -Daily -At 9:00AM
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $DailyName -Action $DailyAction -Trigger $DailyTrigger -Settings $Settings -Description 'Generate and, when enabled, publish one CMR CLASSES Instagram post using local Ollama.' -Force | Out-Null
$WeeklyName = 'CMR CLASSES Weekly Report'
$WeeklyAction = New-ScheduledTaskAction -Execute $Python -Argument "`"$Root\cmr_bot.py`" report" -WorkingDirectory $Root
$WeeklyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 6:00PM
Register-ScheduledTask -TaskName $WeeklyName -Action $WeeklyAction -Trigger $WeeklyTrigger -Settings $Settings -Description 'Create a local CMR CLASSES weekly publishing report.' -Force | Out-Null
Write-Host "Installed scheduled tasks: $DailyName and $WeeklyName"
Write-Host 'IMPORTANT: Tasks run on this Windows PC. The PC, internet and Ollama must be available.'
Write-Host 'Publishing stays disabled until PUBLISH_ENABLED=true is set in .env.'
