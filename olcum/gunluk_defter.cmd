@echo off
rem Akşam defterini elle çalıştırmak için. Görev Zamanlayıcı bunu değil, pencere açmadan
rem pythonw.exe -m olcum.aksam_gorevi komutunu çağırır (kurulum: olcum\gorev_kur.ps1).
rem Hedef akşam zaten tamamlandıysa hiçbir şey yapmaz; yeniden çalıştırmak için: gunluk_defter.cmd --zorla
cd /d "%~dp0.."
set PYTHONUTF8=1
"C:\Users\ozanalp\AppData\Local\Programs\Python\Python314\python.exe" -m olcum.aksam_gorevi %*
