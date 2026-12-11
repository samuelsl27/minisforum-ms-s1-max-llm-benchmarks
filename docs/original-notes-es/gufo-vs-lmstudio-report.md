# Informe — gufo como servidor aparte de LM Studio (spec 011)

> Medido el 2026-12-11 entre las 00:01 y las 00:43 en the test PC: Ryzen AI Max+ 395, Radeon 8060S (gfx1151), 64 GB asignados a la GPU.
> Comparado con LM Studio 0.4.30, runtime Vulkan 2.86.1. Datos crudos en `resultados\{gufo,gufo_mtp,gufo_mtp_1m,lmstudio}\c*.jsonl` y `resultados\*.log`.
> Abreviaturas: **pp** = lectura del prompt (tok/s); **tg** = generación (tok/s, incluido el razonamiento).

## Resumen

**gufo es mucho más rápido que LM Studio en este PC, con la misma calidad.**
- Lee los prompts largos **entre 3,5 y 6 veces más rápido**: de 3,6 veces con 16K a 6,4 con 125K.
- Genera **entre 1,5 y 2 veces más rápido**: 1,8-2,0 con MTP y 1,5-1,7 con DFlash2.
- Pasa la batería difícil en **un tercio del tiempo**.
- Nota media de la batería: **0,91 en gufo** (4 pasadas) frente a **0,80 hoy** y **0,91 en la spec 010** en LM Studio.

**Recomendación: adoptarlo para Qwen4 en Hermes y Bionic**, como **proveedor aparte** («gufo», `http://127.0.0.1:8080/v1`). LM Studio se queda para los demás modelos y como respaldo. Hay condiciones (ver §5).
**Aplicado el 2026-12-11** con el OK del usuario, con 1M de contexto y 1 sesión, en Hermes (proveedor `gufo`) y Bionic (modelo externo): ver §6. LM Studio sigue siendo el predeterminado.

## 1. Cómo se llegó aquí
1. El ZIP oficial de Windows (v0.41.0) lo **bloqueó Microsoft Defender** (`Trojan:Win32/Suschil!rfn`).
2. Por decisión del usuario, se **clonó el código, se auditó sin ejecutar nada y se compiló aquí** (ver `auditoria.md`): no hay código malicioso. También se auditó hrx-system (Loom) antes de dejar que se descargara.
3. Compilación del 2026-12-10, de 22:33 a 23:03, con las 12 extensiones (Loom incluido) y **sin NPU**: el NPU no acelera Qwen4.
   - `gufo.exe`: 172 MB, SHA-256 `878464dc…`.
   - **Defender no encuentra nada en nuestra compilación.**
4. Todo lo descargado, con origen, tamaño y hash, está en `descargas.md`.
5. `gufo diagnose`: **PASS** (gfx1151, ROCm 10.1.0 de TheRock, NPU visible).
6. Modelo: **Qwen4-35B-A3B UD-Q4_K_XL** de Unsloth (36,2 GB). Es otra cuantización que la Q4_K_M de LM Studio (36,1 GB).

## 2. Tabla comparativa

Mismo banco y mismo método de medida por HTTP (`scripts\lmstudio-bench\cliente.py`) para los dos motores. Muestreo oficial (1,0 / 0,95 / 20 / min_p 0) con `reasoning_effort: low`. 4 sesiones en paralelo salvo donde se indica.

| Medida | **gufo MTP** 256K | gufo DFlash2 256K | gufo MTP **1M** (1 sesión) | **LM Studio** 1M (mismo método, hoy) | LM Studio (spec 010, estadísticas del SDK) |
|---|---|---|---|---|---|
| Carga | 11 s | 11 s | 12 s | carga JIT (unos 27 s en la spec 010) | 27 s |
| pp / tg @0,5K | 2083 / **93,6** | 2223 / 76,8 | 1756 / 67,8 | 484 / 50,1 (primera tras cargar) | 948 / 62,9 (64K) |
| pp / tg @16K | **3085 / 82,4** | 3142 / 67,4 | 2967 / 70,6 | 856 / 41,2 | 999 / 53,2 |
| pp / tg @32K | **3112 / 77,8** | 3232 / 74,7 | 2947 / 74,9 | 759 / 42,9 | 876 / 51,0 |
| Aguja de 125K (aciertos, pp) | 3/3, **2708** | 3/3, 2917 | — | 3/3, 420 | 3/3, unos 450 |
| Tiempo para leer 125K tokens | **46 s** | 43 s | — | 5 min | unos 4,5 min |
| Batería difícil (2 pasadas) | **0,93** (0,92 · 0,93) | 0,88 (0,90 · 0,87) | — | 0,80 (0,83 · 0,77) | 0,91 (3 pasadas) |
| Tiempo por pasada de la batería | unos 3,5 min | **2,3 min** | — | 8 min | 7 min |
| GPU dedicada / compartida | 53 / 3-9 GB | 53 / 3-9 GB | 53 / 3 GB | 46,7 / 4,6 GB (spec 010) | ídem |
| RAM reservada aparte | **25 GB** de caché de prompts (automático: la mitad de la RAM libre) | ídem | ídem | — | — |

Notas de lectura:
- **Las dos columnas de LM Studio no coinciden.** Por HTTP se mide el tiempo real que ve el cliente, incluida la respuesta en *streaming*; el SDK da las estadísticas internas del motor. Para comparar con gufo vale **la columna «mismo método, hoy»**. Aun contra las cifras del SDK, más favorables, gufo lee unas 3 veces más rápido y genera un 50 % más.
- **Calidad: es la misma.** Entre pasadas la nota varía unos ±0,08. gufo da 0,88-0,93 y LM Studio 0,80-0,91: la diferencia de hoy está dentro del ruido. Las 4 pasadas de gufo promedian **0,91**, lo mismo que LM Studio en la spec 010.
  - Fallan casi siempre las mismas tareas en los dos: el desurvey, `l3_sumar` (sumar dentro del registro largo) y a veces la calculadora.
- **MTP o DFlash2.**
  - Con estos prompts (informes largos sobre texto pegado) MTP genera un 10-20 % más rápido.
  - DFlash2 va mejor con respuestas cortas: la batería tarda 2,3 min frente a 3,5.
  - La nota fue algo mejor con MTP (0,93 frente a 0,88), pero está dentro del ruido.
  - Lo mismo dice gufo: MTP es mejor para documentos largos y DFlash2 para respuestas cortas y código.
- **La caché de prompts** de gufo (25 GB de RAM por defecto) guarda los prompts ya leídos. Con conversaciones largas de Hermes evitará releer el historial; no se ha medido aquí. Se puede limitar con `--cache-ram-bytes`.

## 3. Contexto y memoria

| Configuración de gufo | ¿Carga? | Memoria de la GPU usada | Comentario |
|---|---|---|---|
| 256K × 4 sesiones | ✅ 11 s | unos 55 GB | Cómoda. Es la que se midió |
| **1M × 1 sesión** | ✅ 12 s | unos 55 GB | Igual de rápida (tabla). Una sola petición a la vez |
| 1M × 2 sesiones | ✅ 41 s | **unos 87 GB**: pasa de los 64 GB de la GPU y tira de unos 23 GB de la RAM del sistema | Funciona, pero deja poca RAM. No se recomienda |
| 1M × 4 sesiones | ❌ no carga | cada sesión de 1M reserva 24,5 GB | — |

Para comparar: LM Studio carga **1M con 4 en paralelo** en 47 GB porque comparte una caché KV unificada entre las peticiones. gufo reserva memoria por sesión.

## 4. Riesgos y límites
1. **Windows es «objetivo de desarrollo» para gufo**, y el proyecto va por la versión 0.x. Nuestra compilación muestra la versión «development (unknown)», porque se compiló desde un clon sin historia.
2. **Sin firma de código.** Defender no marca hoy nuestro `gufo.exe`, pero podría hacerlo más adelante (ver `auditoria.md`).
3. **Un modelo por proceso.** No convive con un modelo cargado en LM Studio: los dos se reparten los 64 GB de la GPU. Si Hermes o Bionic piden otro modelo a LM Studio mientras gufo tiene Qwen4 cargado, faltará memoria.
4. **Seguridad del servidor**: sin clave y con CORS `*`. Cualquier página abierta en el navegador puede usarlo mientras esté encendido, igual que LM Studio. El lanzador fija `127.0.0.1`, no usa `--mmproj` y no carga extensiones.
5. Con 1M de contexto, una sola petición a la vez: Hermes y Bionic no podrían usarlo a la vez.
6. Para actualizar gufo hay que repetir clonar → auditar → compilar (unos 30 min). No hay actualizador.

## 5. Recomendación
**Sí, adoptar gufo para Qwen4 en Hermes y Bionic**, con estas condiciones:

> **Lo que se aplicó finalmente** es lo mismo, pero con 1M de contexto y 1 sesión en lugar de 256K × 4: lo decidió el usuario. Ver §6.
1. **Proveedor nuevo**, sin quitar LM Studio:
   - Hermes: un proveedor «gufo» en `http://127.0.0.1:8080/v1`, con el modelo `Qwen4-35B-A3B` y `reasoning_effort: low`.
   - Bionic: un servidor OpenAI personalizado, si la app lo permite (resuelto: Bionic lo admite como «modelo externo» en `external-api-models.json`; ver §6).
   - LM Studio sigue para Qwen3.6, Qwen3.8 y como respaldo.
2. **Modo de arranque**: `scripts\gufo\gufo-servidor.bat mtp 262144 4`. Es el mejor equilibrio medido: la mejor generación, 0,93 de nota y 4 peticiones a la vez. Para documentos de más de 256K: `gufo-servidor.bat mtp 1048576 1`.
3. **No tener a la vez** un modelo cargado en LM Studio y gufo en marcha. Arrancar gufo solo cuando se vaya a usar.
4. Si se quiere que arranque con Windows o como servicio, eso es otra spec (fuera de alcance).
5. Revisar en unas semanas si hay una versión de gufo que Defender no bloquee, o si cambia su soporte en Windows.

Antes de tocar `config.yaml` de Hermes o Bionic: **OK del usuario**, con copia previa en `copias_seguridad\` (constitución §2).

## 6. Configuración elegida y aplicada (2026-12-11)

El usuario eligió **1M de contexto** en lugar de los 256K × 4 que proponía el §5 («añade gufo con 1M de contexto»). Lo aplicado:

| Dónde | Configuración |
|---|---|
| **Servidor** (`scripts\gufo\gufo-servidor.bat` sin argumentos o el acceso directo «gufo (Qwen4 1M)») | `gufo.exe serve --host 127.0.0.1 --port 8080 llm --model C:\Gufo\modelos\Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf --context 1048576 --sessions 1 --speculative mtp`, con `GUFO_EXTENSIONS_DIR=C:\Gufo\extensiones-vacia` y sin `HOST`, `PORT`, `HF_TOKEN` ni `OPENAI_API_KEY`. Muestreo por defecto de gufo: 1,0 / 0,95 / 20 / min_p 0 / sin penalizaciones (el oficial de Qwen4). Caché de prompts en RAM automática (la mitad de la RAM libre, hasta 32 GB) |
| **Hermes** (`config.yaml`) | Proveedor `gufo` («gufo local (Qwen4 1M)»): `base_url http://127.0.0.1:8080/v1`, `model Qwen4-35B-A3B`, `discover_models false`, `context_length 1048576`. `agent.reasoning_overrides`: `"Qwen4-35B-A3B": "low"`. **El predeterminado sigue siendo LM Studio** |
| **Bionic** (`external-api-models.json`) | `"CONSENT": true` (aceptado por el usuario). Modelo «gufo: Qwen4 35B A3B (1M)»: `apiStyle chatCompletions`, `baseUrl http://127.0.0.1:8080/v1`, `model Qwen4-35B-A3B`, `maxContextLength 1048576`, `maxOutputTokens 32768`, `vision false`, `reasoningLevels low/high/xhigh`. Se elige en el chat con nivel **Bajo** |
| **LM Studio** | Sin cambios (spec 010). Sigue siendo el proveedor de Qwen3.6, Qwen3.8 y del Qwen4 por defecto |

Comprobación en las apps de escritorio, el 2026-12-11 a las 08:13-08:14, con gufo a 1M y LM Studio sin modelos cargados:
- **Hermes**: sección «GUFO LOCAL → Qwen4 35B A3B · Low»; prompt de 13 861 tokens; respuesta correcta en 9,8 s.
- **Bionic**: «gufo: Qwen4 35B A3B (1M) · Bajo»; prompt de 7887 tokens; respuesta correcta en 4,7 s, con título automático.
- **CLI de Hermes** (01:03): respuesta correcta. Desde la segunda petición, gufo reutiliza de su caché el prompt de sistema de Hermes (12,6K tokens) y responde en 0,8-1,5 s.

Uso diario:
1. Doble clic en «gufo (Qwen4 1M)» del escritorio. Tarda unos 13-17 s en cargar.
2. En Hermes, elegir la sección GUFO LOCAL; en Bionic, «gufo: Qwen4 35B A3B (1M)».
3. Al terminar, **cerrar la ventana de gufo**, sobre todo antes de cargar un modelo en LM Studio.
4. Con 1M, gufo atiende **una petición a la vez**: si Hermes y Bionic preguntan a la vez, la segunda espera.
5. Si gufo está parado y se elige en una app, la petición falla: arrancarlo y repetir.

## 7. Cómo repetir las pruebas
Entorno del banco (una vez): `uv venv -p 3.13 C:\Temp\lmsb-venv` y `uv pip install -p C:\Temp\lmsb-venv\Scripts\python.exe lmstudio gguf requests pyyaml`.

```powershell
cd bench
$env:PYTHONIOENCODING="utf-8"
# gufo arrancado con gufo-servidor.bat (el modo y el contexto que se quieran medir); LM Studio sin modelos
foreach ($f in 'c1_velocidad','c2_aguja','c3_dificil') { C:\Temp\lmsb-venv\Scripts\python.exe bench.py $f --url http://127.0.0.1:8080/v1 --res results\gufo-vs-lmstudio\gufo_mtp }
# LM Studio (con gufo parado): carga JIT con la configuración guardada de la spec 010
foreach ($f in 'c1_velocidad','c2_aguja','c3_dificil') { C:\Temp\lmsb-venv\Scripts\python.exe bench.py $f --url http://127.0.0.1:1234/v1 --modelo qwen/qwen4-35b-a3b --res results\gufo-vs-lmstudio\lmstudio }
```
El índice de los ficheros de resultados está en `resultados\README.md`.
