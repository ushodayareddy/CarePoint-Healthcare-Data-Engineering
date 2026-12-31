@echo off
setlocal
cd /d "%~dp0"
if not exist Evidence\Jyothsna mkdir Evidence\Jyothsna
echo Running CarePoint Missions A, B and F. Please wait for the pipeline result...
python -m src.quality.jyothsna_pipeline > Evidence\Jyothsna\windows_pipeline_run.txt 2>&1
if errorlevel 1 (
  type Evidence\Jyothsna\windows_pipeline_run.txt
  echo Pipeline failed. Read the log before proceeding.
  exit /b 1
)
type Evidence\Jyothsna\windows_pipeline_run.txt
echo Running independent quality and review regression tests. Please wait...
python -m unittest discover -s tests -p "test_jyothsna_quality.py" -v > Evidence\Jyothsna\windows_automated_tests.txt 2>&1
if errorlevel 1 (
  type Evidence\Jyothsna\windows_automated_tests.txt
  echo Testing failed. Read the log before committing.
  exit /b 1
)
type Evidence\Jyothsna\windows_automated_tests.txt
echo COMPLETE - Source handoff ready. Warehouse integration and reconciliation remain pending.
exit /b 0
