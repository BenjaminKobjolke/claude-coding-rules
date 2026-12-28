@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0.."
if errorlevel 1 exit /b 1
set "TIMING_REPORT=build\diagnostics\gradle-task-timing.txt"
set "TIMING_READY=1"
set "TIMING_ENABLED=0"
setlocal EnableDelayedExpansion
if "!TICKETS_GRADLE_TASK_TIMING!"=="1" (endlocal & set "TIMING_ENABLED=1") else endlocal
echo ========================================
echo  Flutter Project - Build Debug APK
echo ========================================
echo.
where fvm >nul 2>nul
if errorlevel 1 (
    echo ERROR: FVM is not installed or not in PATH
    echo Please install FVM first: https://fvm.app/documentation/getting-started/installation
    popd
    exit /b 1
)
if "%TIMING_ENABLED%"=="1" (
    rem DEL would delete files inside a directory at the report path.
    if not exist "%TIMING_REPORT%\" if exist "%TIMING_REPORT%" del /q "%TIMING_REPORT%" >nul 2>nul
    if exist "%TIMING_REPORT%" set "TIMING_READY=0"
)
echo Building debug APK...
echo.
call fvm flutter build apk --debug
set "BUILD_RESULT=%ERRORLEVEL%"
if "%TIMING_ENABLED%"=="1" call :timing
if not "%BUILD_RESULT%"=="0" (
    echo Build failed!
    popd
    exit /b 1
)
echo.
echo Build successful!
echo Debug APK location:
echo build\app\outputs\flutter-apk\app-debug.apk
popd
exit /b 0

:timing
if "%TIMING_READY%"=="0" (
    echo WARNING: Previous task timing report could not be cleared; summary omitted.
    exit /b 0
)
if not exist "%TIMING_REPORT%" (
    echo WARNING: No task timing report was produced by this invocation.
    exit /b 0
)
type "%TIMING_REPORT%" 2>nul
if errorlevel 1 echo WARNING: Task timing report could not be read.
exit /b 0
