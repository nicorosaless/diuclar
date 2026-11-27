# Cifras del benchmark

Todas las cifras que salen en el pitch se copian de aquí, y cada una dice de qué job y de qué fichero sale. Se congela el 09/12.

## GPU-h en MN5

Tope duro: 40 GPU-h ([benchmark.md](benchmark.md#presupuesto-de-gpu-h)). Después de cada job: `sacct -j <job> -X --format=JobID,JobName,Elapsed,AllocTRES%50`. GPU-h = horas transcurridas × GPU asignadas.

| Fecha | Job | Qué | GPU | Tiempo | GPU-h | Acumulado |
|---|---|---|---:|---|---:|---:|
| 27/11 | 49450230 | Smoke de salamandra-7b-fc (3/3) y piloto 1 del simulador (15 conversaciones). Pidió 80 CPU y Slurm cobró el nodo entero | 4 | 00:17:38 | 1,18 | 1,18 |
| 27/11 | 49450744 | Smoke de qwen3.5-4b y qwen3.5-9b (3/3 cada uno) y piloto 2 (15 conversaciones con qwen3.5-9b) | 2 | 00:17:38 | 0,59 | 1,77 |
| 27/11 | 49451092 | Piloto 3 (15 conversaciones con qwen3.5-9b, simulador corregido; compilación ya en caché) | 2 | 00:04:01 | 0,13 | 1,90 |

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
