@echo off
rem Starts gufo (built from source) as an OpenAI-compatible server on 127.0.0.1:8080 with Qwen4 35B-A3B UD-Q4_K_XL.
rem Usage: gufo-server.bat [mtp|dflash2] [context] [sessions] [reasoning budget] [max tokens]
rem   default: mtp 1048576 1   (1M context fits only 1 request at a time on a 64 GB GPU allocation)
rem   alternative with 4 parallel requests: mtp 262144 4
rem   reasoning budget: max reasoning tokens per answer, default 8192; -1 = no cap. It stops Qwen4 from reasoning in circles
rem     (README section 9). Without a cap: mtp 1048576 1 -1
rem   max tokens: total tokens per answer (reasoning, text and tool calls), default 32768; -1 = no limit. It ends the loops that the
rem     reasoning budget does not see. A max_tokens sent in the request wins.
rem Safety choices (see docs\original-notes-es\gufo-security-audit.md):
rem   - explicit --host 127.0.0.1 (the HOST variable cannot change it); no --mmproj (no vision, so no image_url downloads)
rem   - GUFO_EXTENSIONS_DIR points to an empty folder: no extension DLLs are loaded
rem   - HF_TOKEN / OPENAI_API_KEY / HOST / PORT are cleared for this process
rem   - the server has no API key and allows CORS *: run it only while you use it
rem Do not run it while LM Studio has a model loaded: both compete for the same GPU memory.
setlocal EnableExtensions
set "EXE=C:\Gufo\fuente\gufo-v0.41.0\build\windows-release\gufo.exe"
set "MOD=C:\Gufo\modelos\Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
set "DRAFT=C:\Gufo\modelos\Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf"
set "MODE=%~1"
if "%MODE%"=="" set "MODE=mtp"
set "CTX=%~2"
if "%CTX%"=="" set "CTX=1048576"
set "SES=%~3"
if "%SES%"=="" set "SES=1"
set "CAP=%~4"
if "%CAP%"=="" set "CAP=8192"
set "MAXTOK=%~5"
if "%MAXTOK%"=="" set "MAXTOK=32768"
set "GUFO_EXTENSIONS_DIR=C:\Gufo\extensiones-vacia"
if not exist "%GUFO_EXTENSIONS_DIR%" mkdir "%GUFO_EXTENSIONS_DIR%"
set "HOST="
set "PORT="
set "HF_TOKEN="
set "OPENAI_API_KEY="
if not exist "%EXE%" (echo %EXE% not found: build it first with 03_build_gufo.bat & exit /b 1)
if /i "%MODE%"=="dflash2" (
  set SPEC=--speculative dflash2 --dflash-model "%DRAFT%"
) else (
  set "SPEC=--speculative mtp"
)
echo gufo %MODE%, context %CTX%, sessions %SES%, reasoning budget %CAP%, max tokens per answer %MAXTOK%, http://127.0.0.1:8080/v1
"%EXE%" serve --host 127.0.0.1 --port 8080 llm --model "%MOD%" --context %CTX% --sessions %SES% --reasoning-budget %CAP% --max-tokens %MAXTOK% %SPEC%
endlocal
