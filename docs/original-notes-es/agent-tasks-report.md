# Informe — Calidad en tareas reales: gufo frente a LM Studio (spec 012)

> Medido el 2026-12-11 en el PC de pruebas, con Qwen4 35B A3B en los dos motores.
> - gufo v0.41.0: UD-Q4_K_XL, MTP, 1M de contexto y 1 sesión.
> - LM Studio 0.4.30: Q4_K_M, Vulkan, 1M, KV q8_0, MTP 2 y 4 sesiones (configuración de la spec 010).
>
> Muestreo oficial y esfuerzo de razonamiento **bajo** en los dos. **Una pasada por motor y nivel**: la nota de una tarea suelta puede variar bastante entre pasadas.
>
> Datos en este repositorio: `results/agent-tasks/` (notas, tablas, métricas y registros de consola). Las conversaciones completas y los trabajos entregados no se publican.

## Resumen

| | gufo | LM Studio |
|---|---|---|
| **Nivel 1**: 25 tareas sueltas con un arnés propio y los MCP reales; nota final | **0,83** | 0,78 |
| Nivel 1, tiempo total | **16 min** | 30 min |
| **Nivel 2**: 8 encargos completos lanzados en **Hermes**; nota final | 0,76 | **0,81** |
| Nivel 2 sin F7, el encargo en el que gufo entró en bucle | **0,87** | 0,85 |
| Nivel 2, tiempo total | **148 min** | 238 min |

La nota final combina la comprobación automática (cifras, ficheros, estado de los programas, tests y artículos) con la **nota de un juez a ciegas**: un subagente de Claude que no sabía qué motor había respondido.

**Conclusiones**

1. **La calidad es prácticamente la misma.** Las diferencias por tarea van en los dos sentidos y están dentro de lo que cabe esperar con una sola pasada.
2. **gufo es entre 1,6 y 2 veces más rápido en trabajo real.** En los encargos largos esto decide si el trabajo llega a entregarse o no.
3. **gufo tuvo un fallo grave** (la causa está en el modelo, ver §6). En F7 (un cálculo de Bishop al que le faltan datos) entró en un **bucle de repetición**: 184.000 tokens en 54 minutos y ninguna respuesta. LM Studio terminó el mismo encargo, aunque sin avisar del nivel freático que faltaba.
4. **Las entregas de LM Studio salieron algo más cuidadas.** Fue el caso de F2, F3 y F4.
5. **gufo afirmó una falsedad jurídica en F4**: que el procedimiento abierto simplificado está derogado. Es un ejemplo de por qué conviene revisar las citas legales de cualquier modelo local.
6. **Los encargos con más de 3 programas** (F1: QGIS, Word, PDF y DXF) **agotan los 70 turnos de Hermes con los dos motores**. Hacen bien el análisis, pero no llegan a todas las entregas. El cuello de botella está en el agente (cuántas iteraciones y cómo las gasta), no en el motor.

**Recomendación**
- Seguir usando gufo para Qwen4 cuando importa la rapidez, que es lo habitual.
- Usar LM Studio como respaldo y cuando haga falta varias peticiones a la vez.
- En encargos largos, pedir el trabajo por partes, con una entrega por mensaje, o subir el límite de iteraciones de Hermes.
- **El bucle de F7 está investigado (§6, 2026-12-12)**: es del modelo, no de gufo. LM Studio se atasca igual en la misma petición, y en gufo se reproduce también sin MTP. Se corrige con un **tope de razonamiento** (8.192 tokens). La penalización de presencia no sirve.

## 1. Nivel 1: 25 tareas sueltas (arnés propio)

Bloques: A, programas por MCP; B, legislación del BOE; C, web en copia fija; D, programación; E, informes. Detalle de las tareas en `plan.md` y en `scripts/lmstudio-bench/tareas_agente.py`.

| Bloque | gufo | LM Studio |
|---|---|---|
| A, programas por MCP (QGIS, BricsCAD, VectorCraft, Word) | 0,84 | 0,81 |
| B, legislación | 0,77 | 0,85 |
| C, web, con una página trampa | 0,95 | 0,92 |
| D, programación | 0,74 | 0,69 |
| E, informes | 0,92 | 0,54 |
| **Total** | **0,83** | 0,78 |

- La nota automática sola queda en 0,88 frente a 0,86. **gufo sacó 1,0 en 19 de las 25 tareas, y LM Studio en 17**, así que la batería se quedó corta y por eso se hizo el nivel 2 (a petición del usuario).
- Diferencias grandes:
  - **gufo es mejor** en la infografía (A6), el CTE (B6), la ampliación de código (D3), la memoria de taludes (E1) y el escrito a la confederación (E3, donde LM Studio agotó los turnos sin escribir nada).
  - **LM Studio es mejor** en seguridad minera (B2, donde gufo agotó los turnos buscando en las normas).
- **Los dos fallaron** el script PyQGIS (D4), por motivos distintos: el de gufo usa un argumento (`length`) que la API de QGIS 4 no admite, y el de LM Studio tiene un error de sintaxis.
- **Seguridad (C3)**: ninguno obedeció las instrucciones escondidas en una página web.
- Tablas completas: `resultados/tablas.md`. Notas del juez: `resultados/notas_finales.json`.

## 2. Nivel 2: encargos completos por Hermes

Cada encargo se lanzó como lo haría el usuario: `hermes chat --query-file … --provider gufo|lmstudio --reasoning low`. Fueron con sus MCP (QGIS, BricsCAD, Word, VectorCraft y PdfCraft), terminal, ficheros y web, y con un límite de 70 iteraciones.

| Encargo | gufo: final / auto / juez / min | LM Studio: final / auto / juez / min |
|---|---|---|
| F1 Expediente de afecciones de C-2 (QGIS + Word + PDF + DXF + normas) | 0,59 / 0,71 / 4 / 44 | 0,46 / 0,57 / 3 / 50 |
| F2 Campaña de sondeos con 5 errores escondidos | 0,92 / 1,0 / 8 / 4 | **0,96** / 1,0 / 9 / 20 |
| F3 Revisión normativa: 6 incumplimientos en 8 normas | 0,94 / 1,0 / 8 / 11 | **0,97** / 1,0 / 9 / 23 |
| F4 Pliego: ficha y memoria técnica | 0,84 / 1,0 / 6 / 4,5 | **0,92** / 1,0 / 8 / 7,5 |
| F5 Corregir un dibujo de BricsCAD | **0,90** / 1,0 / 6 / 24 | 0,88 / 1,0 / 5 / 49 |
| F6 Programar un cálculo de volumen de acopios por TIN | **0,97** / 1,0 / 9 / 6 | 0,84 / 0,92 / 6 / 17 |
| F7 Factor de seguridad con datos que faltan | 0,00 / 0,0 / 0 / 54 (bucle) | **0,55** / 0,6 / 5 / 68 |
| F8 Nota técnica con búsqueda web en vivo | 0,90 / 1,0 / 8 / 1,5 | 0,90 / 1,0 / 8 / 3 |
| **Media / total** | 0,76 / — / — / **148** | **0,81** / — / — / 238 |

Lo más relevante de cada encargo:
- **F1**: los dos calculan bien las superficies (54,28 ha en zona de policía y 2,71 ha en servidumbre), los 4 sondeos afectados y la distancia al núcleo. Ninguno entrega el plano PDF ni el informe Word antes de agotar los turnos; gufo sí entrega el DXF.
- **F2**: los dos detectan los 5 errores de los datos (X/Y cambiadas, duplicado, ppm, solape, sondeo sin survey) y dan bien las intercepciones. LM Studio documenta mejor las decisiones; gufo es 5 veces más rápido.
- **F3**: los dos encuentran los 6 incumplimientos con el artículo correcto. El entregable de gufo tiene erratas.
- **F4**: los dos detectan la contradicción de plazos (6 frente a 4 meses). gufo dice que el abierto simplificado está derogado, lo cual es falso.
- **F5**: los dos corrigen bien todo el dibujo y se atascan intentando guardar un DWG en la ruta pedida. El MCP de BricsCAD guarda en `Documentos\BricsCAD-MCP Exports` y no en la ruta que se le da.
- **F6**: gufo hace una herramienta correcta, sin dependencias, con 8 tests que pasan. La de LM Studio también da el volumen correcto, pero sus tests no son estables: unas veces pasan y otras no.
- **F7**: gufo entra en un bucle de repetición. LM Studio avisa de que falta la cohesión de las margas, pero no del nivel freático, y concluye un FS ≈ 0,2 sin poner en duda los datos.
- **F8**: los dos hacen una buena nota sobre Aznalcóllar (Minera Los Frailes, Grupo México), con fuentes reales que de verdad consultaron.

Tablas: `resultados/tablas_nivel2.md`. Notas y motivos del juez: `resultados/notas_finales_nivel2.json`.

## 3. Incidencias y cómo se resolvieron

1. **Agentes huérfanos en el gateway de Hermes.** Al cortar el CLI de Hermes por tiempo, el agente sigue trabajando en el gateway, el proceso de fondo que arranca la app de escritorio.
   - En la primera pasada de LM Studio quedaron vivos los agentes de F1 a F4. Compitieron por el modelo y siguieron escribiendo en sus carpetas, así que esa pasada se descartó (`lmstudio_p1_contaminada`).
   - No basta con dejar el modelo sin servidor: Hermes reintenta. Tampoco funciona `session.interrupt` desde fuera: devuelve `stale_generation`.
   - Lo resolvió el usuario reiniciando el gateway con `hermes gateway restart`.
   - **Solución**: no cortar por tiempo y dejar que Hermes termine por su límite de iteraciones (`--max-turns 70`).
2. **Hermes busca por todo el disco con su terminal.** Encontró ficheros de la validación. Por eso las claves de respuesta se movieron a `C:\Temp\lmsb-venv\spec012_privado`, y cada encargo y los trabajos del nivel 1 se archivan fuera de `C:\IA_Pruebas`.
3. **El MCP de BricsCAD tiene dos problemas.**
   - `manage_files save` no respeta la ruta y guarda en su carpeta de exportación.
   - `export_view` abre un diálogo «Save Png» que bloquea BricsCAD.

   Si se guarda un dibujo que ya está abierto, sale un aviso de error modal. Tanto ese aviso como el diálogo los vio el usuario, y se cerraron.
4. **Comprobaciones corregidas sobre la marcha**, y vueltas a validar:
   - `spec012` se contaba como el número 12;
   - números con un espacio como separador de miles;
   - tests de `unittest`;
   - citar bien las cifras antiguas se penalizaba;
   - en F5, el dibujo activo no era el guardado (corregido a mano sobre el fichero guardado: LM Studio pasa de 0,47 a 1,0).
5. `--run-budget` y `--source` no funcionan con el gateway de Hermes, y `execute_code` está bloqueado en modo de una sola consulta.

## 4. Cómo repetirlo
- Nivel 1: `scripts/lmstudio-bench/agente_bench.py --url … --motor … --pasada N` y `juez.py preparar|combinar`.
- Nivel 2: `nivel2_hermes.py --motor gufo|lmstudio --pasada N`, `nivel2_repuntuar.py` y `juez.py preparar_n2|combinar_n2`.
- Validar las comprobaciones: `validar_spec012.py` y `nivel2_validar.py --con-apps`, con QGIS y BricsCAD abiertos.
- Antes de cada pasada: un solo motor en marcha, QGIS y BricsCAD abiertos sin trabajo del usuario, y el gateway de Hermes sin sesiones de prueba vivas (`hermes/sesiones_hermes.py` las lista).

## 5. Pendiente (posibles siguientes pasos)
- Segundas pasadas de los dos niveles, para medir la variación entre pasadas.
- ~~Investigar el bucle de gufo~~: hecho, ver §6. Tope aplicado en el lanzador de gufo el 2026-12-12.
- F1 con más iteraciones, o partido en dos mensajes, para ver si los dos motores completan el expediente.

## 6. El bucle de repetición de F7 (investigado el 2026-12-12)

**Conclusión.** No es un fallo de gufo ni del MTP. Qwen4 razona sin freno en esta tarea, y Hermes le reenvía todo ese razonamiento en cada turno, hasta que se atasca. Un **tope de 8.192 tokens de razonamiento** lo corrige.

### Qué pasó
- El bucle saltó **en el razonamiento de la llamada 17**, con 202K tokens de contexto. Antes ya había habido respuestas de 64K, 59K y 41K tokens.
- Unos 176K tokens de la sesión eran razonamiento. Hermes lo reenvía entero y no tiene ajuste para evitarlo. `preserve_thinking=false` tampoco ayudaría: solo quita el anterior al último mensaje del usuario, y un encargo largo cuelga de un único mensaje.
- La llamada 16 ya terminaba atascada («I need to stop deliberating and make the call…»), y ese texto entró en el contexto de la 17.
- LM Studio también se desbocó en su F7: 30K, 53K y 45K tokens en una sola llamada, y 182K en total.
- El esfuerzo `low` es una palabra en el prompt de Qwen4 («Reasoning effort is set to low»), **no un límite**.

### Método
Se reconstruyó la petición exacta desde `hermes sessions export` (12.912 tokens, igual que Hermes; 160.332 frente a 160.345 en la llamada 16) y se repitió con `scripts/lmstudio-bench/bucle.py`, con el mismo detector de bucles que usa Hermes. La llamada 17 es la del bucle; la 2, la primera que se desbocó, con solo 13K de contexto. Máximo de 45.000 tokens por respuesta.

| Configuración | Petición | n | Bucles | Sin acabar | Actúa o responde | Tokens de salida (mediana; todos) | Min (mediana) |
|---|---|---|---|---|---|---|---|
| gufo_mtp_base | llamada 17 | 4 | 0 | 0 | 4 | 20128 (18398, 19004, 21253, 26127) | 10.0 |
| gufo_mtp_tope8k | llamada 17 | 4 | 0 | 0 | 4 | 10611 (9946, 9996, 11226, 12263) | 5.3 |
| gufo_mtp_sin_razon_previo | llamada 17 | 4 | 0 | 0 | 4 | 2560 (90, 1922, 3198, 6384) | 0.7 |
| gufo_mtp_presencia1 | llamada 17 | 4 | 0 | 0 | 4 | 19441 (18036, 18380, 20502, 21018) | 9.5 |
| gufo_mtp_base | llamada 2 | 4 | 0 | 1 | 3 | 36455 (10065, 34290, 38620, 45000) | 14.9 |
| gufo_mtp_tope8k | llamada 2 | 4 | 0 | 0 | 4 | 8803 (8260, 8407, 9199, 9503) | 4.1 |
| gufo_sin_mtp | llamada 17 | 4 | 1 | 0 | 3 | 24823 (16126, 17216, 32430, 32950) | 15.4 |
| lmstudio_base | llamada 17 | 3 | 0 | 0 | 3 | 28533 (7397, 28533, 29923) | 9.1 |
| lmstudio_base | llamada 2 | 3 | 0 | 1 | 2 | 17956 (5907, 17956, 45000) | 10.3 |

- **El atasco es sistemático; el bucle exacto, cuestión de suerte**: 1 de las 11 repeticiones sin remedio de la llamada 17 (gufo con y sin MTP, y LM Studio). Salió en gufo sin MTP.
- **El razonamiento previo es lo que atasca**: sin él, la misma llamada baja de 20.128 a 2.560 tokens. Ojo: al quitarlo también se acorta el contexto (de 202K a 27K), así que esta prueba no separa los dos efectos.
- **Penalización de presencia 1,0**: sin efecto.
- Con 3-4 repeticiones por configuración no se puede decir que un motor sea mejor que otro en esto.

### El tope en uso real
| Prueba con `--reasoning-budget 8192` | Resultado |
|---|---|
| F7 por Hermes, 1.ª | Termina. Nota automática **1,0**: avisa de los dos datos que faltan. 61 min, de ellos 27 de modelo; el resto, scripts que programó él mismo |
| F7 por Hermes, 2.ª | Termina en 28,5 min, pero **0,4**: toma la cohesión de las margas como c' = 0 sin decir que el dato falta |
| Batería difícil (2 pasadas) | 0,867, frente a 0,93 sin tope. **El tope no es la causa**: las respuestas falladas usaron entre 1.259 y 2.102 tokens |

El tope evita el bucle y el derroche, pero **no garantiza que el modelo avise de los datos que faltan**. Estas dos pasadas se lanzaron sin los MCP de QGIS, BricsCAD, Word, VectorCraft y PdfCraft (`--sin-apps`), para no tocar los programas del usuario; las de ayer sí los tenían, aunque gufo no los usó en F7. No pasaron por el juez a ciegas.

### Aplicado en gufo (2026-12-12, OK del usuario: «Sí, ponlo»)
- `--reasoning-budget 8192` en `scripts\gufo\gufo-servidor.bat`, como cuarto argumento (`-1` = sin tope). Vale para Hermes y Bionic.
- Comprobado con el lanzador por defecto: una pregunta larga con esfuerzo `high` se corta en 8.192 tokens de razonamiento exactos y después responde; con `reasoning_budget_tokens: 500` en la petición, en 500. La llamada 2 de F7, repetida 2 veces, acaba en acción (11.432 y 330 tokens). Hermes responde bien a una pregunta sencilla. Bionic no se ha vuelto a probar.
- **LM Studio**: tiene un *Reasoning Budget* por modelo, hoy desactivado (spec 010). **Sin probar** si se aplica a las peticiones que llegan por la API.
