@echo off
REM Backup semanal de la BD APD: genera dump SQL comprimido y lo pushea
REM al repo privado joriza/apd-backup SOLO si la base de datos cambio.
REM Registrado en el Programador de tareas de Windows como "APD backup semanal".

cd /d D:\Desarrollo\apd-scrap
call venv\Scripts\activate.bat
python -m apd_scrap.database.backup --push >> backups\rutina.log 2>&1
