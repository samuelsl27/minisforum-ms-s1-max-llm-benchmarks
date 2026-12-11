# Tablas generadas por `informe.py`

pp = lectura del prompt (tok/s); tg = generación (tok/s); GPU proceso = memoria dedicada del proceso de LM Studio tras cargar.

## f1_runtime

| Configuración | Carga (s) | GPU proceso (GB) | RAM libre (GB) | pp / tg @512 | pp / tg @4K | pp / tg @16K | pp / tg @32K |
|---|---|---|---|---|---|---|---|
| rocm | 19,4 | 24,6 | 24,5 | 829 / 52,1 | 1150 / 52,2 | 1002 / 48,2 | 801 / 43,3 |
| vulkan | 27,1 | 24,6 | 24,5 | 227 / 56,4 | 1069 / 54,8 | 1133 / 53,0 | 957 / 50,9 |
| cpu | 34,5 | 3,9 | 12,8 | 120 / 19,6 | 116 / 18,8 | — | — |

## f2_carga

| Configuración | Carga (s) | GPU proceso (GB) | RAM libre (GB) | pp / tg @512 | pp / tg @16K | MTP aceptados |
|---|---|---|---|---|---|---|
| base | 14,1 | 24,6 | 22,7 | 952 / 54,0 | 1087 / 52,2 | — |
| base_rocm | 13,3 | 24,6 | 23,5 | 894 / 53,2 | 971 / 46,7 | — |
| fa_off | 13,5 | 26,9 | 23,5 | 530 / 56,3 | 1073 / 43,2 | — |
| kv_q8_0 | 13,0 | 23,9 | 23,6 | 936 / 57,4 | 1113 / 52,1 | — |
| eval_512 | 12,8 | 24,6 | 23,4 | 972 / 56,3 | 1114 / 52,6 | — |
| eval_4096 | 12,7 | 24,6 | 23,6 | 988 / 57,0 | 1115 / 52,6 | — |
| phys_1024 | 12,8 | 24,8 | 23,5 | 1090 / 55,9 | 1184 / 52,7 | — |
| phys_2048 | 12,8 | 25,1 | 23,4 | 1139 / 56,5 | 1248 / 52,8 | — |
| paralelo_4 | 12,8 | 25,0 | 23,5 | 887 / 57,4 | 1116 / 53,2 | — |
| kv_unificada_off | 12,7 | 24,6 | 23,6 | 983 / 57,2 | 1114 / 52,9 | — |
| lazy_on | 12,7 | 24,6 | 23,5 | 985 / 57,1 | 1114 / 52,8 | — |
| lazy_off | 16,9 | 24,6 | 24,5 | 992 / 58,1 | 1120 / 53,5 | — |
| mmap_off | 19,8 | 24,6 | 31,2 | 995 / 58,1 | 1118 / 53,7 | — |
| mtp_off_gen512 | 14,2 | 24,6 | 24,9 | 986 / 57,8 | 1120 / 53,5 | — |
| mtp_2 | 13,8 | 25,7 | 24,2 | 884 / 63,4 | 996 / 64,7 | 53 % |
| mtp_3 | 13,4 | 25,7 | 24,3 | 869 / 57,6 | 992 / 53,9 | 37 % |
| mtp_4 | 13,4 | 25,7 | 24,4 | 888 / 47,7 | 1006 / 45,9 | 27 % |

## f3_contexto

| Configuración | Carga (s) | GPU proceso (GB) | RAM libre (GB) | pp / tg @512 | pp / tg @16K | Aguja |
|---|---|---|---|---|---|---|
| q4_128k | 14,1 | 29,7 | 23,9 | 993 / 62,5 | 1055 / 56,8 | 124726 tok → 3/3 (460 pp) |
| q4_128k_rocm | 14,4 | 29,7 | 24,4 | 985 / 55,8 | 911 / 47,4 | 124726 tok → 3/3 (390 pp) |
| q4_256k | 14,9 | 35,5 | 24,1 | 980 / 60,2 | 1052 / 59,7 | 260303 tok → 3/3 (283 pp) |
| q4_256k_kvq8 | 14,6 | 32,4 | 24,9 | 954 / 60,4 | 1047 / 58,4 | 260303 tok → 3/3 (283 pp) |
| q4_512k | 16,9 | 47,1 | 24,1 | 990 / 53,8 | 1053 / 53,8 | — |
| q4_1m | 19,6 | 54,9 | 18,6 | 986 / 61,8 | 1044 / 52,1 | — |
| q4_1m_kvq8 | 17,2 | 42,4 | 19,6 | 967 / 60,6 | 1037 / 50,6 | — |
| q8_128k | 36,0 | 46,5 | 10,2 | 574 / 52,2 | 968 / 49,8 | 124726 tok → 3/3 (452 pp) |
| q8_256k | 22,9 | 52,4 | 9,9 | 879 / 47,7 | 1002 / 47,8 | 260303 tok → 3/3 (280 pp) |
| q8_512k | 24,9 | 64,0 | 9,6 | 924 / 45,3 | 986 / 51,5 | — |
| q8_1m | 43,3 | 64,3 | 1,3 | 732 / 46,1 | 845 / 42,3 | — |
| q8_1m_kvq8 | 31,0 | 59,3 | 7,9 | 836 / 47,9 | 985 / 43,9 | — |

## f4_modelos

| Configuración | Carga (s) | GPU proceso (GB) | RAM libre (GB) | pp / tg @512 | pp / tg @16K |
|---|---|---|---|---|---|
| qwen4_q4 | 18,0 | 26,8 | 29,1 | 948 / 62,9 | 1046 / 61,6 |
| qwen4_q8 | 33,4 | 43,6 | 14,3 | 747 / 48,1 | 954 / 47,6 |
| qwen3.6_35b_a3b | 22,1 | 24,6 | 29,9 | 1380 / 70,3 | 1611 / 61,3 |
| qwen3.8_27b | 19,3 | 24,0 | 32,4 | 344 / 21,6 | 309 / 21,2 |
| qwen3.8_flash_next | 264,4 | 63,7 | 0,3 | 69 / 17,1 | 490 / 19,5 |

## f10_final

| Configuración | Carga (s) | GPU proceso (GB) | RAM libre (GB) | pp / tg @512 | pp / tg @4K | pp / tg @16K | pp / tg @32K | Aguja |
|---|---|---|---|---|---|---|---|---|
| final_q4_1m | 27,3 | 46,7 | 23,7 | 713 / 58,4 | 714 / 51,9 | 999 / 53,2 | 876 / 51,0 | 124726 tok → 3/3 (454 pp) |
| final_q8_256k | 37,2 | 52,0 | 9,7 | 633 / 38,0 | 856 / 46,4 | 958 / 54,4 | 845 / 47,5 | 124726 tok → 3/3 (449 pp) |

## f4_modelos — tareas

| Configuración | Repeticiones | Nota media | razonamiento | codigo | extraccion | instrucciones | conocimiento | herramientas | Tiempo por repetición (min) | Tokens por repetición | tok/s aprox. |
|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen4_q4 | 1 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 | 2,0 | 7909 | 67,1 |
| qwen4_q8 | 1 | 0,93 | 1,00 | 0,67 | 0,83 | 1,00 | 1,00 | 1,00 | 4,5 | 13547 | 50,3 |
| qwen3.6_35b_a3b | 1 | 0,94 | 0,80 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 | 10,1 | 42152 | 69,4 |
| qwen3.8_27b | 1 | 0,94 | 1,00 | 0,67 | 1,00 | 1,00 | 1,00 | 1,00 | 13,0 | 17981 | 23,1 |
| qwen3.8_flash_next | 1 | 0,94 | 1,00 | 0,67 | 1,00 | 1,00 | 1,00 | 1,00 | 11,6 | 14349 | 20,6 |

Detalle por tarea (nota):

| Tarea | qwen4_q4 | qwen4_q8 | qwen3.6_35b_a3b | qwen3.8_27b | qwen3.8_flash_next |
|---|---|---|---|---|---|
| m1_talud | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| m2_acopio | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| m3_flota | 1,00 | 1,00 | 0,00 | 1,00 | 1,00 |
| m4_darcy | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| m5_dados | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| c1_rqd | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| c2_intervalos | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| c3_dms | 1,00 | 0,00 | 1,00 | 0,00 | 0,00 |
| e1_sondeo | 1,00 | 0,83 | 1,00 | 1,00 | 1,00 |
| f1_vinetas | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| f2_json | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| k1_geologia | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| t1_tiempo | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| t2_sondeos | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| t3_resultado | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| t4_sin_herramienta | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |

## f5_muestreo — tareas

| Configuración | Repeticiones | Nota media | razonamiento | codigo | contexto_largo | agente | instrucciones | Tiempo por repetición (min) | Tokens por repetición | tok/s aprox. |
|---|---|---|---|---|---|---|---|---|---|---|
| q4_oficial_thinking | 1 | 0,73 | 0,83 | 0,33 | 0,67 | 1,00 | 1,00 | 7,4 | 26495 | 59,4 |
| q4_lmstudio_actual | 1 | 0,83 | 1,00 | 0,83 | 0,33 | 1,00 | 1,00 | 13,5 | 48464 | 59,8 |
| q4_preciso | 1 | 0,80 | 1,00 | 0,67 | 0,33 | 1,00 | 1,00 | 13,9 | 53632 | 64,5 |
| q4_esfuerzo_bajo | 1 | 0,86 | 1,00 | 0,30 | 1,00 | 1,00 | 1,00 | 5,3 | 17867 | 56,2 |
| q4_oficial_no_thinking | 1 | 0,75 | 0,83 | 0,58 | 0,67 | 0,75 | 1,00 | 3,0 | 7735 | 43,1 |

Detalle por tarea (nota):

| Tarea | q4_oficial_thinking | q4_lmstudio_actual | q4_preciso | q4_esfuerzo_bajo | q4_oficial_no_thinking |
|---|---|---|---|---|---|
| h1_talud_infinito | 0,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| h2_disponibilidad | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| h3_mezcla | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| h4_hoek_brown | 1,00 | 1,00 | 1,00 | 1,00 | 0,00 |
| h5_combinatoria | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| h6_calendario | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| hc1_desurvey | 0,00 | 0,50 | 0,00 | 0,50 | 0,00 |
| hc2_composito | 1,00 | 1,00 | 1,00 | 0,40 | 1,00 |
| hc3_calculadora | 0,00 | 1,00 | 1,00 | 0,00 | 0,75 |
| l1_max_rqd | 1,00 | 1,00 | 1,00 | 1,00 | 0,00 |
| l2_contar | 1,00 | 0,00 | 0,00 | 1,00 | 1,00 |
| l3_sumar | 0,00 | 0,00 | 0,00 | 1,00 | 1,00 |
| a1_tres_ciudades | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| a2_cadena | 1,00 | 1,00 | 1,00 | 1,00 | 0,50 |
| i1_restricciones | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |

## f6_dificil — tareas

| Configuración | Repeticiones | Nota media | razonamiento | codigo | contexto_largo | agente | instrucciones | Tiempo por repetición (min) | Tokens por repetición | tok/s aprox. |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen4_q4 | 2 | 0,83 | 1,00 | 0,75 | 0,50 | 0,88 | 1,00 | 9,4 | 35993 | 63,9 |
| qwen4_q8 | 2 | 0,97 | 1,00 | 0,88 | 1,00 | 1,00 | 1,00 | 8,5 | 25956 | 51,0 |
| qwen3.6_35b_a3b | 1 | 0,47 | 0,50 | 0,33 | 0,00 | 1,00 | 1,00 | 33,1 | 118986 | 59,8 |

Detalle por tarea (nota):

| Tarea | qwen4_q4 | qwen4_q8 | qwen3.6_35b_a3b |
|---|---|---|---|
| h1_talud_infinito | 1,00 | 1,00 | 0,00 |
| h2_disponibilidad | 1,00 | 1,00 | 1,00 |
| h3_mezcla | 1,00 | 1,00 | 1,00 |
| h4_hoek_brown | 1,00 | 1,00 | 1,00 |
| h5_combinatoria | 1,00 | 1,00 | 0,00 |
| h6_calendario | 1,00 | 1,00 | 0,00 |
| hc1_desurvey | 0,25 | 0,62 | 0,00 |
| hc2_composito | 1,00 | 1,00 | 1,00 |
| hc3_calculadora | 1,00 | 1,00 | 0,00 |
| l1_max_rqd | 1,00 | 1,00 | 0,00 |
| l2_contar | 0,00 | 1,00 | 0,00 |
| l3_sumar | 0,50 | 1,00 | 0,00 |
| a1_tres_ciudades | 1,00 | 1,00 | 1,00 |
| a2_cadena | 0,75 | 1,00 | 1,00 |
| i1_restricciones | 1,00 | 1,00 | 1,00 |

## f6b_lentos — tareas

| Configuración | Repeticiones | Nota media | razonamiento | codigo | contexto_largo | agente | instrucciones | Tiempo por repetición (min) | Tokens por repetición | tok/s aprox. |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.8_27b | 1 | 0,60 | 0,67 | 0,67 | 0,00 | 1,00 | 1,00 | 72,1 | 94287 | 21,8 |
| qwen3.8_flash_next | 1 | 0,67 | 0,83 | 0,33 | 0,33 | 1,00 | 1,00 | 80,0 | 84484 | 17,6 |

Detalle por tarea (nota):

| Tarea | qwen3.8_27b | qwen3.8_flash_next |
|---|---|---|
| h1_talud_infinito | 0,00 | 0,00 |
| h2_disponibilidad | 1,00 | 1,00 |
| h3_mezcla | 1,00 | 1,00 |
| h4_hoek_brown | 0,00 | 1,00 |
| h5_combinatoria | 1,00 | 1,00 |
| h6_calendario | 1,00 | 1,00 |
| hc1_desurvey | 0,00 | 0,00 |
| hc2_composito | 1,00 | 0,00 |
| hc3_calculadora | 1,00 | 1,00 |
| l1_max_rqd | 0,00 | 0,00 |
| l2_contar | 0,00 | 0,00 |
| l3_sumar | 0,00 | 1,00 |
| a1_tres_ciudades | 1,00 | 1,00 |
| a2_cadena | 1,00 | 1,00 |
| i1_restricciones | 1,00 | 1,00 |

## f7_esfuerzo — tareas

| Configuración | Repeticiones | Nota media | razonamiento | codigo | contexto_largo | agente | instrucciones | Tiempo por repetición (min) | Tokens por repetición | tok/s aprox. |
|---|---|---|---|---|---|---|---|---|---|---|
| q4_esfuerzo_bajo | 2 | 0,93 | 1,00 | 0,67 | 1,00 | 1,00 | 1,00 | 8,3 | 30519 | 61,3 |

Detalle por tarea (nota):

| Tarea | q4_esfuerzo_bajo |
|---|---|
| h1_talud_infinito | 1,00 |
| h2_disponibilidad | 1,00 |
| h3_mezcla | 1,00 |
| h4_hoek_brown | 1,00 |
| h5_combinatoria | 1,00 |
| h6_calendario | 1,00 |
| hc1_desurvey | 0,00 |
| hc2_composito | 1,00 |
| hc3_calculadora | 1,00 |
| l1_max_rqd | 1,00 |
| l2_contar | 1,00 |
| l3_sumar | 1,00 |
| a1_tres_ciudades | 1,00 |
| a2_cadena | 1,00 |
| i1_restricciones | 1,00 |

## f8_q4_q8 — tareas

| Configuración | Repeticiones | Nota media | razonamiento | codigo | contexto_largo | agente | instrucciones | Tiempo por repetición (min) | Tokens por repetición | tok/s aprox. |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen4_q4 | 2 | 0,83 | 1,00 | 0,58 | 0,67 | 0,88 | 1,00 | 13,4 | 51615 | 64,0 |
| qwen4_q8 | 2 | 0,88 | 0,92 | 0,75 | 0,83 | 1,00 | 1,00 | 14,3 | 43445 | 50,8 |

Detalle por tarea (nota):

| Tarea | qwen4_q4 | qwen4_q8 |
|---|---|---|
| h1_talud_infinito | 1,00 | 0,50 |
| h2_disponibilidad | 1,00 | 1,00 |
| h3_mezcla | 1,00 | 1,00 |
| h4_hoek_brown | 1,00 | 1,00 |
| h5_combinatoria | 1,00 | 1,00 |
| h6_calendario | 1,00 | 1,00 |
| hc1_desurvey | 0,25 | 0,25 |
| hc2_composito | 1,00 | 1,00 |
| hc3_calculadora | 0,50 | 1,00 |
| l1_max_rqd | 1,00 | 1,00 |
| l2_contar | 0,50 | 1,00 |
| l3_sumar | 0,50 | 0,50 |
| a1_tres_ciudades | 1,00 | 1,00 |
| a2_cadena | 0,75 | 1,00 |
| i1_restricciones | 1,00 | 1,00 |

## f9_q8_esfuerzo — tareas

| Configuración | Repeticiones | Nota media | razonamiento | codigo | contexto_largo | agente | instrucciones | Tiempo por repetición (min) | Tokens por repetición | tok/s aprox. |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen4_q8_esfuerzo_bajo | 2 | 0,90 | 1,00 | 0,51 | 1,00 | 1,00 | 1,00 | 13,0 | 41012 | 52,8 |

Detalle por tarea (nota):

| Tarea | qwen4_q8_esfuerzo_bajo |
|---|---|
| h1_talud_infinito | 1,00 |
| h2_disponibilidad | 1,00 |
| h3_mezcla | 1,00 |
| h4_hoek_brown | 1,00 |
| h5_combinatoria | 1,00 |
| h6_calendario | 1,00 |
| hc1_desurvey | 0,12 |
| hc2_composito | 0,90 |
| hc3_calculadora | 0,50 |
| l1_max_rqd | 1,00 |
| l2_contar | 1,00 |
| l3_sumar | 1,00 |
| a1_tres_ciudades | 1,00 |
| a2_cadena | 1,00 |
| i1_restricciones | 1,00 |
