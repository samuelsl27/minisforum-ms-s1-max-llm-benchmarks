# Downloads and prepares the tools needed to build gufo v0.41.0 from source, all inside C:\Gufo\herramientas.
# It does not change system environment variables (no setx): the build script sets them only for its own process.
# Every download is checked against its published SHA-256.
# A Python 3.12 venv at C:\Gufo\herramientas\py312 is also expected by 03_build_gufo.bat (create it with: uv venv -p 3.12 C:\Gufo\herramientas\py312).
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File 02_build_tools.ps1
$ErrorActionPreference = 'Stop'
$dl = 'C:\Gufo\descargas'
$tools = 'C:\Gufo\herramientas'
New-Item -ItemType Directory -Force $dl, $tools | Out-Null
function Write-Line($t) { Write-Output ("{0}  {1}" -f (Get-Date -Format 'HH:mm:ss'), $t) }

# name, url, published sha256 (source: GitHub API or gufo v0.41.0 BUILD-WINDOWS.md)
$files = @(
  @('cmake-4.5.1-windows-x86_64.zip', 'https://github.com/Kitware/CMake/releases/download/v4.5.1/cmake-4.5.1-windows-x86_64.zip',
    'bfe6eadb245dc8213e0d3feea316b520cb2aae92f5667ffd76059ba6b05c430c'),
  @('ninja-win-1.13.2.zip', 'https://github.com/ninja-build/ninja/releases/download/v1.13.2/ninja-win.zip',
    '07fc8261b42b20e71d1720b39068c2e14ffcee6396b76fb7a795fb460b78dc65'),
  @('xrt_windows_sdk-2.21.75.zip', 'https://github.com/Xilinx/XRT/releases/download/2.21.75/xrt_windows_sdk.zip',
    'ccc244c2c423588972ade76142cdc01049477aaa39a35be97e782b97eb7c5295'),
  @('therock-dist-windows-gfx1151-10.1.0.tar.gz', 'https://stable.repo.amd.com/rocm/core/tarball/therock-dist-windows-gfx1151-10.1.0.tar.gz',
    '42698635d66eee273fd0ef580b68494aa2363a4fa6cf733db7806438863a8136')
)
foreach ($f in $files) {
  $name, $url, $sha = $f
  $dest = Join-Path $dl $name
  Write-Line "downloading $name"
  & curl.exe -L --fail --retry 5 --retry-delay 10 -C - -s -S -o $dest $url
  if ($LASTEXITCODE -ne 0) { throw "curl failed ($LASTEXITCODE) on $name" }
  $h = (Get-FileHash -Algorithm SHA256 $dest).Hash.ToLower()
  if ($h -ne $sha) { throw "SHA-256 mismatch on ${name}: $h" }
  Write-Line ("{0}  {1:N0} bytes  sha256 {2}  OK" -f $name, (Get-Item $dest).Length, $h)
}

# Extract each archive into a new folder of its own
function Expand-New($zip, $dir) { if (-not (Test-Path $dir)) { New-Item -ItemType Directory $dir | Out-Null; & tar.exe -xf $zip -C $dir; if ($LASTEXITCODE) { throw "tar failed on $zip" } } }
Expand-New "$dl\cmake-4.5.1-windows-x86_64.zip" "$tools\cmake"
Expand-New "$dl\ninja-win-1.13.2.zip" "$tools\ninja"
Expand-New "$dl\xrt_windows_sdk-2.21.75.zip" "$tools\xrt"
Write-Line 'extracting TheRock (several minutes)'
Expand-New "$dl\therock-dist-windows-gfx1151-10.1.0.tar.gz" "$tools\TheRock\build"
Write-Line ("cmake: " + (& "$tools\cmake\cmake-4.5.1-windows-x86_64\bin\cmake.exe" --version | Select-Object -First 1))
Write-Line ("ninja: " + (& "$tools\ninja\ninja.exe" --version))

# vcpkg: full clone (the baseline is resolved from its history); bootstrap WITHOUT telemetry
if (-not (Test-Path "$tools\vcpkg\.git")) {
  Write-Line 'cloning microsoft/vcpkg'
  & git clone --quiet https://github.com/microsoft/vcpkg.git "$tools\vcpkg"
  if ($LASTEXITCODE) { throw 'git clone vcpkg failed' }
}
Write-Line ("vcpkg HEAD " + (& git -C "$tools\vcpkg" rev-parse HEAD))
if (-not (Test-Path "$tools\vcpkg\vcpkg.exe")) {
  & cmd.exe /c "`"$tools\vcpkg\bootstrap-vcpkg.bat`" -disableMetrics"
  if ($LASTEXITCODE) { throw 'vcpkg bootstrap failed' }
}
Write-Line ("vcpkg.exe sha256 " + (Get-FileHash -Algorithm SHA256 "$tools\vcpkg\vcpkg.exe").Hash.ToLower() + "  " + (& "$tools\vcpkg\vcpkg.exe" version | Select-Object -First 1))

# Rust 1.100.1 (pinned by gufo's rust-toolchain.toml); the default toolchain is not changed
Write-Line 'installing Rust 1.100.1'
& rustup toolchain install 1.100.1 --profile minimal --component rustfmt,clippy --target x86_64-pc-windows-msvc
if ($LASTEXITCODE) { throw 'rustup failed' }
Write-Line ("rustc 1.100.1: " + (& rustup run 1.100.1 rustc --version))
Write-Line 'tools ready'
