# Resultados de la spec 011: índice

Datos crudos de las pruebas. Las cifras resumidas y la comparación están en `..\informe.md`. Horas del 2026-12-10 y del 2026-12-11.

## Mediciones con el banco (modo cliente, `scripts\lmstudio-bench\bench.py --url …`)
Cada `.jsonl` lleva una línea por ejecución, con la fecha, la URL, el modelo, la memoria antes y después, y cada prueba: tokens, `pp_tps`, `tg_tps`, `ttft_s` y, en la batería, la nota y el detalle de cada tarea.

| Carpeta | Servidor y configuración | Fases | Hora | Resultado clave |
|---|---|---|---|---|
| `gufo\` | gufo **DFlash2**, 256K × 4 sesiones | `c0_humo`, `c1_velocidad`, `c2_aguja`, `c3_dificil` | 00:01-00:08 | 3142 / 67 con 16K; aguja 3/3 a 2917 pp; batería 0,88 |
| `gufo_mtp\` | gufo **MTP**, 256K × 4 | `c1_velocidad`, `c2_aguja`, `c3_dificil` | 00:08-00:15 | 3085 / 82 con 16K; aguja 3/3 a 2708 pp; batería 0,93 |
| `gufo_mtp_1m\` | gufo MTP, **1M × 1** (la configuración en uso) | `c1_velocidad` | 00:41 | 2967 / 71 con 16K |
| `lmstudio\` | LM Studio 0.4.30, Vulkan 2.86.1, Q4_K_M, 1M, KV q8_0, MTP 2, 4 en paralelo (spec 010), carga JIT | `c1_velocidad`, `c2_aguja`, `c3_dificil` | 00:16-00:40 | 856 / 41 con 16K; aguja 3/3 a 420 pp; batería 0,80 |

## Registros (`.log` y `.txt`)
| Fichero | Qué es |
|---|---|
| `descargas.log` | Primer intento: el ZIP oficial bloqueado por Defender (21:29) |
| `herramientas.log` | `02_herramientas_compilacion.ps1`: descargas de herramientas con su SHA-256, vcpkg y Rust (22:08-22:10) |
| `modelos.log` | `01_descargar_gufo.ps1 -SoloModelos`: los GGUF y el drafter con su SHA-256 (22:09-22:11) |
| `compilacion.log` | Primer lanzamiento de la compilación, el que esperaba a `f6b_lentos` (se paró al pedir el usuario compilar en paralelo) |
| `compilacion_2.log` | **La compilación completa** (22:33-23:03): parche del SDK, vcpkg, Loom, Cargo, enlazado y extensiones |
| `diagnose.txt` | `gufo diagnose`: PASS (gfx1151, ROCm 10.1.0, NPU visible) |
| `gufo_dflash2.log` | Salida del banco: gufo DFlash2, fases c1-c3 |
| `lmstudio_cliente.log` | Salida del banco: LM Studio, fases c1-c3 |
| `servidor_dflash2.log`, `servidor_mtp.log` | Registro del servidor gufo durante las mediciones con 256K × 4 (carga, memoria, cada petición) |
| `servidor_mtp_1m_4.log` | 1M × 4 sesiones: **no carga** (`load_failed`; cada sesión reserva 24,5 GB) |
| `servidor_mtp_1m_1.log` | 1M × 1: carga en 12 s; con él se midió `gufo_mtp_1m\` |
| `servidor_mtp_1m_2.log` | 1M × 2: carga en 41 s, unos 87 GB (tira de la RAM del sistema) |
| `servidor_hermes.log` | gufo a 1M durante la prueba del CLI de Hermes (01:02-01:03) |
| `servidor_bionic.log` | gufo a 1M durante las pruebas en las apps de escritorio de Hermes y Bionic (08:12-08:14) |

## Pruebas de seguridad
- Auditoría del código de gufo y de hrx-system: `..\auditoria.md`.
- Defender (`MpCmdRun -Scan -ScanType 3`):
  - sobre el clon del código: «found no threats»;
  - sobre la carpeta compilada `build\windows-release`: «found no threats».
- Descargas con origen, tamaño y SHA-256: `..\descargas.md`.
