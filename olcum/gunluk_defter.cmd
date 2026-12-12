@echo off
rem Görev Zamanlayıcı bunu her iş günü 19:00'da çalıştırır (görev adı: YatirimPaneliDefter).
cd /d "%~dp0.."
set PYTHONUTF8=1
echo ===== %date% %time% >> "olcum\gunluk_defter.log"
"C:\Users\ozanalp\AppData\Local\Programs\Python\Python314\python.exe" -m olcum.gunluk_defter >> "olcum\gunluk_defter.log" 2>&1
