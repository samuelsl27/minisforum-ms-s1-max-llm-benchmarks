@echo off
rem Builds gufo v0.41.0 from an audited source clone (C:\Gufo\fuente\gufo-v0.41.0), with Loom and without NPU support (no IRON).
rem Tools live in C:\Gufo\herramientas (see 02_build_tools.ps1). Environment variables are set ONLY for this process.
rem Usage: 03_build_gufo.bat [jobs]   (default 16 jobs; the published run used 8 jobs at low priority, about 30 min)
setlocal EnableExtensions
set "GUFO=C:\Gufo"
set "SRC=%GUFO%\fuente\gufo-v0.41.0"
set "TOOLS=%GUFO%\herramientas"
set "JOBS=%~1"
if "%JOBS%"=="" set "JOBS=16"
echo %date% %time% build starts (%JOBS% jobs)

set "HIP_PATH=%TOOLS%\TheRock\build"
set "VCPKG_ROOT=%TOOLS%\vcpkg"
set "VCPKG_DISABLE_METRICS=1"
set "PY312=%TOOLS%\py312\Scripts\python.exe"
set "PATH=%TOOLS%\cmake\cmake-4.5.1-windows-x86_64\bin;%TOOLS%\ninja;%TOOLS%\py312\Scripts;%PATH%"
set "CMAKE_BUILD_PARALLEL_LEVEL=%JOBS%"
rem Rust: the repo's rust-toolchain.toml selects 1.100.1 (installed separately; the default toolchain is unchanged)

rem 1) SDK header patch (audited: tools\windows\patch_sdk_math.py). Backs up the two headers first.
set "INC=%HIP_PATH%\lib\llvm\lib\clang\24\include"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmm"') do set "TS=%%t"
set "BACKUP=%GUFO%\backup\%TS%_therock_headers"
if not exist "%BACKUP%" (
  mkdir "%BACKUP%"
  copy /y "%INC%\__clang_hip_cmath.h" "%BACKUP%\" >nul
  copy /y "%INC%\__clang_cuda_math_forward_declares.h" "%BACKUP%\" >nul
  echo Original path: %INC%> "%BACKUP%\README.txt"
)
"%PY312%" -I "%SRC%\tools\windows\patch_sdk_math.py" "%HIP_PATH%" || exit /b 1

rem 2) Configure and build (preset windows-release; every extension in extensions.lock, Loom included)
cd /d "%SRC%" || exit /b 1
call "%SRC%\tools\windows\vs-env.cmd" cmake --preset windows-release ^
  "-DXRT_DIR=%TOOLS%\xrt\xrt_sdk\xrt\share\cmake\XRT" ^
  "-DPython3_EXECUTABLE=%PY312%" || exit /b 1
call "%SRC%\tools\windows\vs-env.cmd" cmake --build --preset windows-release -j %JOBS% || exit /b 1

rem 3) Basic check (no GPU needed): version
"%SRC%\build\windows-release\gufo.exe" --version
echo %date% %time% build finished
endlocal
