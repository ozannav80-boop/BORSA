# Akşam defteri görevini (YatirimPaneliDefter) kurar ya da günceller. Proje klasöründe bir kez:
#   powershell -ExecutionPolicy Bypass -File olcum\gorev_kur.ps1
#
# Ne değişti (15.12.2026, eski görev cmd.exe ile konsol penceresi açıyordu ve ^C ile kesildi):
#   - pythonw.exe ile pencere açmadan çalışır (kapatılacak / Ctrl+C alacak pencere yok).
#   - Her gün 19:00'dan başlayarak her saat ve oturum açılınca (5 dk sonra) tetiklenir. olcum/aksam_gorevi.py hedef
#     akşam (son iş günü 19:00) tamamlandıysa hemen çıkar; tamamlanmadıysa (yarıda kaldı, bilgisayar kapalıydı) çalışır.
#   - Kaçırılan tetikleme bilgisayar açılınca çalışır (StartWhenAvailable). Aynı anda ikinci kopya başlamaz.
#   - Yalnızca oturum açıkken çalışır (Interactive): git gönderimi kullanıcının kayıtlı GitHub bilgisini kullanır.
param(
    [string]$Python = "C:\Users\ozanalp\AppData\Local\Programs\Python\Python314\pythonw.exe",
    [string]$Ad = "YatirimPaneliDefter"
)
$ErrorActionPreference = "Stop"
$kok = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path $Python)) { throw "pythonw.exe bulunamadı: $Python" }

$eylem = New-ScheduledTaskAction -Execute $Python -Argument "-X utf8 -m olcum.aksam_gorevi" -WorkingDirectory $kok
$saatlik = New-ScheduledTaskTrigger -Daily -At 19:00
$tekrar = New-ScheduledTaskTrigger -Once -At 19:00 -RepetitionInterval (New-TimeSpan -Hours 1) -RepetitionDuration (New-TimeSpan -Hours 24)
$tekrar.Repetition.StopAtDurationEnd = $false   # gün sonunda süren çalışmayı kesme
$saatlik.Repetition = $tekrar.Repetition
$oturum = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$oturum.Delay = "PT5M"
$ayar = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew
$kim = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $Ad -Action $eylem -Trigger $saatlik, $oturum -Settings $ayar -Principal $kim -Force `
    -Description "Yatirim paneli aksam defteri: olcum/aksam_gorevi.py (pencere acmaz, tamamlanmayan aksami yeniden dener)" | Out-Null
Get-ScheduledTask -TaskName $Ad | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime, LastRunTime, LastTaskResult
