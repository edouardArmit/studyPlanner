@echo off
set ROOT=%~dp0..
set DIST=%ROOT%\dist\StudyPlanGenerator-Windows
if exist "%DIST%" rmdir /s /q "%DIST%"
mkdir "%DIST%\app" "%DIST%\data" "%DIST%\templates"

xcopy /E /I "%ROOT%\apps\desktop\dist" "%DIST%\app\ui"
xcopy /E /I "%ROOT%\services\planner-api\app" "%DIST%\app\planner-api\app\"
copy "%ROOT%\services\planner-api\requirements.txt" "%DIST%\app\planner-api\"

python -m venv "%DIST%\venv"
"%DIST%\venv\Scripts\pip" install -q -r "%ROOT%\services\planner-api\requirements.txt"

echo @echo off > "%DIST%\StudyPlanGenerator.bat"
echo set DIR=%%~dp0 >> "%DIST%\StudyPlanGenerator.bat"
echo set PYTHONPATH=%%DIR%%app\planner-api >> "%DIST%\StudyPlanGenerator.bat"
echo set STUDYPLAN_DATABASE_URL=sqlite:///%%DIR%%data\studyplanner.db >> "%DIST%\StudyPlanGenerator.bat"
echo start http://127.0.0.1:8787 >> "%DIST%\StudyPlanGenerator.bat"
echo "%%DIR%%venv\Scripts\python" -m uvicorn app.main:app --host 127.0.0.1 --port 8787 --app-dir "%%DIR%%app\planner-api" >> "%DIST%\StudyPlanGenerator.bat"

echo Packaged to %DIST%
