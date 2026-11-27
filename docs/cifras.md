# Cifras del benchmark

Todas las cifras que salen en el pitch se copian de aquí, y cada una dice de qué job y de qué fichero sale. Se congela el 09/12.

## GPU-h en MN5

Tope duro: 40 GPU-h ([benchmark.md](benchmark.md#presupuesto-de-gpu-h)). Después de cada job: `sacct -j <job> -X --format=JobID,JobName,Elapsed,AllocTRES%50`. GPU-h = horas transcurridas × GPU asignadas.

| Fecha | Job | Qué | GPU | Tiempo | GPU-h | Acumulado |
|---|---|---|---:|---|---:|---:|
| 27/11 | 49450230 | Smoke de salamandra-7b-fc (3/3) y piloto 1 del simulador (15 conversaciones). Pidió 80 CPU y Slurm cobró el nodo entero | 4 | 00:17:38 | 1,18 | 1,18 |

## Resultados

### Piloto 1 del simulador (job 49450230, agente salamandra-7b-fc)

- **Smoke de tool calls:** salamandra-7b-fc con el parser `hermes`, 3/3.
- **Simulador suspendido:** de 71 turnos del ciudadano, 43 con markdown y 44 de más de 300 caracteres (mediana 401). Se inventó datos (un DNI) y comentó la conversación. El listón era menos de un 5 % de turnos con fallos.
- **salamandra-7b-fc:** 5 de 15 conversaciones acaban en HTTP 400 por pasar de su contexto de 8.192 tokens (en una, 7 `validar_formulari` seguidos); escribe listas con negritas pese al prompt.
- **Cambios:** instrucciones del simulador en el turno de usuario («detailed thinking off» en el system prompt, como pide la model card), ejemplos de frases telefónicas, no inventar, y solo texto hablado entre los dos lados.
