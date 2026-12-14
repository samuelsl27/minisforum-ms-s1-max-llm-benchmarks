# Informe — Qwen4 35B A3B en LM Studio (spec 010)

> Medido el 2026-12-10 en the test PC: Ryzen AI Max+ 395, Radeon 8060S (gfx1151), 64 GB asignados a la GPU, LM Studio 0.4.30 (Build 2) con runtimes 2.86.1.
> Datos crudos en `resultados\*.jsonl` y `*.log`. Tablas completas en `resultados\tablas.md`, generadas con `scripts\lmstudio-bench\informe.py`.
> Abreviaturas: **pp** = velocidad de lectura del prompt (tok/s); **tg** = velocidad de generación (tok/s, incluye razonamiento). Memoria GPU = dedicada del proceso de LM Studio, medida tras cargar.

## Resumen

**Recomendación aplicada: Qwen4 35B A3B Q4_K_M, contexto de 1M con caché KV q8_0, runtime Vulkan, MTP de 2 tokens y esfuerzo de razonamiento bajo.** Configurado en LM Studio, Hermes y Bionic, y comprobado con una petición real en cada uno.

| Pregunta | Respuesta medida |
|---|---|
| ¿Qué runtime GGUF rinde mejor? | **Vulkan 2.86.1**: un 10-19 % más rápido que ROCm leyendo prompts largos y generando. CPU, unas 3 veces más lento |
| ¿Q4_K_M o Q8_0? | **Q4_K_M con esfuerzo bajo = Q8_0** en calidad (0,91 frente a 0,90-0,93 en la batería difícil) y tarda casi la mitad. Con el mismo esfuerzo alto, Q8_0 es mejor (0,93 frente a 0,81). Q8_0 genera un 10-15 % más lento |
| ¿Cuánto contexto cabe en los 64 GB de GPU? | Q4_K_M: **1M** con caché KV q8_0 (47 GB con 4 en paralelo). Q8_0: 256K cómodo (52 GB); 512K llena la GPU; 1M deja el sistema sin RAM |
| ¿Se carga algo en RAM en vez de GPU? | No: 42/42 capas en GPU. Solo la tabla n-grama de 13,4 GB queda en CPU, a propósito (llama.cpp no la usa para calcular) |
| ¿Qué ajustes de carga importan? | Flash Attention (+17 % de generación), lote físico 2048 (+15 % de lectura), MTP de 2 tokens (+21 % de generación), KV q8_0 (−12,5 GB con 1M). El resto no cambia nada |
| ¿Qué parámetros de muestreo? | Los oficiales (1,0 / 0,95 / 20 / min_p 0 / sin penalizaciones) con **esfuerzo bajo**. El juego que había en LM Studio gastaba el doble de tokens sin mejorar la nota |
| ¿Qué modelo para Hermes y Bionic? | **Qwen4**. Qwen3.6, el que usaban hasta ahora, saca 0,47 en la batería difícil: se queda pensando. Qwen3.8 27B (21 tok/s) y Flash Next (17-20 tok/s, carga de 4,4 min y sin RAM libre) son mucho más lentos |
| ¿Integrar gufo como runtime de LM Studio? | No es viable dentro de LM Studio. Sí como servidor aparte (propuesta: spec 011) |

Velocidad de uso real con la configuración final: unos 53 tok/s de generación, 900-1000 tok/s leyendo prompts de 16-32K y unos 450 tok/s leyendo 125K.

## 1. Qué es Qwen4 35B A3B (leído de los GGUF)

| Dato | Valor |
|---|---|
| Arquitectura | `qwen4exp`: híbrida. Gated DeltaNet (recurrente) en 30 capas; atención completa dispersa y comprimida (ratio 4) en 1 de cada 4 capas, 10 en total. MoE de 256 expertos con 8 activos. Capa MTP (`nextn`) |
| Contexto nativo | 1 048 576 tokens, sin escalado RoPE |
| Muestreo que trae el GGUF | temp 1.0, top_p 0.95, top_k 20 (coincide con la ficha oficial en modo razonamiento) |
| Q4_K_M | 36,1 GB en disco: 21,7 GB de pesos (Q4_K/Q6_K) + **14,1 GB de tabla n-grama** `per_layer_token_embd` (Q5_0) + 0,3 GB de `token_embd` |
| Q8_0 | 60,0 GB en dos ficheros; todo en Q8_0, incluida la tabla n-grama |

**Dónde va cada parte.** Comprobado con el registro detallado del `llama-server` del runtime Vulkan: `resultados\llama_server_vulkan_carga_detallada.log`.
- Pesos: `offloaded 42/42 layers to GPU` (las 40 capas, la de salida y la de MTP). El búfer `Vulkan0` del modelo ocupa 20 164 MiB.
- Tabla n-grama: queda en CPU (13 428 MiB) a propósito. llama.cpp deja siempre en CPU las tablas de entrada que solo se consultan, porque por cada token lee unas pocas filas y no calcula nada.
- Caché KV y estado recurrente: van a la GPU. La caché KV es pequeña porque solo 10 capas la tienen: con 64K son 1,6 GB en f16.

## 2. Runtime GGUF (fase f1_runtime)

Qwen4 Q4_K_M, 64K de contexto, Flash Attention activado y 1 predicción a la vez.

| Runtime 2.86.1 | pp / tg @4K | pp / tg @16K | pp / tg @32K | Aguja de 125K (pp) |
|---|---|---|---|---|
| **Vulkan** | 1069 / 54,8 | 1133 / 53,0 | **957 / 50,9** | **460** |
| ROCm | 1150 / 52,2 | 1002 / 48,2 | 801 / 43,3 | 390 |
| CPU | 116 / 18,8 | — | — | — |

- **Vulkan es el más rápido en este chip.** ROCm solo gana leyendo prompts cortos de unos 4K. Con contexto largo, Vulkan es un 18-19 % más rápido leyendo y genera entre un 10 y un 17 % más.
- La repetición de control en la fase 2 lo confirma: con 16K, Vulkan da 1087 / 52,2 frente a 971 / 46,7 de ROCm.
- La primera petición de 512 tokens tras cargar con Vulkan es lenta (227 pp) porque compila los shaders; en la repetición dio 952.

## 3. Ajustes de carga (fase f2_carga)

Vulkan, Q4_K_M y 64K de contexto; se cambia un ajuste cada vez. La base va a unos 1090 / 52-54 con 16K.

| Ajuste | pp / tg @16K | Efecto | Decisión |
|---|---|---|---|
| Flash Attention desactivado | 1073 / 43,2 | tg −17 % y +2,3 GB | **Activado** |
| Caché K/V en q8_0 | 1113 / 52,1 | Igual de rápido; ahorra memoria con contexto largo (ver §4) | **q8_0** para el contexto máximo |
| Evaluation Batch 512 / 4096 | 1114 / 52,6 y 1115 / 52,6 | Ninguno por sí solo | 4096 (necesario para el físico 2048) |
| Physical Batch 1024 | 1184 / 52,7 | pp +9 % | — |
| **Physical Batch 2048** (con eval 4096) | **1248 / 52,8** | **pp +15 %**, +0,5 GB | **2048** |
| Max Concurrent Predictions 4 | 1116 / 53,2 | Sin coste para una sola petición | 4 (Hermes y Bionic a la vez) |
| Unified KV Cache desactivada | 1114 / 52,9 | Ninguno | Activada (por defecto) |
| On-Demand Tensor Loading «On» / «Off» | 1114 / 52,8 y 1120 / 53,5 | Ninguno; misma memoria GPU (la tabla n-grama no va a la GPU en ningún modo) | Auto (por defecto) |
| Try mmap() desactivado | 1118 / 53,7 | Carga 19,8 s frente a 13-14 s; 7 GB más de RAM «libre» | Activado (por defecto) |
| **MTP con 2 tokens de borrador** | **996 / 64,7** | **tg +21 %** (53 % de borradores aceptados), pp −11 % | **Activado, 2** |
| MTP con 3 tokens | 992 / 53,9 | 37 % aceptados; sin ganancia | — |
| MTP con 4 tokens | 1006 / 45,9 | 27 % aceptados; más lento | — |

## 4. Contexto: Q4_K_M frente a Q8_0 (fase f3_contexto)

Vulkan con los ajustes de §3 (Flash Attention, lotes 4096/2048, MTP 2). La aguja son 3 códigos escondidos al 10 %, 50 % y 90 % del texto.

| Configuración | Carga | GPU dedicada (+ compartida) | RAM libre | pp / tg @16K | Aguja |
|---|---|---|---|---|---|
| Q4 128K | 14 s | 29,7 GB | 23,9 GB | 1055 / 56,8 | 125K → 3/3 (460 pp) |
| Q4 256K | 15 s | 35,5 GB | 24,1 GB | 1052 / 59,7 | 260K → 3/3 (283 pp) |
| Q4 256K, KV q8_0 | 15 s | 32,4 GB | 24,9 GB | 1047 / 58,4 | 260K → 3/3 (283 pp) |
| Q4 512K | 17 s | 47,1 GB | 24,1 GB | 1053 / 53,8 | — |
| Q4 1M | 20 s | 54,9 (+6,9) GB | 18,6 GB | 1044 / 52,1 | — |
| **Q4 1M, KV q8_0** | 17 s | **42,4 (+5,9) GB** | 19,6 GB | **1037 / 50,6** | — |
| Q8 128K | 36 s | 46,5 GB | 10,2 GB | 968 / 49,8 | 125K → 3/3 (452 pp) |
| Q8 256K | 23 s | 52,4 GB | 9,9 GB | 1002 / 47,8 | 260K → 3/3 (280 pp) |
| Q8 512K | 25 s | **64,0 GB (lleno)** | 9,6 GB | 986 / 51,5 | — |
| Q8 1M | 43 s | 64,3 (+14,4) GB | **1,3 GB** | 845 / 42,3 | — |
| Q8 1M, KV q8_0 | 31 s | 59,3 (+5,9) GB | 7,9 GB | 985 / 43,9 | — |

Conclusiones:
- **Q4_K_M admite el contexto máximo (1M) con caché KV q8_0 y le sobran 20 GB de GPU.** Ocupa menos que Q4 con 512K en f16, y la velocidad con prompts normales es la misma que con 128K.
- **Q8_0 se queda sin sitio**: con 512K llena la GPU y con 1M deja el sistema casi sin RAM. En la práctica su techo cómodo es 256K.
- Leyendo prompts largos, Q8 y Q4 van igual (452 frente a 460 y 280 frente a 283 pp). Con prompts cortos y medios, Q8 genera un 10-15 % más lento.
- Con 1M aparecen unos 6 GB en memoria compartida aunque haya GPU libre. Es un búfer del runtime Vulkan, no un desbordamiento: se ve igual con la caché KV f16 y con q8_0.
- La caché KV q8_0 no perdió nada en la aguja de 260K (3/3, misma velocidad).
- Leer un prompt muy largo tarda: 125K tokens unos 4,5 min y 260K unos 15 min. El contexto de 1M sirve para conversaciones y agentes que lo van llenando poco a poco, no para pegar un millón de tokens de golpe.

## 5. Comparación de modelos por tareas (fase f4_modelos)

Vulkan, 64K de contexto y lotes 4096/2048, con MTP en Qwen4 y Qwen3.8 27B. Muestreo oficial de cada modelo y razonamiento por defecto.

### 5.1 Velocidad y memoria

| Modelo | Carga | GPU | RAM libre | pp / tg @512 | pp / tg @16K |
|---|---|---|---|---|---|
| **Qwen4 35B A3B Q4_K_M** | 18 s | 26,8 GB | 29,1 GB | 948 / 62,9 | 1046 / 61,6 |
| Qwen4 35B A3B Q8_0 | 33 s | 43,6 GB | 14,3 GB | 747 / 48,1 | 954 / 47,6 |
| Qwen3.6 35B A3B (Q4_K_M) | 22 s | 24,6 GB | 29,9 GB | 1380 / 70,3 | 1611 / 61,3 |
| Qwen3.8 27B (Q4_K_M, denso) | 19 s | 24,0 GB | 32,4 GB | 344 / 21,6 | 309 / 21,2 |
| Qwen3.8 Flash Next (IQ4_XS, 88 GB, parte en CPU) | **264 s** | 63,7 GB | **0,3 GB** | 69 / 17,1 | 490 / 19,5 |

### 5.2 Batería normal (16 tareas, 1 pasada)

| Modelo | Nota | Razonamiento | Código | Extracción | Instrucciones | Conocimiento | Herramientas | Tiempo |
|---|---|---|---|---|---|---|---|---|
| **Qwen4 Q4_K_M** | **1,00** | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 | **2,0 min** |
| Qwen4 Q8_0 | 0,93 | 1,00 | 0,67 | 0,83 | 1,00 | 1,00 | 1,00 | 4,5 min |
| Qwen3.6 35B A3B | 0,94 | 0,80 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 | 10,1 min |
| Qwen3.8 27B | 0,94 | 1,00 | 0,67 | 1,00 | 1,00 | 1,00 | 1,00 | 13,0 min |
| Qwen3.8 Flash Next | 0,94 | 1,00 | 0,67 | 1,00 | 1,00 | 1,00 | 1,00 | 11,6 min |

Esta batería se quedó corta: casi todos los modelos fallan una sola tarea, y casi siempre porque agotan los 8192 tokens razonando. Por eso se hizo una batería difícil.

### 5.3 Batería difícil (15 tareas)

Contenido: 6 problemas de cálculo (talud infinito, disponibilidad, mezcla de leyes, Hoek-Brown, combinatoria y calendario); 3 de código con tests (desurvey por mínima curvatura, compósitos de leyes y una calculadora sin `eval`); 3 de contexto largo sobre un registro de 650 sondeos (unos 35K tokens: buscar, contar y sumar); 2 de agente con varias herramientas encadenadas; y 1 de instrucciones con 5 restricciones. Máximo 12 288 tokens por respuesta.

| Modelo y esfuerzo de razonamiento | Pasadas | Notas | **Media** | Tiempo por pasada |
|---|---|---|---|---|
| **Qwen4 Q4_K_M, esfuerzo bajo** | 3 | 0,86 · 0,93 · 0,93 | **0,91** | **7 min** |
| Qwen4 Q4_K_M, esfuerzo alto (por defecto) | 5 | 0,73 · 0,77 · 0,90 · 0,80 · 0,87 | 0,81 | 11 min |
| Qwen4 Q8_0, esfuerzo alto | 4 | 0,95 · 1,00 · 0,82 · 0,95 | 0,93 | 11 min |
| Qwen4 Q8_0, esfuerzo bajo | 2 | 0,87 · 0,93 | 0,90 | 13 min |
| Qwen3.6 35B A3B (el que usaban Hermes y Bionic) | 1 | 0,47 | 0,47 | 33 min |
| Qwen3.8 27B (fase `f6b_lentos`) | 1 | 0,60 | 0,60 | 72 min |
| Qwen3.8 Flash Next (fase `f6b_lentos`) | 1 | 0,67 | 0,67 | 80 min (+5,5 min de carga) |

- Entre pasadas de la misma configuración la nota varía unos ±0,08, así que solo cuentan las diferencias mayores.
- **Qwen3.6 se queda pensando**: en 7 de las 15 tareas agotó los 12 288 tokens sin responder. Qwen4 es claramente mejor para agentes.
- **Qwen3.8 27B y Flash Next tienen el mismo problema**: el 27B agotó los tokens en 6 tareas (las 3 de contexto largo, desurvey, talud infinito y Hoek-Brown) y Flash Next en 5. Aciertan todo lo que terminan, incluidas las de agente, pero son 10 veces más lentos que Qwen4 Q4 con esfuerzo bajo. Flash Next además deja solo 0,5 GB de RAM libre. Desde las 22:33 se compilaba gufo a la vez (prioridad baja), así que los tiempos de Flash Next pueden ser algo peores de lo normal; las notas no dependen de eso.
- **Q8_0 es mejor que Q4_K_M con el mismo esfuerzo** (0,93 frente a 0,81). La diferencia está en contar y sumar dentro del documento largo y en el código.
- **Con esfuerzo bajo, Q4_K_M alcanza a Q8_0** (0,91 frente a 0,90-0,93) y tarda casi la mitad: razona menos en círculo y no agota los tokens.
- Todos fallan casi siempre el desurvey: o razonan hasta el límite o usan ángulos medios en lugar de mínima curvatura.

## 6. Parámetros de muestreo (fase f5_muestreo)

Qwen4 Q4_K_M, batería difícil, 1 pasada por juego. El esfuerzo de razonamiento se fija con `reasoning_effort` en la API: none, minimal, low, medium, high o xhigh. LM Studio publica para Qwen4 los niveles off, low, high y xhigh, con high por defecto.

| Juego | temp | top_p | top_k | min_p | Repetición | Presencia | Razonamiento | Nota | Tiempo | Tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| Oficial con razonamiento | 1,0 | 0,95 | 20 | 0 | 1,0 | 0 | high | 0,73 | 7,4 min | 26,5K |
| Lo que había en LM Studio | 0,8 | 0,95 | 40 | 0,05 | 1,1 | 0 | high, presupuesto 6024 | 0,83 | 13,5 min | 48,5K |
| Preciso | 0,6 | 0,95 | 20 | 0 | 1,0 | 0 | high | 0,80 | 13,9 min | 53,6K |
| **Oficial, esfuerzo bajo** | 1,0 | 0,95 | 20 | 0 | 1,0 | 0 | **low** | **0,86** (media de 3 pasadas: **0,91**) | **5,3 min** | **17,9K** |
| Oficial sin razonamiento | 0,7 | 0,80 | 20 | 0 | 1,0 | 1,5 | none | 0,75 | 3,0 min | 7,7K |

- Bajar la temperatura o subir la penalización de repetición no mejora la nota y **duplica los tokens**: el modelo razona más vueltas.
- Sin razonamiento es lo más rápido, pero falla cálculo (Hoek-Brown), búsqueda en contexto largo y la cadena de herramientas. Sirve para charla y respuestas rápidas.
- **Mejor equilibrio: muestreo oficial (1,0 / 0,95 / 20 / min_p 0, sin penalizaciones) con esfuerzo de razonamiento bajo.**
- El presupuesto de razonamiento de 6024 tokens que había en LM Studio no se recomienda: corta el razonamiento a mitad, y el esfuerzo bajo consigue lo mismo de forma limpia.

## 7. Configuración recomendada y aplicada

### Runtime (LM Studio → Settings → Runtime)
- **GGUF: Vulkan llama.cpp (Windows) 2.86.1** (antes ROCm 2.86.1). Se deja la actualización automática activada.

### Qwen4 35B A3B Q4_K_M (configuración principal, guardada con «Remember settings»)

| Ajuste de carga | Valor | Motivo |
|---|---|---|
| Context Length | **1 048 576** | El máximo del modelo; con KV q8_0 cabe con 17 GB de GPU libres |
| GPU Offload | 41 (máximo) | Todas las capas en GPU |
| CPU Thread Pool Size | 12 (por defecto) | No influye con todo en GPU |
| Evaluation Batch Size | **4096** | Necesario para el lote físico 2048 |
| Physical Batch Size | **2048** | Lectura del prompt +15 % |
| Max Concurrent Predictions | 4 | Hermes y Bionic a la vez, sin coste para una sola petición |
| Unified KV Cache | Activado | Las 4 peticiones comparten el contexto |
| Context Checkpoints | 32 (por defecto) | No medido aquí. Según la investigación, en modelos híbridos evita releer todo el prompt en cada turno |
| Flash Attention | **Activado** | Sin él, tg −17 % |
| K / V Cache Quantization | **q8_0 / q8_0** | Ahorra 12,5 GB con 1M; sin pérdida en la aguja de 260K |
| Offload KV Cache to GPU | Activado | — |
| Keep Model in Memory | Desactivado | Bloquearía también la RAM |
| Try mmap() | Activado | Carga más rápida |
| On-Demand Tensor Loading | Auto | Sin diferencia medible |
| Number of Experts | 8 (por defecto del modelo) | — |
| MoE Expert Cache / layers on CPU | 0 | Todo en GPU |
| Speculative Decoding | **Draft MTP, 2 tokens** | tg +21 % (53 % de aceptación); 3 y 4 son peores |

Medido con esta configuración exacta (`f10_final`): carga en 27 s; 46,7 GB de GPU dedicada + 4,6 GB compartida; 23,7 GB de RAM libre. pp / tg = 999 / 53,2 con 16K y 876 / 51,0 con 32K; aguja de 125K → 3/3.

| Parámetro del modelo (panel *Model Parameters*) | Valor |
|---|---|
| Temperature | **1,0** |
| Top K | **20** |
| Top P | **0,95** |
| Min P | **Desactivado** (0) |
| Repeat Penalty | **Desactivado** |
| Presence Penalty | Desactivado |
| Reasoning Budget | Desactivado en esta spec; **8.192 desde el 2026-12-13** (spec 012, informe §6). El esfuerzo se fija en cada app; ver abajo |
| Context Overflow | Truncate Middle (por defecto) |

### Qwen4 35B A3B Q8_0 (alternativa, también guardada)
Los mismos ajustes, pero con **Context Length 262 144** y **caché KV f16**: 52 GB de GPU y 9,7 GB de RAM libre. Medido en `f10_final`: pp / tg = 958 / 54,4 con 16K; aguja 3/3.
Con 512K llena la GPU (64 GB) y con 1M deja el sistema sin RAM: no se recomienda.

### Hermes y Bionic
| App | Qué se cambió | Cómo | Comprobación |
|---|---|---|---|
| **LM Studio 0.4.30** | Runtime GGUF → Vulkan 2.86.1. Carga y parámetros de Qwen4 guardados como valores por defecto del modelo: *Library → qwen4-35b-a3b → Load / Inference*, con Reasoning Effort **Low**. Descartado el preset sin guardar del chat (temperatura 0,8 / top_k 40 / repetición 1,1 / min_p 0,05 / presupuesto 6024) | Ventana de la app (control del PC). Fichero resultante: `~\.lmstudio\.internal\user-concrete-model-default-config\qwen\qwen4-35b-a3b.json` (copia en `configuraciones\`) | Carga desde el chat con estos ajustes (1M, 4 en paralelo). Respuesta a 52,9 tok/s con 50,5 % de MTP aceptado |
| **Hermes v0.22.7** | `model.default` y `providers.lmstudio.model` → `qwen/qwen4-35b-a3b`. `agent.reasoning_effort` → `low` (antes `medium`). `agent.reasoning_overrides` con Qwen4 → `low`. **Sin** `context_length` | `config.yaml` con copia previa (`configuraciones\hermes_config_cambios.yaml`) y selector de modelo de la app | El registro del gateway dice `Model context warmed: qwen/qwen4-35b-a3b -> 1048576 tokens (detected)`. LM Studio recibe `reasoning_effort: "low"`. 53,9 tok/s y caché del prompt reaprovechada |
| **Bionic 1.2.3** | Modelo → Qwen4 35B A3B; nivel de razonamiento → **Bajo**. El motor y los valores por defecto los gestiona LM Studio | Selector del cuadro de mensaje (control del PC) | Respuesta correcta en 10 s y título automático correcto, con la misma instancia de LM Studio |

Observaciones de la puesta en marcha:
- **Hermes (app de escritorio)**:
  - Cada sesión usa el esfuerzo del selector (valor inicial = `agent.reasoning_effort`), que manda sobre `reasoning_overrides`. Por eso el global pasa a `low`. Para los demás modelos no cambia nada: Qwen3.6 y Flash Next solo admiten on/off y omiten el campo, y Qwen3.8 27B pasa a `low`.
  - Las pestañas nuevas arrancan con el **último modelo elegido en la interfaz**, no con `model.default`. La primera pestaña de prueba salió con Qwen3.6 y LM Studio lo cargó bajo demanda; se cambió a Qwen4 en el selector y se descargó Qwen3.6.
- **Títulos automáticos del chat de LM Studio con Qwen4**:
  - Fallan con «Conflicting thinking settings: enable_thinking=false with reasoning_effort=…»: LM Studio pide el título sin razonamiento y la plantilla de Qwen4 lo rechaza si el esfuerzo no es «off».
  - Pasa también con «high» (visto en las pruebas), así que no lo causa el cambio a «low». No afecta a las respuestas. Bionic sí pone título bien.
- **Mezcla de idiomas**: en una respuesta de Hermes se coló un carácter chino («y靠近 1») con temperatura 1,0. Es un despiste conocido de los Qwen. Si se repite a menudo, probar temperatura 0,8 en *Inference*; en la fase 5 dio la misma nota.
- **El ajuste guardado es por modelo, no por cuantización**: `qwen4-35b-a3b.json` sirve para las dos variantes. Para usar **Q8_0** hay que cargarlo a mano (selector de variante → Q8_0) y en la ventana de carga poner **Context Length 262144** y quitar la cuantización K/V. Con 1M y q8_0 deja el sistema con 8 GB de RAM y 59 GB de GPU.
- **El 2026-12-10 LM Studio ya estaba en 0.4.30** (las notas decían 0.4.28) y Bionic en 1.2.3 (decían 1.2.0). Fichas actualizadas.

## 8. gufo

Ver `investigacion\02_gufo_viabilidad.md`.
- **No es viable integrarlo como runtime GGUF de LM Studio**: no es un fork de llama.cpp y el sistema de motores de LM Studio es cerrado.
- **Sí es viable como servidor aparte** compatible con OpenAI (por ejemplo `127.0.0.1:8080/v1`), con Hermes y Bionic apuntando a él. Pega: Windows es solo objetivo de desarrollo para gufo y hay que descargar sus GGUF de Unsloth.
- Sus cifras publicadas para Qwen4 (unos 125-135 tok/s de generación y unos 3300 tok/s de lectura) duplicarían las de LM Studio aquí (≈55-65 y ≈1050-1250). Pero son de Linux y no se han medido en este PC.
- Recomendación: probarlo en una spec aparte (011), medido con este mismo banco, antes de cambiar nada en Hermes o Bionic.
- **Resultado (spec 011, 2026-12-11)**: compilado aquí desde el código (el ZIP oficial lo bloquea Defender), lee 3,5-6 veces y genera 1,5-2 veces más rápido que LM Studio con la misma calidad. Se añadió como proveedor aparte con 1M de contexto en Hermes y Bionic; LM Studio sigue de predeterminado. Ver `specs/011-gufo-servidor/informe.md` y `apps/gufo.md`.
