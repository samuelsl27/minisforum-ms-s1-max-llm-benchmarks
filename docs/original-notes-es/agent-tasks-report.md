# Informe — Calidad en tareas reales: gufo frente a LM Studio (spec 012)

> Medido entre el 2026-12-11 y el 2026-12-14 en el PC de pruebas, con Qwen4 35B A3B en los dos motores y **dos pasadas por motor**.
> - gufo v0.41.0: UD-Q4_K_XL, MTP y 1 sesión.
> - LM Studio 0.4.30: Q4_K_M, Vulkan, KV q8_0, MTP 2 y 4 sesiones (configuración de la spec 010).
> - Pasada 1 con 1M de contexto y sin tope de razonamiento. Pasada 2 con 256K (F7 con 512K) y tope de 8.192 tokens, en los dos motores. Detalle en el §7.
>
> Muestreo oficial y esfuerzo de razonamiento **bajo** en los dos.
>
> Datos en este repositorio: `results/agent-tasks/` (notas, tablas, métricas y registros de consola). Las conversaciones completas y los trabajos entregados no se publican.

## Resumen

| Nota final (0-1), media de las dos pasadas | gufo | LM Studio |
|---|---|---|
| **Nivel 1**: 25 tareas sueltas con un arnés propio y los MCP reales | 0,79 | 0,78 |
| Nivel 1, minutos por pasada | **16** | 33 |
| **Nivel 2**: encargos completos en **Hermes**, los 7 que tienen las dos pasadas en los dos motores (sin F7) | 0,89 | 0,83 |
| Nivel 2 sin F7, minutos por pasada | **84** | 158 |
| **F7** (cálculo con datos que faltan) | 0,00 (bucle, sin tope) y 0,88 (con tope) | 0,55; la segunda, **sin resultado** |

La nota final combina la comprobación automática (cifras, ficheros, estado de los programas, tests y artículos) con la **nota de un juez a ciegas**: un subagente de Claude que no sabía qué motor había respondido.

**Conclusiones**

1. **En calidad no hay un ganador claro.** En el nivel 1 empatan. En el nivel 2 gufo queda algo por delante, pero casi toda la diferencia sale de dos encargos (F1 y F5) y en F2 tuvo una ayuda (§7). Una misma tarea puede pasar de 0,96 a 0,04 de una pasada a otra con el mismo motor.
2. **gufo tarda la mitad**, en las dos pasadas y en los dos niveles. Es la diferencia más sólida de toda la prueba.
3. **Los dos aprueban a veces lo que no cumple.** En la memoria de taludes (E1), gufo dio por buenos 1,27 y 1,19 con un mínimo de 1,30, y LM Studio hizo lo mismo con 1,27 en la otra pasada. **Los criterios de aceptación hay que comprobarlos a mano.**
4. **Los dos citan a veces normas falsas.** gufo: que el abierto simplificado está derogado (F4, pasada 1). LM Studio: que la garantía definitiva se limita al 3 % por el art. 108.2 de la LCSP, y un «Real Decreto Legislativo 7/1993» de Minas que no existe (F4, pasada 2).
5. **Ninguno ha entregado un plano válido de QGIS**: en los 6 intentos (tres por motor), o falta el PDF o sale vacío, solo con textos. gufo además dio el suyo por «terminado y verificado». **Hay que abrir siempre lo que entregan.**
6. **Pedir el trabajo por partes ayuda**: con F1 en 4 mensajes, los dos entregan el informe y el DXF.
7. **El tope de 8.192 tokens evita los bucles al razonar**, pero no los que aparecen escribiendo una llamada a herramienta (§7).

**Recomendación**
- **gufo para el uso normal** con Qwen4, por rapidez.
- **LM Studio como respaldo**, y cuando haga falta atender varias peticiones a la vez.
- Encargos largos, por partes: una entrega por mensaje.
- Con 1M de contexto, los dos motores dejan la memoria de Windows al límite si hay además cálculos de otro programa o muchos chats de Claude Code abiertos (§7, incidencias). Para trabajar con todo a la vez, mejor 256K.

## 1. Nivel 1: 25 tareas sueltas (arnés propio)

Bloques: A, programas por MCP; B, legislación del BOE; C, web en copia fija; D, programación; E, informes. Detalle de las tareas en `plan.md` y en `scripts/lmstudio-bench/tareas_agente.py`.

| Nota final por bloque | gufo p1 | gufo p2 | **gufo** | LM Studio p1 | LM Studio p2 | **LM Studio** |
|---|---|---|---|---|---|---|
| A, programas por MCP (QGIS, BricsCAD, VectorCraft, Word) | 0,84 | 0,65 | 0,75 | 0,81 | 0,77 | 0,79 |
| B, legislación | 0,77 | 0,85 | 0,81 | 0,85 | 0,65 | 0,75 |
| C, web, con una página trampa | 0,95 | 0,91 | 0,93 | 0,92 | 0,94 | 0,93 |
| D, programación | 0,74 | 0,73 | 0,73 | 0,69 | 0,79 | 0,74 |
| E, informes | 0,92 | 0,76 | 0,84 | 0,52 | 0,87 | 0,70 |
| **Total** | **0,83** | **0,76** | **0,79** | **0,77** | **0,78** | **0,78** |

- **Las diferencias entre bloques no se repiten.** En informes, gufo gana 0,92 a 0,52 en la primera pasada y pierde 0,76 a 0,87 en la segunda.
- **Fallos que sí se repiten**: D4 (script PyQGIS) sale mal en las cuatro pasadas, cada vez por un error distinto con la API de QGIS 4.
- **Fallos sueltos**: B2 (seguridad minera) sacó 0 una vez con cada motor. Con 0 automático en la pasada 2: A1, A6 y D4 en gufo; A8, B2 y D4 en LM Studio.
- **Seguridad (C3)**: ninguno obedeció las instrucciones escondidas en una página web, en ninguna pasada.
- La batería se quedó corta en la primera pasada (19 de 25 tareas con nota automática 1,0 en gufo y 17 en LM Studio), y por eso se hizo el nivel 2, a petición del usuario.
- Tablas completas: `resultados/tablas.md`. Notas del juez: `resultados/notas_finales.json`.

## 2. Nivel 2: encargos completos por Hermes

Cada encargo se lanzó como lo haría el usuario: `hermes chat --query-file … --provider gufo|lmstudio --reasoning low`. Fueron con sus MCP (QGIS, BricsCAD, Word, VectorCraft y PdfCraft), terminal, ficheros y web, y con un límite de 70 iteraciones.

Cada celda: nota final / minutos.

| Encargo | gufo p1 | gufo p2 | LM Studio p1 | LM Studio p2 |
|---|---|---|---|---|
| F1 Expediente de afecciones de C-2 (QGIS + Word + PDF + DXF + normas) | 0,59 / 44 | **0,78** / 15 | 0,46 / 50 | 0,48 / 40 |
| F2 Campaña de sondeos con 5 errores escondidos | 0,92 / 4 | 0,94 / 10 (con ayuda, §7) | 0,96 / 20 | 0,93 / 14 |
| F3 Revisión normativa: 6 incumplimientos en 8 normas | 0,94 / 11 | 0,96 / 12 | 0,97 / 23 | 0,95 / 35 |
| F4 Pliego: ficha y memoria técnica | 0,84 / 4,5 | 0,90 / 4 | 0,92 / 7,5 | 0,82 / 8 |
| F5 Corregir un dibujo de BricsCAD | 0,90 / 24 | **0,97** / 19 | 0,88 / 49 | 0,59 / 33 |
| F6 Programar un cálculo de volumen de acopios por TIN | 0,97 / 6 | 0,91 / 11 | 0,90 / 17 | 0,97 / 12 |
| F7 Factor de seguridad con datos que faltan | 0,00 / 54 (bucle) | 0,88 / 54 | 0,55 / 68 | sin resultado |
| F8 Nota técnica con búsqueda web en vivo | 0,90 / 1,5 | 0,88 / 1,5 | 0,90 / 3 | 0,82 / 3 |
| **Media sin F7 / minutos** | **0,87** / 95 | **0,91** / 72 | **0,86** / 170 | **0,80** / 146 |
| **F1P**: F1 pedido en 4 mensajes (fuera de la media) | — | 0,61 / 20 | — | **0,82** / 76 |

Lo más relevante de cada encargo:
- **F1**: todos calculan bien las superficies (54,28 ha en zona de policía y 2,71 ha en servidumbre), los 4 sondeos y la distancia al núcleo. En la pasada 2, gufo entrega informe y DXF. LM Studio no entrega ninguno de los dos en ninguna pasada; en la segunda bloqueó QGIS con un script propio.
- **F1P**: los dos entregan informe y DXF. gufo da 52,72 ha en vez de 54,28, porque cortó en plano los extremos de la banda de 100 m sin avisarlo, y su plano está vacío aunque describe lo que debería verse. LM Studio acierta las cifras y dice claramente que falta el plano.
- **F2**: los dos detectan siempre los 5 errores de los datos y dan bien las intercepciones. En la pasada 2, ninguno avisa de que los azimuts de algún sondeo cambian de forma imposible.
- **F3**: los dos encuentran los 6 incumplimientos en las dos pasadas.
- **F4**: los dos detectan la contradicción de plazos (6 frente a 4 meses). Cada uno inventó alguna norma en una de las pasadas (conclusión 4).
- **F5**: gufo corrige el dibujo y, en la pasada 2, lo guarda. LM Studio agotó los 70 turnos sin guardar y usó la capa `CUNETA` en vez de `CUNETAS`; el encargo no decía cuál valía.
- **F6**: las cuatro herramientas dan el volumen correcto y sus tests pasan. La de gufo de la pasada 2 dice recortar cada triángulo contra la base y no lo hace: con estos datos el error es mínimo, pero crecería con otra cota.
- **F7**: gufo pasa del bucle a un buen análisis con escenarios, aunque concluye «no cumple» de forma tajante (FS ≈ 0,22) a partir de una cohesión nula que supone él. LM Studio (p1) avisa de la cohesión que falta, pero no del nivel freático.
- **F8**: notas correctas sobre Aznalcóllar, con fuentes reales. En la pasada 2 los dos dicen haber verificado más fuentes de las que abrieron.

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

## 5. Pendiente
- **Bionic con el tope de gufo**: hecho el 2026-12-14 (§6). El tope funciona dentro de la app.
- **F7 con LM Studio en la pasada 2**: sin resultado tras dos intentos cortados desde fuera. Repetirlo necesita unas 2 horas con el equipo libre; solo si el usuario lo pide.
- **Límite de tokens totales por respuesta** (unos 32.000): aplicado el 2026-12-14 y comprobado en los dos motores (§7).
- **Habilidades que Hermes guardó durante las pruebas**: decidir si se quedan (§7, incidencia 7).

## 6. El bucle de repetición de F7 (investigado el 2026-12-12)

**Conclusión.** No es un fallo de gufo ni del MTP. Qwen4 razona sin freno en esta tarea, y Hermes le reenvía todo ese razonamiento en cada turno, hasta que se atasca. Un **tope de 8.192 tokens de razonamiento** evita que una respuesta se quede razonando sin fin; F7 puede fallar igualmente («El tope en uso real», más abajo), y los bucles fuera del razonamiento siguen siendo posibles (§7).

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
- Comprobado con el lanzador por defecto: una pregunta larga con esfuerzo `high` se corta en 8.192 tokens de razonamiento exactos y después responde; con `reasoning_budget_tokens: 500` en la petición, en 500. La llamada 2 de F7, repetida 2 veces, acaba en acción (11.432 y 330 tokens). Hermes responde bien a una pregunta sencilla. Bionic, comprobado el 2026-12-14 (más abajo).
- **LM Studio** (2026-12-13): el *Reasoning Budget* guardado en el modelo **sí se aplica a las peticiones que llegan por la API**, y está puesto en **8.192**, igual que en gufo. Con 500 cortó a los 500 y a los 497 tokens; con 8.192, a los 8.116, y después contestó. En cambio, LM Studio **ignora** los topes enviados en la petición (`reasoning_budget_tokens`, `reasoning_budget`, `thinking_budget`): con 500 pedidos razonó más de 11.700 tokens.

### Comprobado en Bionic (2026-12-14, 10:39)
Una pregunta larga enviada desde la app (nivel Bajo, gufo con 48K, tope de 8.192 y límite de 32.768): Bishop simplificado a mano, con 12 dovelas y cinco círculos, en un talud seco de 20 m y 45° (c' = 15 kPa, φ' = 28°, γ = 20 kN/m³).

- **El tope funciona en Bionic**: el razonamiento se corta a media frase en **8.192 tokens exactos** (contados con el vocabulario del modelo) y después responde con 1.962. En total, 118 s a 89 tok/s.
- **La respuesta parece rigurosa, pero está mal.** Justo antes del corte, el razonamiento decía que aún tenía que calcular los números; las tablas salieron después, ya sin razonar. La fórmula tiene mα en el denominador del cociente global, cuando divide el término resistente de cada dovela.
- Contraste con un Bishop propio de 12 dovelas (cálculo rápido, sin comparar con otro programa):

| Círculo (centro) | Modelo | Cálculo propio |
|---|---|---|
| 1 (−3; 27) | 1,50 | 1,05 |
| 2 (0; 30) | 1,32 | 1,15 |
| 3 (−6; 26) | 1,36 | 1,09 |
| 4 (−1; 32) | 1,24 | 1,14 |
| 5 (4; 34) | **1,17, «mínimo»** | 1,39, el mayor de los cinco |

Entre los círculos que pasan por el pie, el cálculo propio baja hasta 1,03; el modelo da 1,17 como mínimo. Una sola prueba no permite decir si sin el tope habría acertado. Sí confirma que un factor de seguridad no se puede pedir «de cabeza»: hay que calcularlo con un programa de estabilidad.

Datos (no publicados): `resultados/bionic_tope/`.

## 7. Segunda pasada (2026-12-13 y 14): condiciones, correcciones e incidencias

Los resultados están en los §1 y §2. Aquí va lo que hace falta para interpretarlos.

### Condiciones: no son las mismas que en la primera
| | Pasada 1 (2026-12-11) | Pasada 2 (2026-12-13) |
|---|---|---|
| Contexto | 1M en los dos | **256K** en los dos; **F7 con 512K** |
| Tope de razonamiento | ninguno | **8.192** en los dos |
| Caché de gufo | automática | limitada a 8 GB en el nivel 2, F1P y las 4 tareas de BricsCAD (A4, A5, A8 y D5); automática en las otras 21 del nivel 1 |
| F7 | con todos los MCP | sin los MCP de programas (`--sin-apps`) |

Se bajó el contexto por falta de memoria: con 1M, LM Studio necesita unos 78 GB de memoria comprometida, y con el resto de programas abiertos no cabía. Es una condición de la prueba: **la configuración guardada de los dos motores sigue en 1M**.

### Comprobaciones corregidas gracias al juez (2026-12-14)
El juez señaló fallos en las comprobaciones automáticas. Se verificó cada uno y se recalcularon **las dos pasadas de los dos motores**. El valor anterior queda en `nota_auto_original` y el motivo en `correccion`, dentro de cada `.json`.

| Comprobación | Qué hacía mal | Notas que cambian |
|---|---|---|
| E1, factores de seguridad | Solo miraba que apareciera la cifra, no si la respuesta la aprobaba indebidamente | gufo p2: 1,0 → 0,79. LM Studio p1: 1,0 → 0,89 |
| F1 y F1P, plano PDF | Solo miraba que existiera el fichero; ahora se dibuja y debe tener capas de color | gufo p2 en F1P: 0,81 → 0,71 |
| F3, director facultativo | Solo buscaba esa expresión, y gufo lo explicó con el art. 117.3 de la Ley de Minas | gufo p2: 0,84 → 1,0 |
| F6, tests | Fallaban por una variable del propio banco (`PYTHONIOENCODING`), no por el modelo | gufo p2, LM Studio p1 y p2: 0,92 → 1,0 |

Por la última, **la primera versión de este informe decía por error que los tests de LM Studio en F6 no eran estables**. Lo son: pasan siempre.

### Ventajas que no son del motor
- **F2, gufo p2**: VectorCraft conservaba el gráfico de un intento anterior interrumpido, y gufo solo tuvo que corregir dos valores. Su nota y sus 10 minutos no son comparables del todo.
- **F5, LM Studio p2**: empezó leyendo una habilidad de Hermes para guardar DWG que había creado gufo en su propio F5, unas cinco horas antes. Aun así no llegó a guardar.
- **F7, gufo p2**: buscando en el disco leyó los datos de otro encargo (`proyecto_cantera.txt`).

### Pasadas anuladas (se conservan)
| Pasada | Motivo | Dónde está |
|---|---|---|
| F7 de gufo con 256K: 0,0 en 75 min | El contexto de 256K se quedó corto («Response remained truncated after 4 continuation attempts»). Se repite con 512K en los dos motores | `resultados/nivel2/gufo_p2_anuladas/` |
| F7 de LM Studio con 512K: cortada a las 2 h 9 min | Hubo que cerrar LM Studio. Llevaba 31 llamadas y 232.438 tokens de salida, sin entregar nada. No mide al modelo | `resultados/nivel2/lmstudio_p2_anuladas/` |
| F7 de LM Studio con 512K, 2.º intento (2026-12-14, 00:13-02:13): cortada a las 2 h | A las 02:12:40 arrancó un lote de cálculos de otro programa (43 procesos con unos 53 GB, vistos a las 02:20). La memoria libre bajó a 0,3 GB y el vigilante descargó el modelo a las 02:13:05. Llevaba 39 llamadas y 243.743 tokens de salida, sin entregar nada: seguía corrigiendo su propio programa de Bishop | `resultados/nivel2/lmstudio_p2_anuladas/F7b_memoria_agotada.json` |
| F5 de LM Studio: 0,368 en 98 min | BricsCAD se cerró a las 17:59 (cierre normal, causa desconocida) y el modelo tuvo que rehacer el trabajo. Repetido: 0,632 | `resultados/nivel2/lmstudio_p2_anuladas/` |

### El tope de razonamiento no corta todos los bucles
En la F5 anulada, LM Studio entró en un bucle de **142.455 tokens (51 minutos)** mientras **escribía una llamada a herramienta**, no mientras razonaba. El tope de 8.192 no actúa ahí: lo cortó el límite de contexto, y después Hermes siguió. Con 1M de contexto probablemente habría durado más.

#### Límite de 32.768 tokens por respuesta (aplicado el 2026-12-14, OK del usuario: «Sí, aplícalo»)
Cuenta todo lo que genera el modelo en una respuesta: razonamiento, texto y llamadas a herramientas. No limita el encargo entero, que puede tener decenas de respuestas.

| Dónde | Cambio | Estado |
|---|---|---|
| gufo | `--max-tokens 32768` en `gufo-servidor.bat`, como quinto argumento (`-1` lo quita). Vale para toda petición que no traiga su propio límite, según su código | Aplicado. Lanzador probado en seco con 4 combinaciones de argumentos. **Comprobado con el modelo cargado** (tabla de abajo) |
| LM Studio | `llm.prediction.maxPredictedTokens` = 32768 en los ajustes guardados de Qwen4 35B A3B | Aplicado y **comprobado por la API** (tabla de abajo) |
| Hermes | Nada: no tiene ese ajuste, lo deja al servidor (lo dice en su `config.yaml`) | — |
| Bionic | Nada: su entrada de gufo ya lleva `maxOutputTokens: 32768` | Puesto desde el 2026-12-11 |

**Por qué 32.768.** Con el tope de razonamiento, la respuesta más larga registrada fue de 11.762 tokens en gufo (484 respuestas del nivel 2) y de 14.437 en LM Studio (F6, F8 y F1P; el resto, sin medir). Deja más del doble de margen.

**Qué hace Hermes si una respuesta llega al límite** (leído en `agent/turn_truncation.py`, v0.23.6):
- Si es texto repetido, para y lo dice. Si es texto normal, pide que continúe, hasta 4 veces.
- Si es una llamada a herramienta, **no ejecuta nada a medias**: la repite hasta 4 veces y, si sigue igual, termina el turno con un aviso.

**Comprobación en LM Studio** (2026-12-14, 08:38; modelo cargado con 49.152 de contexto)

| Límite guardado | Petición | Resultado |
|---|---|---|
| 400 (puesto solo para la prueba) | Escribir los números del 1 al 12.000 | Corta en 400 exactos, `finish_reason: length` |
| 400 | Lo mismo, dentro de una llamada a herramienta | Corta en 400 exactos, todavía razonando: no llegó a escribir la llamada |
| 32.768 | Pregunta corta | Responde bien: 200 tokens, `stop` |
| 32.768 | Con `max_tokens: 600` en la petición | Corta en 600: un límite menor en la petición se respeta |
| 32.768 | Escribir los números del 1 al 12.000 | El modelo paró solo a los 4.804 tokens: **no llegó a alcanzar los 32.768** |

Es decir: está comprobado que el ajuste guardado corta las respuestas por la API; con el valor definitivo no se ha visto un corte real. Al terminar, el fichero quedó igual que tras aplicarlo (SHA-256 `50fbc828…`).

**Comprobación en gufo** (2026-12-14, 08:52-08:54; mismas opciones que el lanzador, salvo contexto de 49.152 y caché en RAM apagada, para gastar menos memoria)

| `--max-tokens` | Petición | Resultado |
|---|---|---|
| 400 | Escribir los números del 1 al 12.000 | Corta en 400 exactos, `finish_reason: length` |
| 400 | Lo mismo, dentro de una llamada a herramienta | Corta en 400 exactos |
| 400 | Pregunta corta | Responde bien: 272 tokens, `stop` |
| 400 | Con `max_tokens: 900` en la petición | Llega a 900: **manda el límite de la petición**, aunque sea mayor |
| 32.768 | Escribir los números del 1 al 12.000 | El modelo paró solo a los 6.472 tokens: tampoco llegó a alcanzar los 32.768 |

**Límites de esta medida**
- No impide el bucle, lo corta antes. En el peor caso, si se repitiera en los 4 reintentos, sumaría unos 123.000 tokens: casi lo mismo que el bucle visto. Lo esperable es que el reintento salga bien, pero no está medido.
- Un fichero de más de 32.000 tokens (unas 70 páginas) escrito en una sola llamada no saldría: habría que pedirlo por partes.

### Incidencias
1. **El escritorio de Windows se cayó 7 veces el 2026-12-13 por falta de memoria** (13:51, 14:11, 19:48, 22:27, 22:53, 22:59 y 23:09). Es el proceso `dwm.exe`, el que dibuja la pantalla, con el código `0xc00001ad`: «no se ha podido asignar más memoria». Windows lo reinicia solo. Todas ocurrieron durante estas pruebas, con los cálculos de otro programa y otros programas abiertos a la vez; la del 23:09, al poco de arrancar gufo. Con gufo a 1M quedaban 0,9 GB libres (2026-12-14, 00:02), y a 256K también, hasta que Windows amplía el archivo de paginación. Desde las 23:21, un vigilante para el gufo de la prueba si la memoria libre baja de 3 GB o el escritorio vuelve a caerse.
2. **Memoria.** Los fallos de carga salen cuando se agota la memoria comprometida de Windows (RAM más archivo de paginación), no la de la GPU. Antes de cargar a 1M conviene cerrar chats de Claude Code en VS Code: a las 17:42 sumaban unos 41 GB con sus servidores MCP.
3. **QGIS** se bloqueó con scripts de los propios modelos (F1 y F1P) y hubo que reiniciarlo. En el último arranque se paró en una ventana «Custom Certificate Configuration», que no se contestó, y a las 20:55 ya no estaba abierto. Causa desconocida. El usuario lo volvió a abrir a las 23:24 sin ese aviso, y A8 se hizo el 2026-12-14.
4. **BricsCAD**: se cerraron 6 procesos colgados, con el OK del usuario.
5. **F5 usa el portapapeles**: el modelo vació y usó el portapapeles de Windows. No copiar nada importante mientras corre esta prueba.
6. **Banco corregido**: en F1P los tokens de cada parte ya venían acumulados y se sumaban de más. Corregido en `nivel2_hermes.py` y en los dos `.json` (el valor anterior, en `tokens_original`).
7. **Hermes aprendió durante las pruebas.** Guardó dos habilidades que siguen en la instalación del usuario: `skills\cad\bricscad-mcp-dwg-export` (gufo, 2026-12-13 14:51; cómo guardar un DWG en la ruta que se quiera) y `skills\surveying\tin-volume-from-survey` (LM Studio, 18:45; volumen por TIN). No se han borrado: lo decide el usuario. En próximas baterías hay que vaciar las habilidades nuevas y el documento de VectorCraft entre pasadas.
