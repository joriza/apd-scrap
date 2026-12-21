@echo off
REM Reporte diario local (respaldo del cron de GitHub): modo lectura
REM stateless, genera el PDF de Merlo y lo envia por Telegram a las 22:00 AR.
REM Tarea programada de Windows: "APD reporte diario local".
REM No persiste nada en la base de datos.

cd /d D:\Desarrollo\apd-scrap
call venv\Scripts\activate.bat
python main.py --lectura --enviar -d merlo >> reporte_diario_local.log 2>&1
