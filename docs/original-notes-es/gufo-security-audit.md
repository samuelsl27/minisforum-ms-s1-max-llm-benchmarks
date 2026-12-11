# Auditoría de seguridad del código de gufo v0.41.0 (spec 011)

> 2026-12-10, solo lectura: no se ha ejecutado nada del repositorio. Pedida por el usuario tras el bloqueo de Defender al ZIP oficial.
> Clon: `C:\Gufo\fuente\gufo-v0.41.0` (`git clone --depth 1 --branch v0.41.0`, sin submódulos, sin *hooks*). HEAD `06aea4c2a05a199eb053e10a14ec6ee4b858673f` = tag v0.41.0 según la API de GitHub. El tag es ligero: no está firmado.
> Método: inventario mecánico propio, más tres revisiones paralelas de Claude Code (compilación, red y acciones locales u ofuscación), que leyeron el código con grep y lectura dirigida.
> Límite: no se ha leído línea a línea todo el código (unos 27 MB: kernels HIP, modelos y la mayoría de los tests). En esa parte solo se buscaron patrones de riesgo.

## Veredicto
**No se ha encontrado código malicioso, oculto ni ofuscado.** Tampoco hay persistencia, inyección en otros procesos, espionaje, minería ni telemetría. **Compilarlo nosotros es razonable**, con las precauciones del final.

- `MpCmdRun -Scan -ScanType 3` sobre el clon (21:4x): «found no threats».
- La alerta del ZIP oficial (`Trojan:Win32/Suschil!rfn`) no se explica por el código.
- **Hipótesis:** es heurística o reputación. El ZIP lleva un exe y decenas de DLL sin firmar, un `libomp140.x86_64.dll` compilado por terceros con nombre de Microsoft, y `CreateProcessW` con `CREATE_NO_WINDOW` y tuberías con nombre (para ffmpeg).
- No se ha comprobado que el ZIP oficial salga exactamente de este código. El CI lo empaqueta con herramientas de `main` y con cachés: Loom y diseños NPU precompilados.

## Inventario
| Comprobación | Resultado |
|---|---|
| Ficheros | 3141 (C++ 742, hpp 618, py 301, rs 292, hip 122…); 94 MB |
| Binarios ejecutables en el repo | **Ninguno**: ningún fichero empieza por `MZ` o `ELF`, y no hay .exe, .dll, .lib, .so, .whl ni .pyc |
| Binarios de datos | Fixtures de test (jpg, mp4, webm, wav, ogg, png, npz, f32) con cabeceras coherentes. Los npz no llevan pickle |
| `docs/patches/…/acquisition.zip` | 56 ficheros de texto (logs, json, py, cpp, patch), sin ejecutables, no se usa al compilar |
| `tests/fixtures/tls/*.pem` | Certificados y clave EC de prueba («Gufo test CA», localhost); solo los usan los tests |
| Dependencias Rust | 116 crates, todas de crates.io con checksum (`Cargo.lock`); sin git, `[patch]`, `.cargo/config` ni *rustflags*; no se ve *typosquatting* |
| vcpkg | icu, openssl, libwebp, opus, ffmpeg (avcodec/avformat/swscale) y pkgconf; baseline `07f48122…`; sin overlays ni registros propios |
| Submódulos | Ninguno |

## Qué se ejecuta al compilar
| Hallazgo | Dónde | Gravedad | Valoración |
|---|---|---|---|
| **Loom** descarga y compila `ROCm/hrx-system` (SHA-256 fijado), que a su vez baja más dependencias que no están en el repo, entre ellas ficheros sueltos de GitHub | `src/models/loom/runtime.cmake:83-96` | Media | Legítimo pero **no auditable** desde aquí → **compilar sin Loom** (no hace falta para Qwen4) |
| `patch_sdk_math.py` modifica dos cabeceras del SDK de AMD (`__clang_cuda_math_forward_declares.h`, `__clang_hip_cmath.h`): envuelve en `#if !defined(_MSC_VER)` las funciones de comparación (`isgreater`…). Idempotente, sin red ni procesos | `tools/windows/patch_sdk_math.py:57-100` | Baja | Legítimo; copia de seguridad antes |
| IRON (NPU): ruedas de Xilinx con hash, una de la *release* «nightly»; numpy, ml_dtypes y cloudpickle sin hash | `tools/windows/iron-requirements.txt` | Baja/media | Legítimo; **no se instala** (no hace falta el NPU) |
| Scripts de diseño NPU con Python, solo si existe `C:\iron` | `cmake/GufoNpuDesigns.cmake:183-216` | Informativa | No se ejecutan sin IRON |
| Copia todos los DLL de `%HIP_PATH%\bin` junto al exe | `CMakeLists.txt:216-238` | Informativa | Explica los muchos DLL de AMD del ZIP |
| Otros `execute_process`: clang-cl `-print-*-dir`, sondeo de rustc, `cargo build --locked`, llvm-nm, `git rev-parse` de solo lectura | varios | Informativa | Inocuos |
| Los dos `build.rs` no son *build scripts* de Cargo (están en `src/`, sin `build =`) | `src/ext/extension_manager/src/build.rs`, `src/runtime/sampling/logit_sampler/src/build.rs` | Informativa | No corren al compilar |
| Ningún `setx`, `reg add` ni cambio del entorno del sistema; nada de certutil, bitsadmin o `-EncodedCommand` | cmake, py, cmd, toml | — | — |

## Qué hace en ejecución
| Hallazgo | Dónde | Cuándo | Gravedad |
|---|---|---|---|
| Escucha en **127.0.0.1:8080** por defecto, **sin autenticación**. Si no se pasa `--host`, usa la variable de entorno `HOST` (y `PORT`) | `serve_config.hpp:18`, `serve_request.cpp:47-58` | `serve` | Baja → pasar siempre `--host 127.0.0.1` |
| **CORS `*`**: cualquier página abierta en el navegador puede usar el servidor y leer respuestas (igual que llama-server o LM Studio). No se puede desactivar | `api_routes.cpp:148-154` | `serve` | Media; arrancarlo solo cuando se use |
| Descarga `image_url` https que mande el cliente, **solo si el modelo tiene visión** (`--mmproj`). Bien protegido contra SSRF: solo https y solo IP públicas, en cada redirección | `image.cpp:273-411` | `serve` con visión | Media; **no usar `--mmproj`** |
| Carga como DLL las extensiones instaladas en `%LOCALAPPDATA%\gufo\extensions` o `GUFO_EXTENSIONS_DIR`, sin firma (sí comprueba la versión). La búsqueda de DLL es segura: no usa PATH ni el directorio actual | `extension_modules.cpp:168-200`, `library.cpp:16-30` | Al arrancar | Baja; carpeta vacía y controlada |
| `gufo extension install/update`: `git clone` + `cmake` de código de terceros (con aviso y SHA-256 del árbol si viene del registro) | `extension_manager/src/fetch.rs`, `build.rs` | Solo si se pide | Media; **no usarlo** |
| `gufo model install/update`: descarga de Hugging Face con SHA-256; manda `HF_TOKEN` solo al mismo origen | `transfer/hub.rs`, `download.rs` | Solo si se pide | Informativa; no se usa (descarga propia) |
| Lanza procesos solo con `CreateProcessW` sin shell: ffmpeg/ffprobe (vídeo de MiniMax H3) y git/cmake (extensiones) | `process_windows.cpp:180` | Esos casos | Informativa |
| Registro: solo **lee** el nombre de la CPU | `os_info.cpp:134` | `diagnose` | Informativa |
| Escribe en `%LOCALAPPDATA%\gufo\…` y `%TEMP%\gufo_loom_*`; los borrados se quedan en esas rutas | varios | — | Informativa |
| `--trace` y `--cache-disk` guardan prompts o estado en disco | — | Solo si se piden | Informativa |
| **Sin** telemetría, comprobación de actualizaciones, *phone-home*, persistencia (Run, servicios, tareas), inyección (WriteProcessMemory, CreateRemoteThread…), ganchos de teclado, portapapeles, capturas ni acceso a credenciales; sin cadenas de minería; sin base64/hex ejecutado (solo vectores de prueba SHA-256) | grep en todo `src/`, `include/`, Rust y Python | — | — |

**`gufo serve --host 127.0.0.1 --port 8080 llm --model <gguf local>` sin `--mmproj` no hace ninguna conexión saliente**, según el código.

## Precauciones para compilar y usar
1. Compilar **sin Loom**: `-DGUFO_EXTENSIONS=…` con todas las extensiones de `extensions.lock` menos `loom`, o solo las que hagan falta. Esto evita la descarga encadenada de hrx-system.
2. **Sin IRON ni NPU**: así no entra la rueda nightly ni hay paquetes de PyPI sin hash.
3. Todo dentro de `C:\Gufo\` (herramientas, SDK y vcpkg), con variables de entorno **solo en el proceso del script** (sin `setx`), y con un usuario sin privilegios de administrador.
4. Copia de las dos cabeceras del SDK antes de `patch_sdk_math.py`.
5. Al usarlo:
   - `--host 127.0.0.1` explícito, sin `--mmproj`, y `GUFO_EXTENSIONS_DIR` apuntando a una carpeta vacía de `C:\Gufo`.
   - Sin `HF_TOKEN`, `OPENAI_API_KEY` ni `HOST` en su entorno.
   - No usar `gufo extension …` ni `gufo model install`.
6. Opcional y más fuerte: regla del Firewall de Windows que **bloquee todo el tráfico saliente de `gufo.exe`**. Con este uso no rompe nada. Es un cambio del sistema: lo decide y lo aplica el usuario.
7. Nuestra compilación tampoco irá firmada: **Defender puede volver a marcarla** por reputación.

## Anexo: hrx-system (Loom), auditado el 2026-12-10 a las 22:2x
El usuario pidió compilar **con** Loom. Antes de dejar que la compilación de gufo lo baje y lo ejecute, se descargó a mano el mismo tarball, con el mismo SHA-256 (`3b02486d…7fd8`, comprobado), en `C:\Gufo\auditoria\`, y se revisó sin ejecutar nada.

**Veredicto: no hay nada malicioso ni sospechoso.**
- Toda la red de la configuración pasa por `build_tools/cmake/iree_third_party_helpers.cmake`, que lee `MODULE.cmake.lock`. Exige SHA-256: sin hash, la configuración se detiene. Además verifica TLS.
- No instala nada con pip, no toca el registro ni el entorno del sistema y no ejecuta binarios precompilados.

| Hallazgo | Dónde | Gravedad | Valoración |
|---|---|---|---|
| La configuración ejecuta `bazel_to_cmake.py`, que evalúa con `exec()` los `BUILD.bazel`/`.bzl` del árbol. Están revisados y limpios. Solo escribe en `<build>/.iree/cmake` | `build_tools/cmake/iree_generated_cmake.cmake:40-46` | Informativa | Legítimo |
| `bazel_to_cmake.py` busca y ejecuta `.bazel_to_cmake.cfg.py` en **todas las carpetas padre** del código. Ahora no hay ninguno en `C:\` ni en `C:\Gufo`: no crear un fichero con ese nombre allí | `bazel_to_cmake.py:89-145` | Baja | Legítimo, con riesgo de diseño |
| Cada enlace en Windows pasa por un script de Python (`msvc_response_file.py`) que reescribe los ficheros de respuesta `@rsp`. Sin red | `iree_copts.cmake:66-79` | Informativa | Legítimo |
| `git apply` de parches triviales a giflib y google benchmark (Git tiene que estar en el PATH) | `iree_apply_dependency_patches.cmake:26-55` | Informativa | Legítimo |
| `LoadLibraryA("dbghelp.dll")` sin restringirlo a System32 | `runtime/src/iree/base/status_stack_trace.c:250` | Baja | Legítimo |
| El cargador de IREE escribe DLL en `%TEMP%` y las carga: **los paquetes de modelo de Loom contienen código ejecutable**. Solo instalar paquetes de fuentes de confianza | `dynamic_library_win32.c:62-229` | Informativa | Legítimo (diseño) |
| En `loom_text_embed.dll` entra por dependencias un servidor HTTP de Loom, pero la API de gufo no abre sockets ni escucha | `loom/serve/transport/http` | Informativa | — |

Descargas de la configuración de Loom en Windows, **todas de GitHub y con SHA-256**:
- hrx-system;
- Vulkan-Headers 1.4.357.0;
- google benchmark 1.9.5 (con parches);
- hsa-runtime-headers `42855131…`;
- benvanik/cplusplus `f7148eeb…`;
- libpng 1.6.58;
- zlib 1.3.2;
- libjpeg-turbo 3.1.3;
- giflib 5.2.1 (con parche);
- libwebp 1.6.0;
- miniaudio 0.11.26.

Posibles: SPIRV-Headers y libdrm (gitlab.freedesktop.org). Las cabeceras del kernel de Linux, xdna, DirectX-Headers y demás solo se bajan en Linux.

**No revisado:** el contenido y el CMake de esos tarballs de terceros (fijados por hash), y los unos 9000 ficheros C/C++ de runtime, loom y libamdf (solo se buscaron patrones y se siguieron dependencias).
