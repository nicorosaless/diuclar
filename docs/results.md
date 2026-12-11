# Resultados de Salamandra

Evaluaciones del 25 y 26 de noviembre de 2026 con [40 conversaciones anotadas](../eval/conversations.jsonl) y 45 turnos. Cada conversación conserva contexto entre sus turnos. Un turno pasa cuando coincide con la acción esperada y, cuando corresponde, con la ficha, la modalidad y el paso anotados. Una **ficha incorrecta con respuesta** es un turno en el que el asistente decidió responder con una ficha distinta de la esperada. El conjunto mide regresiones concretas y tiene cobertura limitada de servicios municipales y MCP.

## Chat web actual en MareNostrum 5

La prueba del 26 de noviembre envió los 45 turnos a `POST /chat` en modo automático desde el Mac. Usó Salamandra 7B base para planificar y Salamandra 7B ajustado para responder, ambos servidos con vLLM en MN5.

| Métrica | Resultado |
|---|---:|
| Turnos que pasan | 13/45 (28,9 %) |
| Ficha esperada | 14/45 (31,1 %) |
| Ficha incorrecta con respuesta | 6/45 (13,3 %) |
| Primera frase en el servidor, p50 / p95 | 2,08 / 3,72 s |
| Petición HTTP completa, p50 / p95 | 2,07 / 3,72 s |

El router envió 44 turnos al motor de trámites y uno al MCP. El asistente pidió aclaraciones en 24 turnos, derivó en 12 y respondió en 9. La evaluación exige la ficha anotada, así que una página oficial alternativa puede fallar aunque sirva para orientarse. Los resultados detallados permiten distinguir esos casos de una ficha incorrecta o una aclaración innecesaria. [Ejecución web y resultados por turno](../eval/reference/salamandra/current-mn5-web.json).

## Evaluaciones históricas del motor

Estas ejecuciones llaman directamente al motor con la configuración disponible en cada fecha. Comparten el conjunto anotado con la prueba web. El enrutamiento, la búsqueda, la planificación y la entrega del texto pueden variar entre las ejecuciones, de modo que la diferencia con la prueba web no aísla el efecto de los pesos del modelo. Las latencias están en segundos y excluyen los turnos que el motor registró con tiempo total cero.

| Ejecución | Turnos que pasan | Ficha esperada | Ficha incorrecta con respuesta | Primera frase p50 / p95 | Total p50 / p95 |
|---|---:|---:|---:|---:|---:|
| [7B base · MN5 H100](../eval/reference/salamandra/base-7b-h100.json) | 4/45 | 5/45 | 0/45 | 2,59 / 2,77 | 2,59 / 2,77 |
| [7B ajustado · MN5 H100](../eval/reference/salamandra/ft-7b-h100.json) | 28/45 | 34/45 | 3/45 | 0,81 / 1,13 | 0,89 / 1,15 |
| [2B base · MN5 H100](../eval/reference/salamandra/base-2b-h100.json) | 17/45 | 31/45 | 6/45 | 0,41 / 0,62 | 0,41 / 0,71 |
| [2B ajustado · MN5 H100](../eval/reference/salamandra/ft-2b-h100.json) | 26/45 | 29/45 | 5/45 | 0,41 / 0,52 | 0,43 / 0,56 |
| [7B base Q5 · Mac](../eval/reference/salamandra/base-7b-q5-mac.json) | 11/45 | 30/45 | 0/45 | 10,68 / 16,22 | 13,63 / 21,61 |
| [7B ajustado Q5 · Mac](../eval/reference/salamandra/ft-7b-q5-mac.json) | **33/45** | 36/45 | 1/45 | 14,76 / 25,26 | 15,50 / 26,71 |
| [2B ajustado Q8 · Mac](../eval/reference/salamandra/ft-2b-q8-mac.json) | 29/45 | 32/45 | 4/45 | 3,79 / 6,52 | 4,22 / 6,62 |
| [2B ajustado Q8 p1 · Mac](../eval/reference/salamandra/ft-2b-q8-mac-p1.json) | 30/45 | 34/45 | 4/45 | 4,63 / 6,15 | 4,85 / 6,75 |
| [2B ajustado Q8 v2 · Mac](../eval/reference/salamandra/ft-2b-v2-q8-mac.json) | 31/45 | 37/45 | 5/45 | 4,16 / 5,54 | 4,29 / 5,78 |

Entre las pruebas históricas de MN5, el 7B ajustado acertó más turnos (28/45) y el 2B ajustado tuvo la menor latencia p95 a primera frase (0,52 s). En Mac, el 7B ajustado logró el mayor acierto (33/45) y el 2B v2 quedó a dos turnos con 4,16 s de mediana hasta la primera frase.

## Integración MCP

El chat MCP por terminal con Salamandra 7B base pasó seis comprobaciones sobre cinco consultas. Los casos cubrieron Optimot, un enlace municipal de trámite con seguimiento de otro municipio, el horario de una oficina móvil y el boletín del INCAVI. [Trazas con herramientas y fuentes](../eval/reference/salamandra/salamandra-mcp-chat.json).

## Repetir la prueba

Con la web configurada como se indica en la [arquitectura](architecture.md#execution-and-observability), se puede volver a medir su ruta automática. La prueba registra latencia HTTP y la que informa el servidor. También se puede ejecutar el motor local directamente para medir esa configuración.

```sh
uv run python eval/run.py --server http://127.0.0.1:8080 --name current-mn5-web
uv run python eval/run.py --name local-engine
```

Los resultados nuevos se guardan en `eval/results/`. Los JSON enlazados arriba conservan las ejecuciones originales en el repositorio.
