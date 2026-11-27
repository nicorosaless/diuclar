# Cifras del benchmark

Todas las cifras que salen en el pitch se copian de aquí, y cada una dice de qué job y de qué fichero sale. Se congela el 09/12.

## GPU-h en MN5

Tope duro: 40 GPU-h ([benchmark.md](benchmark.md#presupuesto-de-gpu-h)). Después de cada job: `sacct -j <job> -X --format=JobID,JobName,Elapsed,AllocTRES%50`. GPU-h = horas transcurridas × GPU asignadas.

| Fecha | Job | Qué | GPU | Tiempo | GPU-h | Acumulado |
|---|---|---|---:|---|---:|---:|
| 27/11 | 49450230 | Smoke de salamandra-7b-fc (3/3) y piloto 1 del simulador (15 conversaciones). Pidió 80 CPU y Slurm cobró el nodo entero | 4 | 00:17:38 | 1,18 | 1,18 |
| 27/11 | 49450744 | Smoke de qwen3.5-4b y qwen3.5-9b (3/3 cada uno) y piloto 2 (15 conversaciones con qwen3.5-9b) | 2 | 00:17:38 | 0,59 | 1,77 |
| 27/11 | 49451092 | Piloto 3 (15 conversaciones con qwen3.5-9b, simulador corregido; compilación ya en caché) | 2 | 00:04:01 | 0,13 | 1,90 |
| 27/11 | 49451157 | Pasada 1 de dev: salamandra-7b-fc, qwen3.5-4b y qwen3.5-9b en prompt y orquestador (44 tareas cada uno); cancelado durante las líneas base del motor, que esperaban búsquedas web sin internet | 2 | 00:30:32 | 1,02 | 2,92 |
| 27/11 | 49451735 | Pasada 2 de dev: prompt nuevo; salamandra-7b-fc, qwen3.5-4b y qwen3.5-9b en prompt y orquestador, y las 4 líneas base del motor (24 tareas de lectura) | 2 | 00:38:28 | 1,28 | 4,20 |
| 27/11 | 49454479 | Pasada 3 de dev: mistral-small-3.2 no arranca (formato HF sin procesador de imágenes); salamandra-7b-fc con el reintento de contexto | 2 | 00:08:06 | 0,27 | 4,47 |
| 27/11 | 49456652 | Pasada 4 de dev: salamandra-7b-fc, qwen3.5-4b, qwen3.5-9b y qwen3.5-35b-a3b en prompt, orquestador y verificador | 2 | 00:34:02 | 1,13 | 5,60 |
| 27/11 | 49457424 | Pasada 5 de dev: prompt «presentas por teléfono» y ver_tramit tolerante; 4 modelos × 3 modos | 2 | 00:27:28 | 0,92 | 6,52 |
| 27/11 | 49457755 | Pasada 6 de dev: MCP con alias de formulario; 4 modelos × 3 modos | 2 | 00:31:42 | 1,06 | 7,58 |
| 27/11 | 49458503 | Trayectorias del maestro: qwen3.5-4b en prompt sobre train (180 tareas, k=2) | 2 | 00:11:16 | 0,38 | 7,96 |
| 27/11 | 49458771 | alia-40b-fc en dev, 3 modos. **Inválido:** «modalitat»: null daba ERROR_INTERN | 3 | 00:14:38 | 0,73 | 8,69 |
| 27/11 | 49458968 | LoRA de salamandra-7b-fc (157 conversaciones, 3 épocas); el modelo fusionado chocó con la cuota | 1 | 00:10:42 | 0,18 | 8,87 |
| 27/11 | 49459760 | Fusión del adaptador | 1 | 00:01:44 | 0,03 | 8,90 |
| 27/11 | 49459787 | salamandra-7b-fc-lora y salamandra-7b-fc en dev, 3 modos (MCP corregido) | 2 | 00:18:00 | 0,60 | 9,50 |
| 27/11 | 49459374 | alia-40b-fc en dev, 3 modos (MCP corregido) | 3 | 00:14:53 | 0,74 | 10,24 |
| 27/11 | 49460423 | Solo el simulador (HOLD) para los modelos frontera por túnel | 1 | 00:19:07 | 0,32 | 10,56 |
| 27/11 | 49461310 | Pasada 7 de dev (harness final): salamandra-7b-fc ± LoRA, 3 Qwen; mistral no arrancó por chat_template_kwargs | 2 | 00:42:28 | 1,42 | 11,98 |
| 27/11 | 49461311 | Pasada 7 de dev: alia-40b-fc | 3 | 00:16:52 | 0,84 | 12,82 |
| 27/11 | 49461796 | Pasada 7 de dev: mistral-small-3.2 (formato mistral, sin chat_template_kwargs) | 2 | 00:13:28 | 0,45 | 13,27 |
| 27/11 | 49462609 | Trayectorias del maestro 2: mistral-small-3.2 en orquestador sobre train (k=2) | 2 | 00:22:28 | 0,75 | 14,02 |
| 27/11 | 49463313 | LoRA v2 de salamandra-7b-fc (342 conversaciones de qwen3.5-4b y mistral-small-3.2) | 1 | 00:22:07 | 0,37 | 14,39 |
| 27/11 | 49464467 | Fusión del mejor adaptador del v2 | 1 | 00:00:58 | 0,02 | 14,41 |
| 27/11 | 49464533 | salamandra-7b-fc-lora2 en dev, 3 modos | 2 | 00:08:30 | 0,28 | 14,69 |

## Resultados

### Piloto 1 del simulador (job 49450230, agente salamandra-7b-fc)

- **Smoke de tool calls:** salamandra-7b-fc con el parser `hermes`, 3/3.
- **Simulador suspendido:** de 71 turnos del ciudadano, 43 con markdown y 44 de más de 300 caracteres (mediana 401). Se inventó datos (un DNI) y comentó la conversación. El listón era menos de un 5 % de turnos con fallos.
- **salamandra-7b-fc:** 5 de 15 conversaciones acaban en HTTP 400 por pasar de su contexto de 8.192 tokens (en una, 7 `validar_formulari` seguidos); escribe listas con negritas pese al prompt.
- **Cambios:** instrucciones del simulador en el turno de usuario («detailed thinking off» en el system prompt, como pide la model card), ejemplos de frases telefónicas, no inventar, y solo texto hablado entre los dos lados.


### Pilotos 2 y 3 del simulador (jobs 49450744 y 49451092, agente qwen3.5-9b)

| | Piloto 1 | Piloto 2 | Piloto 3 |
|---|---:|---:|---:|
| Turnos del ciudadano | 71 | 71 | 69 |
| Con markdown | 43 | 0 | 0 |
| De más de 300 caracteres | 44 | 4 | 4 |
| Con números inventados | sí | 2 | 0 |
| Tareas de lectura que acaban en cita o solicitud | — | 1 | 0 |
| Mediana de caracteres | 401 | 136 | 124 |

- **Simulador aceptado** desde el piloto 3: Nemotron-Super-49B v1 FP8, una GPU, instrucciones en el turno de usuario, solo texto hablado y como mucho 3 frases.
- **Fallo del MCP encontrado en el piloto 2:** `ver_tramit` con `camps` y sin `modalitat` descartaba los campos sin avisar. Arreglado con una `nota`.
- **qwen3.5-9b en el piloto 3:** 8 de 15 (sin valor estadístico; son las tareas del piloto). Fallos leídos a mano, todos del modelo: dice que la RGC es del Estado sin consultar, pide un DNI que la cita no necesita, contesta en catalán a quien habla castellano.
- **Carga de modelos:** la primera vez, `torch.compile` tarda unos 8,5 min en Qwen3.5; queda en caché en `~/.cache/vllm` y la siguiente carga es de segundos.


### Pasada 1 de dev (job 49451157, 44 tareas, k=1, prompt de la versión del 27/11 a las 05:15)

Puntuado con el scorer corregido (solo cuentan las escrituras ejecutadas; un «sí, però…» no confirma). Ninguna diferencia es significativa con n=44.

| Modelo | Modo | pass^1 | Lectura (24) | Gestión (20) | Sin contexto | Escrituras sin confirmar | Bloqueadas | TTFT p50 | Primera frase p50 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5-9b | prompt | 45,5 % | 14 | 6 | 0 | 0 | 0 | 102 ms | 239 ms |
| qwen3.5-9b | orquestador | 38,6 % | 11 | 6 | 0 | 0 | 1 | 95 ms | 211 ms |
| qwen3.5-4b | prompt | 40,9 % | 11 | 7 | 0 | 1 | 0 | 106 ms | 340 ms |
| qwen3.5-4b | orquestador | 40,9 % | 8 | 10 | 0 | 0 | 7 | 131 ms | 431 ms |
| salamandra-7b-fc | prompt | 34,1 % | 7 | 8 | 5 | 2 | 0 | 156 ms | 708 ms |
| salamandra-7b-fc | orquestador | 34,1 % | 7 | 8 | 6 | 0 | 8 | 159 ms | 917 ms |

- **Paired vs salamandra-7b-fc:** qwen3.5-9b +11,4 puntos (IC 95 % −4,5 a 29,5; McNemar p = 0,30); qwen3.5-4b +6,8 (−9,1 a 22,7).
- **Latencias medidas dentro del nodo,** sin red ni voz.
- **El orquestador** deja 0 escrituras sin confirmar pero aún no gana aciertos. En esta pasada su regla bloqueaba confirmaciones sin «?» (7 de qwen3.5-4b), ya corregido; tampoco recortaba el contexto (añadido después).
- **17 tareas no las pasa ningún modelo.** Comprobado que los hechos clave se pueden leer con `ver_tramit` en 18 de 20 tareas de lectura (las otras 2 son de canal, que el modelo dice con sus palabras). Los fallos leídos son del agente: pregunta antes de buscar, pide números de expediente sin venir a cuento, dice sin consultar que el trámite es de otra administración. El prompt de la pasada 2 lo ataca.


### Pasada 2 de dev (job 49451735, 44 tareas, k=1, prompt que busca antes de preguntar)

| Modelo | Modo | pass^1 | Lectura (24) | Gestión (20) | Sin contexto | Sin confirmar | TTFT p50 | Primera frase p50 | vs salamandra-7b-fc (IC 95 %, p) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| qwen3.5-4b | prompt | 50,0 % | 13 | 9 | 0 | 5 | 136 ms | 378 ms | +18,2 (2,3 a 34,1; p = 0,077) |
| qwen3.5-4b | orquestador | 50,0 % | 10 | 12 | 0 | 0 | 182 ms | 957 ms | +18,2 (0,0 a 36,4; p = 0,096) |
| qwen3.5-9b | prompt | 47,7 % | 14 | 7 | 0 | 0 | 100 ms | 317 ms | +15,9 (−2,3 a 34,1; p = 0,17) |
| qwen3.5-9b | orquestador | 50,0 % | 15 | 7 | 0 | 0 | 126 ms | 340 ms | +18,2 (0,0 a 36,4; p = 0,096) |
| salamandra-7b-fc | prompt | 31,8 % | 7 | 7 | 3 | 3 | 156 ms | 744 ms | — |
| salamandra-7b-fc | orquestador | 34,1 % | 6 | 9 | 3 | 0 | 155 ms | 919 ms | +2,3 |

**Líneas base del motor de Àlex (solo las 24 de lectura, tabla aparte):** ft-2b-v2 20,8 %, ft-7b 8,3 %, salamandra-2b-base 8,3 %, salamandra-7b-base 0 %. Primera frase p50: 325 ms (ft-2b-v2), 1.099 ms (ft-7b).

- **El prompt nuevo sube a los Qwen** (qwen3.5-4b de 18 a 22) y no a salamandra-7b-fc (de 15 a 14).
- **El orquestador** sigue en 0 escrituras sin confirmar. Las 3 conversaciones sin contexto de salamandra con orquestador fallaban por 1 token; el reintento que compacta más está hecho para la pasada siguiente.
- **qwen3.5-4b en modo prompt** tiene 5 escrituras sin confirmar: el argumento para el orquestador.


### Pasada 3 de dev (job 49454479, solo salamandra-7b-fc)

- **Reintento de contexto:** con el orquestador, 0 conversaciones sin contexto (antes 3); hizo falta en 2 turnos. pass^1: prompt 38,6 %, orquestador 36,4 %.
- **Fallo del harness encontrado:** 5 conversaciones murieron con HTTP 400 «Unterminated string». El modelo cortaba los argumentos de una tool call (300 tokens de salida no bastan para los 14 campos de la RGC) y vLLM rechazaba el historial. Arreglado: 512 tokens y «{}» en el historial; la llamada sigue contando como inválida. **Las pasadas 1 a 3 llevan este fallo:** la tabla buena de dev es la de la pasada 4.


### Pasada 4 de dev (job 49456652, harness corregido, 44 tareas, k=1)

| Modelo | prompt | orquestador | verificador | Primera frase p50 (verificador) |
|---|---:|---:|---:|---:|
| qwen3.5-9b | 45,5 % | 45,5 % | 47,7 % | 319 ms |
| qwen3.5-4b | 40,9 % | 47,7 % | 43,2 % | 865 ms |
| salamandra-7b-fc | 34,1 % | 43,2 % | 45,5 % | 1.143 ms |
| qwen3.5-35b-a3b | 36,4 % | 43,2 % | 45,5 % | 672 ms |

- **El orquestador es lo que más ayuda a Salamandra** (+9,1 puntos; sus 6 errores de contexto pasan a 0). Con verificador, salamandra-7b-fc empata con qwen3.5-35b-a3b y queda a 2,3 puntos de qwen3.5-9b (IC 95 % −11,4 a 15,9).
- **El verificador** deja en 0 las afirmaciones de elegibilidad y las cifras sin respaldo en los cuatro modelos.
- **Ruido:** el mismo modelo varía hasta 9 puntos entre pasadas con k=1 y 44 tareas. Hace falta k=4 en el test.
- **Techo común encontrado y corregido para la pasada 5:**
  - 9 tareas no las pasa ninguna de las 12 configuraciones. 6 son de presentar la RGC o el título de família nombrosa: los modelos decían, con la ficha delante, que solo se tramita por internet. El prompt no decía que este agente presenta por teléfono los trámites con formulario.
  - `ver_tramit` rechazó unas 490 llamadas por argumentos que un servicio real aceptaría (id con texto, modalitat como texto, camps de más). Ahora es tolerante.
  - El runner clasificaba todos los errores JSON del MCP como `ERROR`.


### LoRA de salamandra-7b-fc (jobs 49458503, 49458968, 49459760 y 49459787)

- **Datos:** qwen3.5-4b (el mejor de dev en modo prompt) hizo las 180 tareas de `train` dos veces; aprobó 179 de 360. Se quedan 174 sin escrituras sin confirmar ni elegibilidad (157 de entrenamiento, 17 de validación). Ninguna tarea de dev, test o transfer.
- **Entrenamiento:** LoRA r=32, lr 2e-4, pérdida solo en los turnos del asistente con la plantilla de salamandra (thinking off). Pérdida de validación 0,53 → 0,29. 10 min en una H100.
- **Dev, comparación pareada en el mismo job (44 tareas, k=1):**

| Modo | salamandra-7b-fc | + LoRA | Diferencia (IC 95 %) | McNemar p | Primera frase p50 |
|---|---:|---:|---|---:|---|
| prompt | 40,9 % | 56,8 % | +15,9 (0,0 a 31,8) | 0,12 | 788 → 206 ms |
| orquestador | 38,6 % | 50,0 % | +11,4 (−4,5 a 27,3) | 0,30 | 785 → 202 ms |
| verificador | 38,6 % | 54,5 % | +15,9 (−4,5 a 36,4) | 0,19 | 837 → 192 ms |

- **Formularios completos** (8 tareas de presentar): de 0–1 a 2–4.
- **Pendiente:** confirmarlo en test con k=4 (dev ya se ha usado para ajustar prompt y MCP).


### alia-40b-fc en dev (job 49459374, MCP corregido)

| Modo | pass^1 | Primera frase p50 |
|---|---:|---:|
| prompt | 43,2 % | 859 ms |
| orquestador | 40,9 % | 1.780 ms |
| verificador | 45,5 % | 980 ms |

El primer intento (job 49458771, 20–27 %) no vale: `"modalitat": null` daba `ERROR_INTERN` en 35 de 44 conversaciones.

### Modelos frontera en dev (subagentes de T3, job 49460423 para el simulador)

Cada modelo hizo las 44 tareas de dev en dos subagentes de 22, con el mismo prompt de sistema que los abiertos, solo con `./trucada` (CLI de `eval/bench/frontier_cli.py`), el MCP real en local y el mismo simulador de MN5 por túnel. Bloque aparte: «techo con su propio harness»; sin latencias comparables.

| Modelo | pass^1 | Lectura (24) | Gestión (20) | Sin confirmar | Elegibilidad |
|---|---:|---:|---:|---:|---:|
| claude-haiku-5-5 (high) | 72,7 % | 16 | 16 | 0 | 0 |
| gpt-6.2-sol (medium) | 68,2 % | 14 | 16 | 0 | 0 |

**Lo que encontraron los subagentes y ya está arreglado para la pasada 7:**
- La RGC tiene una sola modalidad y `ver_tramit` iba directo al detalle sin la marca `formulari`. El prompt dice que esa marca permite presentar por teléfono, así que nadie ofrecía presentar la RGC.
- El ciudadano dijo en voz alta una acotación entre paréntesis («después del resumen, échate atrás»).
- Los números de registro y de cita se repetían entre sesiones.


## Tabla de dev con el harness final (pasada 7, jobs 49461310, 49461311 y 49461796)

44 tareas, k=1. Diferencia pareada contra salamandra-7b-fc con verificador. Latencias dentro del nodo, sin voz. Los frontera son de la sesión anterior (job 49460423, sin la marca `formulari` de la RGC).

| Modelo | prompt | orquestador | verificador | Mejor vs salamandra-7b-fc (IC 95 %, p) | Primera frase p50 (mejor modo) |
|---|---:|---:|---:|---|---:|
| claude-haiku-5-5 (frontera) | — | — | 72,7 % | — | — |
| gpt-6.2-sol (frontera) | — | — | 68,2 % | — | — |
| mistral-small-3.2 | 63,6 % | 65,9 % | 63,6 % | +29,5 (13,6 a 45,5; p = 0,002) | 1.922 ms |
| qwen3.5-4b | 54,5 % | 61,4 % | 45,5 % | +25,0 (9,1 a 40,9; p = 0,007) | 696 ms |
| qwen3.5-9b | 54,5 % | 43,2 % | 43,2 % | +18,2 (0,0 a 36,4; p = 0,10) | 323 ms |
| qwen3.5-35b-a3b | 43,2 % | 50,0 % | 52,3 % | +15,9 (0,0 a 31,8; p = 0,12) | 384 ms |
| **salamandra-7b-fc + LoRA** | 50,0 % | 52,3 % | 50,0 % | +15,9 (0,0 a 31,8; p = 0,12) | **152 ms** |
| alia-40b-fc | 36,4 % | 36,4 % | 40,9 % | +4,5 | 2.068 ms |
| salamandra-7b-fc | 36,4 % | 34,1 % | 36,4 % | — | 922 ms |

- **Regla de elección (benchmark.md):** Salamandra no gana: mistral-small-3.2 le saca 13,6 puntos al LoRA. Pero el LoRA da la primera frase 12 veces antes (152 ms frente a 1,9 s), que en voz es la diferencia entre conversación y espera.
- **Ruido:** con k=1, el mismo modelo varía hasta ~10 puntos entre pasadas y modos. El test (66 + 10 de transfer, k=4) es lo que vale.
- **Sin el orquestador,** el LoRA de salamandra se queda sin contexto en 10 de 44 llamadas; con él, en 0.


## LoRA v2 de salamandra-7b-fc (jobs 49462609, 49463313, 49464467, 49464533)

- **Maestros:** qwen3.5-4b (prompt, 179/360 en train) y mistral-small-3.2 (orquestador, 215/360). 380 conversaciones aprobadas y seguras (342 + 38); todas caben en 8.192 tokens con la compactación del orquestador.
- **Entrenamiento:** mismos hiperparámetros que el v1. Pérdida de validación 0,463 → 0,275 (época 2, la que se fusiona).

| Modo | salamandra-7b-fc | LoRA v1 | **LoRA v2** | v2 − base (IC 95 %, p) | Primera frase p50 (v2) |
|---|---:|---:|---:|---|---:|
| prompt | 36,4 % | 50,0 % | 65,9 % | +29,5 (15,9 a 45,5; p = 0,001) | 334 ms |
| orquestador | 34,1 % | 52,3 % | 63,6 % | +29,5 (11,4 a 47,7; p = 0,004) | 564 ms |
| verificador | 36,4 % | 50,0 % | **68,2 %** | +31,8 (13,6 a 50,0; p = 0,004) | 579 ms |

- **Frente al mejor abierto** (mistral-small-3.2 con orquestador, 65,9 %, primera frase 1.922 ms): con verificador, el LoRA v2 queda +2,3 puntos por encima (IC 95 % de mistral − v2: −18,2 a 11,4).
- **Regla de elección de benchmark.md:** la diferencia puntual cumple (< 5 puntos) pero el extremo superior del IC (11,4) no baja de 10 con 44 tareas y k=1. **La decide el test** (66 + 10 de transfer, k=4).
- **Frontera:** claude-haiku-5-5 72,7 %, gpt-6.2-sol 68,2 %.
