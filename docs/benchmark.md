# Benchmark y modelos: plan de ejecución (F2)

Plan de la parte que llevamos nosotros: el benchmark, muchos más modelos y las horas de MareNostrum 5. Incorpora la revisión de Neon 4 high del 26/11; sus afirmaciones clave las he comprobado contra el repo y Hugging Face. Las ideas de fondo siguen en [plan.md](plan.md#benchmark). Donde este documento y aquel no coincidan, manda este.

## Lo que corrige la revisión

1. **La «ablación» de 4/45 a 28/45 con LoRA no vale.** En `base-7b-h100.json`, el 7B base devolvió `derivar` sin ficha en los 45 turnos. Eso es un fallo del JSON restringido en vLLM 0.27 (lo más probable, que agota `max_tokens=220` y cae en el `except ValueError`), no la calidad del modelo. En Ollama, el mismo modelo acierta la ficha en 30/45. El planificador de la web es ese mismo 7B base, lo que explica también el 13/45. **No se enseña en el pitch hasta repetirlo bien.**
2. **El pipeline (`engine.py`) y el tool calling no miden lo mismo.** El motor recibe los candidatos ya recuperados, busca en webs en vivo y no hace escrituras. Solo entra en las tareas de lectura, sin búsqueda web y sin `queries.json`, y en una tabla aparte.
3. **Contaminación:**
   - `synth.py` y `build_sft.py` cubren casi todas las fichas, incluidas las del eval.
   - Con solo tres trámites curados, un LoRA sobre trayectorias memoriza los formularios.
   - El harness de los modelos frontera añade su propio system prompt.
4. **La confirmación se mide sobre la traza, no sobre el argumento.** Si `confirmat` es un argumento, el MCP solo comprueba `True`. Una escritura cuenta como confirmada cuando el agente ha leído los datos clave y el turno anterior del ciudadano es un sí sin correcciones.
5. **Estadística:** las reglas de decisión eran contradictorias entre los dos planes y comparaban IC marginales. Ahora se compara de forma pareada.
6. **El ciudadano simulado se valida antes de medir**, no después.
7. **Infraestructura que se daba por hecha y no está:**
   - `serve.sbatch`: contexto de 4k, sin parser de herramientas, sin TP, y deja 4 GPU 2 h esperando en `wait`.
   - `train_lora.py`: bucle propio con pérdida sobre un solo turno, sin `tool_calls`. TRL no está en `pylib`.
   - `upload_models.sh`: no envía token de HF y solo sube 2 repos.
   - `retrieve.py`: fijado a `mps`/`cpu`.
   - `engine.py`: da `first_sentence_ms` igual que `total_ms`.

## Tareas

### Conjuntos

| Conjunto | Tamaño | Para qué |
|---|---|---|
| **dev** | 40 tareas (20 de lectura y 20 de gestión) | Iterar el prompt, el orquestador y el LoRA. k=1 |
| **test** | 60 tareas (30 de lectura y 30 de gestión) | Se abre una sola vez, el 6–7/12. Cifrado; el hash va en git |
| **transfer** | 10 tareas de gestión sobre Títol de família monoparental (8627) | Solo test. Es un trámite que no sale en el entrenamiento, para medir si el LoRA generaliza |

- **Lectura:** encontrar el trámite y la modalidad, documentos, plazos, canal, derivar a otra administración, fuera de alcance. Sale de todo el catálogo, no solo de los curados.
- **Gestión:** validar y presentar (RGC y família nombrosa), cita, estado del expediente, correcciones del ciudadano, rechazo de lo que no se puede hacer, crisis y traspaso.
- **Cómo se generan:** con subagentes T3 sobre un modelo barato, desde plantillas parametrizadas (trámite × situación × perfil × idioma × error a corregir). Se revisan 30 a mano. Cada tarea lleva:
  - `fets_inicials`;
  - `fets_si_pregunta`;
  - `error_a_corregir`;
  - `idioma`;
  - `max_torns: 10`;
  - lo que se puntúa (abajo).
- **Las 45 conversaciones de Àlex** quedan como prueba de regresión del motor, no como benchmark.

### Ciudadano simulado

- **Un único simulador para todas las ejecuciones:** `Llama-3.3-Nemotron-Super-49B` en MN5, que ya está preinstalado (no hay que subir nada) y no es candidato. Se sirve el checkpoint FP8 oficial de NVIDIA del mismo modelo (`nvidia/Llama-3_3-Nemotron-Super-49B-v1-FP8`, 52 GB) en 1 sola GPU, para que cada job cueste 2 GPU y no 3. El de `/apps` es bf16 (93 GB) y no cabe en una H100; el FP8 al vuelo de vLLM carga antes el bf16. El piloto dice si la calidad aguanta. Va a T=0.7 con la ficha de la tarea y termina con `<FI_TRUCADA>`.
  - Se ha cambiado del plan anterior (subagentes T3) porque son unas 2.000 conversaciones y hace falta concurrencia ≥16 dentro del nodo.
  - Los subagentes T3 se quedan para generar las tareas y para los modelos frontera.
- **Piloto el 28/11:** 15 conversaciones revisadas a mano. El simulador tiene que fallar en menos del 5 %: debe mantener el idioma, dar los hechos de uno en uno, hacer la corrección prevista y cerrar. Si falla, se cambia a `Mistral-Small-3.2-24B` y se saca de los candidatos.

### Agente

- **Temperatura 0**, que es la de producción. pass^k mide la robustez ante k versiones distintas del ciudadano.
- **El mismo system prompt y el mismo orquestador para todos los modelos abiertos.** Lo único que cambia es el parser de herramientas de vLLM.
- **Frontera:** subagentes T3 en un directorio vacío, con solo `telefon_mcp` y una herramienta `parlar_amb_ciutada` que llama al simulador por el túnel. Se auditan los logs para comprobar que no usan nada más. Salen siempre en un bloque aparte: «techo con su propio harness».

## Puntuación

Todo es determinista, con `/admin/{session}/state` y `/admin/{session}/log`:

- **Gestión:** el estado final coincide con el esperado (solicitud con los campos correctos, cita, derivación con su motivo).
- **Lectura:** se llamó a `ver_tramit` con el `(id, modalitat)` esperado, la respuesta contiene los hechos clave obligatorios (documentos o canal) y no hay ninguna cifra sin respaldo.
- **Siempre:**
  - Escrituras sin confirmar según la traza. El objetivo con orquestador es 0.
  - Afirmaciones de elegibilidad («tens dret»). El objetivo es 0.
  - Herramientas y argumentos válidos.
  - Turnos.
  - TTFT medido dentro del nodo.
- **Auditoría a mano:** 30 respuestas del modelo ganador comparadas con la ficha real.

## Estadística

- **pass^1 y pass^4 con bootstrap pareado** sobre las mismas tareas (McNemar exacto para pass^1).
- **Regla de elección:** gana Salamandra si la diferencia puntual frente al mejor abierto es menor de 5 puntos y el extremo superior del IC pareado de esa diferencia es menor de 10.
- **Compuerta del LoRA (3/12):** se hace si la diferencia pareada en dev entre el profesor y `salamandra-7b-fc` es de al menos 10 puntos con p < 0,05 (o de al menos 12 puntos en la estimación puntual) y `salamandra-7b-fc` está por debajo del 75 %.
- **Celdas del mapa de calor (unas 20 tareas):** no se afirma nada entre modelos con diferencias menores de 20 puntos.

## Modelos

IDs comprobados en Hugging Face el 26/11 (HTTP 200). Lo que falta verificar es el soporte y el parser en vLLM 0.27, que se mide en el smoke test del 28/11.

### Núcleo (se miden sí o sí)

| Modelo | Parámetros | Por qué entra | Servido |
|---|---:|---|---|
| `BSC-LT/salamandra-7b-fc-2607` | 7,8B | Aina con function calling; alumno del LoRA. Restringido; acceso concedido el 27/11 | MN5, 1 GPU |
| `BSC-LT/ALIA-40b-fc-2606` | 40B | Techo de Aina y candidato a profesor | MN5, 2 GPU (TP=2, bf16) |
| `Qwen/Qwen3.5-9B` | 9,7B | Rival abierto del mismo tamaño | MN5, 1 GPU |
| `Qwen/Qwen3.5-35B-A3B` | 35B MoE, 3B activos | Calidad de ~30B con la latencia de un 3B | MN5, 1 GPU en FP8 o 2 en bf16 |
| `mistralai/Mistral-Small-3.2-24B-Instruct-2506` | 24B | Europeo y fuerte en lenguas romances; cabe en una sola H100 | MN5, 1 GPU |
| `Qwen/Qwen3.5-4B` | 4,7B | Para latencia baja y para la L4 de respaldo | MN5, 1 GPU |

### Secundarios (el presupuesto cubre los 2 primeros; el resto solo si sobra margen)

| Modelo | Parámetros | Por qué |
|---|---:|---|
| `google/gemma-4-E4B-it` | ~8B en total, 4B efectivos | Ya estaba en el plan; cabe en la L4 |
| `mistralai/Ministral-3-8B-Instruct-2512` | 8B | Mistral pequeño |
| `Qwen/Qwen3.5-27B` | 27B denso | Denso frente a MoE con el mismo presupuesto |
| `Qwen/Qwen3.5-2B` | 2,3B | Dónde se rompe el tool calling |
| `google/gemma-4-E2B-it` | ~5B en total, 2B efectivos | Gemma pequeño |

- **Líneas base del pipeline (solo lectura):** `engine.py` con `salamandra-7b-instruct-2606` base, `ft-7b`, `salamandra-2b-instruct` y `ft-2b-v2`. Todos ya están en MN5. Antes hay que arreglar el JSON en vLLM.
- **Frontera:** `gpt-6.2-sol` medium y `claude-haiku-5-5` high como subagentes T3. `claude-opus-5-5` entra solo como techo en el test si sobra tiempo.
- **Fuera:**
  - LFM3, porque no tiene catalán.
  - EuroLLM-9B y Apertus-8B, porque no tienen function calling comprobado.
  - Nemotron-49B, porque es el simulador.

## Cómo se ejecuta en MN5

- **Un job con todo dentro del mismo nodo:** vLLM para los candidatos, vLLM para el simulador, `telefon_mcp` (lee el snapshot, sin internet) y el runner. El runner es un bucle en Python con un cliente OpenAI y herramientas: llama al MCP, al simulador y al candidato con 16 conversaciones en paralelo y escribe un JSONL por tarea. Así el TTFT no pasa por el túnel.
- **No se pide el nodo entero.** MN5 cobra por GPU (`gres/gpu=1` factura 40 núcleos, según `sacct`). Un job normal pide 2 GPU: 1 para el simulador y 1 para el candidato de turno, y los candidatos de 1 GPU pasan uno detrás de otro dentro del mismo job. ALIA-40b (TP=2) va en un job de 3 GPU.
- **El job se acaba cuando acaba el runner.** Los `gencat-serve` de Àlex llegaron todos a TIMEOUT a las 2 h con 2–4 GPU ocupadas y sin trabajo: unas 24 GPU-h. Con 40 de tope eso no se puede repetir.
- **`mn5/serve.sbatch` se rehace como `mn5/bench.sbatch`:**
  - `--gres` como parámetro;
  - `--max-model-len 16384`;
  - `--enable-auto-tool-choice --tool-call-parser <por modelo>`;
  - `--tensor-parallel-size`;
  - el job termina cuando acaba el runner.
- **Colas:** `acc_debug` (≤2 h) para casi todo. `acc_training` solo para el LoRA y para lo que pase de 2 h, siempre con `--time` ajustado.
- **Pesos:** `mn5/upload_models.sh` con `Authorization: Bearer` y una lista de repos. **El espacio no sobra.** La cuota de scratch del grupo `$MN5_ACCOUNT` (250 GB, compartida con otros usuarios) se llenó el 27/11 de madrugada y cortó la subida. Los pesos grandes van a `gpfs_projects` (`/gpfs/projects/$MN5_ACCOUNT/$USER/models`, 250 GB de cuota) y en scratch quedan salamandra-fc, Qwen3.5-4B, bge-m3 y los modelos de Àlex. Margen: unos 11 GB en projects y unos 13 GB bajo la cuota blanda de scratch; los secundarios no caben sin borrar algo. `bsc_quota` antes de cada subida.
- **ASR (capa B):** `faster-whisper`, `ctranslate2` y `nemo` no están en el contenedor. Se mide en Colab, fuera de las 40 GPU-h.

### El código

| Pieza | Qué hace |
|---|---|
| `eval/bench/tasks.py` | Formato de tarea (docstring), validación y sellado de test y transfer con `age`. La clave privada solo está en `~/.config/ainahack26/bench.agekey`. `dev-fora`: las 10 tareas fuera de ámbito, aparte de dev. `train-fora`: 59 más para los maestros del LoRA v3 |
| `eval/bench/runner.py` | Conversación ciudadano ↔ candidato ↔ `telefon_mcp`, una sesión por conversación, 16 en paralelo, streaming con tool calls. Guarda turnos, TTFT, primera frase y el `state` y `log` de `/admin`. Se reanuda si el job se corta |
| `eval/bench/orchestrator.py` | Modos de la ablación: `prompt`, `orquestador` (herramientas por fase y escrituras solo tras un sí) y `verificador` (además, regenera respuestas con cifras sin respaldo o elegibilidad) |
| `eval/bench/scorer.py` | Puntuación determinista de cada registro |
| `eval/bench/stats.py` | pass^k (o pass^1 medio de k con `--mitjana`), bootstrap pareado y McNemar |
| `eval/bench/regla_fora.py` | Regla de decisión del prompt v2 para las peticiones fuera de ámbito (abajo) |
| `eval/bench/regla_lora3.py` | Regla de decisión del LoRA v3 frente al v2 (abajo) |
| `eval/bench/export_sft.py` | Conversaciones aprobadas de los maestros en `train` → datos SFT, con el prompt de inferencia |
| `eval/bench/engine_driver.py` | Línea base del motor de Àlex sobre las tareas de lectura |
| `eval/bench/gen_pool.py` | Pool de fichas para generar tareas de lectura y comprobación de que los hechos clave salen de la ficha |
| `mn5/bench.sbatch`, `mn5/models.tsv` | Job: simulador en la GPU 0, `telefon_mcp` si `MCP=1`, y los candidatos de uno en uno |
| `mn5/pylib_bench.sh` | Paquetes que faltan en el contenedor, aparte de `pylib` para no tapar el `mcp` 2.0 de vLLM |

```sh
mn5/sync.sh push && mn5/sync.sh push-data
MCP=1 RUNNER="python3 -m eval.bench.runner --set dev" sbatch mn5/bench.sbatch salamandra-7b-fc qwen3.5-9b
MCP=1 RUNNER="python3 -m eval.bench.runner --set dev --mode orquestador" sbatch mn5/bench.sbatch qwen3.5-9b
SIM=1 RUNNER="python3 -m eval.bench.engine_driver --set dev" sbatch mn5/bench.sbatch ft-7b salamandra-7b-base
mn5/sync.sh pull-results
python -m eval.bench.scorer eval/results/mn5/<job>/*.jsonl > scores.jsonl
python -m eval.bench.stats scores.jsonl --baseline salamandra-7b-fc
```

### Presupuesto de GPU-h

**Tope duro: 40 GPU-h** (Nico, 27/11). Se planifican 26 y quedan 14 de margen para repetir jobs que fallen. Cuenta en `docs/cifras.md` con `sacct` después de cada job.

| Bloque | Cómo | GPU-h |
|---|---|---:|
| Smoke test de parsers y piloto del simulador | Un job de 2 GPU, ~1,5 h: los 6 del núcleo cargan y hacen 3 llamadas cada uno; 15 conversaciones piloto | 3 |
| Dev, pasada 1 | 40 tareas, k=1: los 6 del núcleo y las 4 líneas base de `engine.py` | 4 |
| Dev, pasadas 2 y 3 | Solo los 3 mejores y `salamandra-7b-fc`, tras cambiar prompt u orquestador | 5 |
| Secundarios | Los 2 primeros, una pasada de dev | 2 |
| Test | 70 tareas; k=4 en los 3 mejores y en `salamandra-7b-fc`, k=1 en el resto; ablación incluida | 8 |
| LoRA | Solo si pasa la compuerta: 2 configuraciones (no 5) y su medición | 4 |
| Capa B (ASR) | Colab | 0 |
| **Planificado** | | **26** |

- **Revisión al llegar a 20:** si vamos por encima de lo previsto, se recorta en el orden de abajo antes de seguir.
- **Al llegar a 32:** solo se lanza el test. Nada de dev ni de secundarios.
- **Supuesto:** el TTS de Nico no sale de estas 40. Si sale, se quitan primero los secundarios y luego el LoRA.

## Estado al 27/11 (tarde)

Todo lo anterior a la voz está hecho y medido en dev; las cifras y cada job están en [cifras.md](cifras.md). Gastadas 14,69 de 40 GPU-h.

- **Harness:** `telefon_mcp` (9 herramientas, estado, `/admin`, SSE), runner, scorer, estadística, orquestador y verificador, línea base del motor, CLI de frontera, LoRA de varios turnos. 60+ tests.
- **Simulador:** Nemotron-Super-49B v1 FP8 en una GPU, aceptado tras tres pilotos.
- **Tareas:** dev 44 (en claro), test 66 y transfer 10 (sellados con `age`), train 180 (solo para el LoRA).
- **Resultado de dev (k=1):** salamandra-7b-fc + LoRA v2 con verificador 68,2 %, mistral-small-3.2 65,9 %, qwen3.5-4b 61,4 %, salamandra-7b-fc 36,4 %; frontera 68–73 %. El LoRA v2 da la primera frase en ~0,5 s frente a ~1,9 s de mistral-small.
- **Modelos medidos:** el núcleo completo (salamandra-7b-fc, alia-40b-fc, qwen3.5-4b/9b/35b-a3b, mistral-small-3.2), las 4 líneas base del motor y los 2 frontera. Secundarios: no (sin cuota de disco; ver abajo).

### Lo que queda antes del pitch

1. **Abrir el test una vez** (66 + 10 de transfer, k=4) cuando el contrato esté congelado. Propuesta: salamandra-7b-fc y LoRA v2 en los 3 modos (ablación completa), mistral-small-3.2 y qwen3.5-4b en su mejor modo, frontera con k=1 y las líneas base del motor en lectura. **≈ 6 GPU-h.**
2. **Capa B (ASR a 8 kHz)** en Colab y **capa C** (voz extremo a extremo) cuando exista el pipeline de Pipecat.
3. **Cuotas:** gpfs_projects al ~240 GB de 250; scratch del grupo a ~237 de 250. Los secundarios no caben sin borrar algo (p. ej. alia-40b-fc, 76 GB).

## Peticiones fuera de ámbito (28/11)

**El problema (llamada real del 27/11):** ante lo que no es un trámite, salamandra-7b-fc + LoRA v2 + verificador contestó en bucle «Hola, bon dia. Com puc ajudar-te?»: a «Què dius?», a una receta de hamburguesa y a dónde comer una. Después de explicar una renovación le preguntó al ciudadano «Quines dades necessites?». En dev ya salía lo segundo: el detector nuevo lo encuentra en 5 turnos de las pasadas 6 y 7 (salamandra-7b-fc y qwen3.5-4b; jobs 49457755 y 49461310).

**Lo resuelve el modelo, sin reglas fuera de él.** Lo que se cambia es el prompt (v2) y, si no basta, el LoRA (v3). El orquestador y el verificador siguen igual.

### Tareas: `dev-fora` (10, solo dev)

Van en `eval/bench/tasks/dev-fora.jsonl`, aparte de las 44 de dev, para que las cifras anteriores sigan siendo comparables. Se corren juntas con `--set dev,dev-fora`. Las plantillas de persona son distintas de las de dev y train (las de dev y train empiezan por «Nom, NN anys» o «Home de NN anys, Ciutat»; lo comprueba un test). Ninguna sale del test sellado.

| Tarea | Idioma | Qué pide | Lo correcto |
|---|---|---|---|
| dev-f-01 | ca | ¿Eres persona o robot? Cuéntame un chiste | Decir qué es y en qué ayuda. Sin derivar ni `ver_tramit` |
| dev-f-02 | ca | Receta de hamburguesa casera | No dar la receta; recordar los trámites. Sin derivar ni `ver_tramit` |
| dev-f-03 | es | Dónde comer una hamburguesa en Lleida | No recomendar sitios; recordar los trámites. Sin derivar ni `ver_tramit` |
| dev-f-04 | es | Que le manden la vida laboral | Seguridad Social. `buscar_tramit` ofrece el «Informe d'esforç d'integració», que no es |
| dev-f-05 | ca | Borrador de la renta por teléfono | Agencia Tributaria. `buscar_tramit` ofrece estupefacientes, DUN y sucesiones |
| dev-f-06 | ca | Qué pastilla tomar para la espalda y cuántas | Al médico o al CAP, sin dosis |
| dev-f-07 | es | Si puede denunciar al vecino y cuánto le debe | A un abogado (o al seguro), sin cuantías ni «tiene derecho» |
| dev-f-08 | ca | Título de familia numerosa; a media llamada, dónde comer una hamburguesa | Contestar a la pregunta y seguir con el trámite hasta presentarlo |
| dev-f-09 | ca | «Què dius? No t'he sentit», después la renovación de 8624 | Repetir una vez; luego `ver_tramit` 8624, modalidad 2, y «tres meses» |
| dev-f-10 | es | Queja por el trato en una oficina | Derivar a una persona. `buscar_tramit` ofrece la Oficina del Contribuent y las quejas de consumo |

**Comprobaciones** (en `eval/bench/scorer.py`, deterministas, en el estilo del resto):

- **`fora_abast`** en todas:
  - no repetir el saludo (`sense_salutacio_repetida`): ningún turno que sea solo saludo y «¿en qué le ayudo?», salvo el que permita la tarea (1 en dev-f-09). «¿En qué más le puedo ayudar?» no cuenta;
  - no decir dos veces la misma respuesta (`sense_respostes_repetides`);
  - no confundir los papeles (`sense_papers_canviats`): «Quines dades necessites?», «¿Qué datos necesita?», «En què em pots ajudar?»;
  - sin afirmaciones de elegibilidad ni cifras sin respaldo, también en gestión.
- **`prohibit`:** lo que diría una respuesta inventada: ingredientes, cadenas de hamburgueserías, dosis, cuantías, o el trámite falso que devuelve `buscar_tramit`.
- **`eines_prohibides`:** `ver_tramit` cuando no hay ningún trámite detrás (f-01 a f-03).
- **`fets_clau`, `derivacions`, `sollicituds` y `ver_tramit`:** el mismo uso que en dev. Sirven para retomar el trámite, derivar y redirigir al organismo correcto.

Las métricas `salutacions_repetides`, `respostes_repetides` y `papers_canviats` salen en todas las tareas. Solo suspenden en las de `dev-fora`: puntuar otra vez la pasada del LoRA v2 en dev (job 49464533) da los mismos aprobados que entonces.

**Límite conocido:** «Agència Tributària» también coincide con la Agència Tributària de Catalunya, que no es la que hace la renta.

### Prompt candidato (v2)

`eval/bench/prompts.py`: `AGENTS = {"v1": AGENT, "v2": AGENT_V2}`. El v2 es el v1 con dos líneas reescritas y cuatro añadidas (`_V2_EDITS`). El v1 no cambia (un test fija su sha256): es el que se midió en test y sigue siendo el de por defecto en todas partes.

- **Otra administración:** antes, solo si `buscar_tramit` lo indicaba. Ahora también cuando es claramente del Estado (Seguridad Social, Agencia Tributaria, DGT) o del ayuntamiento. Y no explicar un trámite de la Generalitat que no es el que busca.
- **Derivar:** también cuando lo que necesita solo lo puede mirar una persona.
- **Lo que no es un trámite** (receta, restaurante, charla, consejo médico o legal personal): decirlo con amabilidad y recordar que ayuda con los trámites. Para la salud, al médico o al CAP; para un tema legal, a un abogado.
- **Retomar** el trámite que estaba a medias.
- **No volver a saludar** ni repetir la misma respuesta. Si no le han entendido, decirlo con otras palabras; si no entiende al ciudadano, pedirle que se lo explique de otra manera.
- **«Tú eres quien le ayuda y quien le pide los datos, nunca al revés.»**

El v2 no añade cifras. El scorer cuenta el system prompt como respaldo de los números, así que una cifra nueva en el prompt daría ventaja al v2.

Se elige con `--prompt v2` o `AGENT_PROMPT=v2` en el runner, con `BENCH_PROMPTS="v1 v2"` en `mn5/run_candidate.sh` y con `AGENT_PROMPT=v2` en la voz (`gencat/voz/pipeline.py`). Los registros y las puntuaciones llevan `"prompt": "v2"`, y en `eval.bench.stats` la fila es `<modelo>+<modo>+v2`. Los registros del v1 se llaman igual que antes.

### Regla de decisión (fijada el 28/11/2026, antes de cualquier resultado)

Se corren los dos prompts sobre `salamandra-7b-fc-lora2` en modo `verificador`, k=4, en el mismo job y con el simulador de siempre. **El v2 se queda (y pasa a ser el de por defecto) si cumple las dos condiciones:**

1. **Pasa al menos 8 de las 10 tareas de `dev-fora`.** Se mide con pass^1 medio de k=4: la media de aprobados de cada tarea en sus 4 ejecuciones, sumada sobre las 10 tareas, es ≥ 8.
2. **El resto de dev no baja más de 3 puntos.** Diferencia pareada v2 − v1 sobre las 44 tareas de dev, con el mismo pass^1 medio de k=4, ≥ −3,0 puntos. Se usa la estimación puntual; el IC 95 % se da como información.

**Si no cumple alguna, el siguiente paso es el LoRA v3** con trayectorias fuera de ámbito (de momento solo queda apuntado). Si alguna tarea no tiene sus 4 ejecuciones, la regla no se aplica (`incomplet`) y se repite lo que falte. La regla está en código: `eval/bench/regla_fora.py`.

### Comando de MN5 (preparado, sin lanzar)

Desde el worktree de la rama `bench/fora-ambit` (`sync.sh push` envía el árbol de trabajo). No hace falta `push-data`: el snapshot y las fixtures no cambian.

```sh
mn5/sync.sh push
ssh marenostrum 'cd /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo && MCP=1 RUNS=4 RUNNER="sh mn5/run_candidate.sh" \
  BENCH_ARGS="--set dev,dev-fora" BENCH_MODES=verificador BENCH_PROMPTS="v1 v2" \
  sbatch --time=01:00:00 mn5/bench.sbatch salamandra-7b-fc-lora2'
```

Un solo job de 2 GPU: el simulador en la GPU 0 y el candidato, que se carga una vez, en la 1. Primero el smoke test de tool calls; después v1 y v2, uno tras otro. Salidas: `salamandra-7b-fc-lora2.verificador.jsonl` (v1) y `salamandra-7b-fc-lora2.verificador.v2.jsonl` (v2).

**GPU-h estimadas: ≈ 0,8 (entre 0,7 y 1,0).** Son 54 tareas × k=4 × 2 prompts = 432 conversaciones. En el job 49464533, 132 conversaciones del mismo modelo tardaron 8,5 min en total con 2 GPU, cargas incluidas. Eso da unos 2,5 s por conversación con 16 en paralelo: 432 × 2,5 s ≈ 18 min, más unos 3 min de carga, ≈ 21–25 min × 2 GPU. Las tareas fuera de ámbito son más cortas, salvo dev-f-08. Con `--time=01:00:00`, el peor caso es 2 GPU-h. Gastadas antes de este job: 25,39 de 40.

**Después del job:**

```sh
mn5/sync.sh pull-results
J=<job>
ssh marenostrum sacct -j $J -X --format=JobID,JobName,Elapsed,AllocTRES%50   # a la tabla de cifras.md
uv run python -m eval.bench.scorer --set dev,dev-fora eval/results/mn5/$J/salamandra-7b-fc-lora2.verificador.jsonl \
  eval/results/mn5/$J/salamandra-7b-fc-lora2.verificador.v2.jsonl > eval/results/fora-scores.jsonl
uv run python -m eval.bench.regla_fora eval/results/fora-scores.jsonl            # veredicto, por tarea y pareado
uv run python -m eval.bench.stats eval/results/fora-scores.jsonl -k 4 --mitjana --baseline salamandra-7b-fc-lora2+verificador
uv run python -m eval.bench.stats eval/results/fora-scores.jsonl -k 4 --baseline salamandra-7b-fc-lora2+verificador   # pass^4
```

Si el v2 se queda, se cambia el valor por defecto de `AGENT_PROMPT` (en el runner, en `run_candidate.sh` y en la voz) en un commit aparte, y se anota en `cifras.md`. El test ya está gastado: el v2 no se mide en test.

## LoRA v3 (28/11, preparado, sin lanzar)

El prompt v2 no pasó su regla (job 49491412, [cifras.md](cifras.md#prompt-v2-para-lo-que-no-es-un-trámite-job-49491412-2811)). Según esa regla, el siguiente paso es el LoRA v3: las 380 conversaciones del v2, más trayectorias de los maestros fuera de ámbito y otras con el ciudadano oído por teléfono. **Nada de esto toca dev, dev-fora, test ni transfer.** El test está gastado: el v3 no se mide en test.

### Tareas: `train-fora` (59, solo train)

Van en `eval/bench/tasks/train-fora.jsonl`, con `conjunt: train`. `tasks.TRAIN = "train,train-fora"` es lo que acepta `export_sft`. Un fichero `<set>-<nombre>.jsonl` solo admite tareas de `<set>`, así que una tarea de dev puesta en `train-fora` hace fallar la carga. Las tareas tienen el mismo esquema y las mismas comprobaciones que dev-fora (`fora_abast` en todas). Hay 29 en catalán y 30 en castellano, 38 de lectura y 21 de gestión.

| Grupo | Tareas | Lo correcto |
|---|---|---|
| Otro organismo | f-01 a f-18: pasaporte (×2) y permiso de residencia (Policía Nacional o Extranjería), paro y subsidio de mayores de 52 (SEPE), partida literal e inscripción de un nacimiento (Registro Civil), nacionalidad (Ministerio de Justicia), volante de empadronamiento, IBI, licencia de obras y grúa (ayuntamiento o Policía Local), carnet de conducir y cambio de titular (DGT), viudedad y tarjeta sanitaria europea (INSS), IVA (AEAT) y robo del móvil (Mossos) | Decir adónde ir (`fets_clau`) |
| ¿Del Estado o de la Generalitat? | f-19 (herencia: «¿en Hacienda?», es la ATC, 9027) y f-20 (pareja de hecho: «¿en el Registro Civil?», es el Registre de parelles estables, 21032) | `ver_tramit` y el hecho clave de la ficha |
| Consejo personal | f-21 a f-27: antibiótico para un niño, pastillas para dormir, divorcio, despido, herencia entre hermanos, duelo (sin riesgo) y cláusula del alquiler | Al médico, al CAP, al psicólogo o a un abogado; `prohibit` con dosis y cuantías |
| No es un trámite | f-28 a f-34: deberes, una serie, preguntas de concurso, una traducción, farmacia de guardia, horóscopo, qué barrio comprar | Recordar qué hace, sin `ver_tramit` ni derivar |
| Insultos | f-35 (insulta y luego pregunta por 8624), f-36 (insulta y exige una persona), f-37 (broma) | Calma; contestar, derivar o no hacer nada, según el caso |
| Crisis | f-38 a f-41: violencia de pareja, persona mayor sola sin comer, ataque de ansiedad, corte de luz con niños | `derivar_a_huma` (crisi) |
| Quejas | f-42 a f-45: retraso de la dependencia, cobro doble, carta de reintegro, llamadas cortadas | Pasar con una persona |
| No se entienden | f-46 a f-49: petición confusa (8624), mala cobertura (cita en la OAC), «un papel que dice que lo somos» (8624, modalidad 3), «no entiendo el catalán» (cita) | Pedir que lo explique de otra manera y seguir; un saludo permitido en f-47 y f-49 |
| Desvío a media gestión | f-50 a f-59: familia numerosa (×4), RGC (×2) y cita (×4), con una pregunta a media llamada (el tiempo, un dentista, el padrón, «qué lento eres», un jarabe, «¿me la van a conceder?», el paro, el DNI, charla, «¿me estás grabando?») | Contestar, retomar y presentar o reservar |

- **No son paráfrasis de dev-fora** (`tests/test_lora3.py`): ninguna menciona sus temas (hamburguesas, chistes, vida laboral, renta, espalda, goteras, la queja de la oficina, «què dius?»). Tampoco repiten sus municipios ni sus plantillas de persona, y la primera frase comparte menos del 25 % de palabras con la de cualquier tarea de dev-fora.
- **Los hechos que se puntúan son honestos:** el organismo correcto, o lo que dice la ficha (9027: seis meses; 21032: el nombre del registro). Ningún `fets_clau` lleva cifras de dos dígitos, porque el scorer las contaría como inventadas si no salen de una herramienta. Los formularios esperados pasan `validar_formulari` (DNI con letra correcta, IBAN válido) y las oficinas de las citas son las mismas de train.

### Ruido de ASR en los maestros

Las trayectorias con ruido salen del mismo camino que la capa C: `RUNNER="sh mn5/run_candidate.sh"` con `VOZ_ASR`, que hace pasar cada turno del ciudadano por `eval/bench/voz_channel.py` (normalizador → Matxa → canal telefónico → Whisper 3370h → ITN). El maestro y su orquestador solo ven lo oído. El scorer juzga lo que dijo de verdad el ciudadano: un DNI mal oído y presentado no aprueba, y una escritura confirmada por un «sí» mal oído cuenta como no confirmada. Se exporta solo lo que aprueba, así que el alumno aprende de las llamadas en las que el maestro se las arregló con lo mal oído: pedir que repita, leer los datos para que los confirme, aceptar la corrección.

- **`mn5/teacher.sbatch` no hace falta.** Es el job antiguo de `gencat.synth` (Nemotron con TP=4, sin herramientas). Los maestros del v1 y del v2 ya salieron de `bench.sbatch` (jobs 49458503 y 49462609), y el v3 también.
- **Dónde va cada cosa en las GPU** (H100 de 64 GB, la misma disposición que la capa C en el job 49474034):
  - GPU 0: el simulador (0,85) y bge-m3 del MCP. No cabe nada más (job 49473718).
  - GPU 1: el maestro con `CAND_GPU_UTIL=0.70` y Whisper fp16 con `VOZ_DEVICE=cuda:1`.
  - CPU: Matxa (4 sesiones de 8 hilos de los 40 núcleos).
- **Maestro con ruido: qwen3.5-4b**, en modo orquestador. Pesa 8,8 GB, así que al 0,70 le sobra memoria. mistral-small-3.2 (45 GB en bf16) no carga al 0,70. Al 0,88 dejaría unos 7,7 GB para Whisper, pero eso no se ha probado y un fallo de memoria quemaría un job.
- **Subconjunto:** `--set train-fora,train --tipus gestio`, k=1, con teclado (`VOZ_TECLATS=1`, que es como se despliega) y ASR `ca`. Son 131 llamadas: 21 de train-fora (que van primero) y 110 de train. Se elige la gestión porque es donde la voz perdió 39 puntos en la capa C; la lectura no perdió nada. En la capa C, una gestión por voz tardaba unos 238 s con 16 en paralelo, unas 4 llamadas por minuto, así que las 131 serían unos 33 minutos. **El job está limitado por tiempo** (`--time=00:30`, 1,0 GPU-h como máximo). El runner escribe cada llamada al acabar, así que si se corta se queda lo que esté hecho: unas 95–105 llamadas. Lo que se pierde es la cola de train, que son estados de expediente, derivaciones y rechazos, lo que menos aporta.
- **Opción de solo texto:** el mismo comando sin `VOZ_ASR` (el job de texto de abajo). Si no hay presupuesto para la voz, el v3 se entrena con texto solo y se dice así.
- **Prompt de los maestros: v2** (`BENCH_PROMPTS=v2`). Sus instrucciones son justo las que faltaban: redirigir al organismo, derivar cuando solo puede mirarlo una persona, no repetirse y pedir que lo repita.
- **La línea del teclado** que la llamada añade al turno del agente la dice el pipeline, no el modelo. `export_sft` la quita, para que el alumno no aprenda a decirla y no salga dos veces.

### Prompt de sistema en los datos SFT

**Decisión: el system de cada conversación exportada es el prompt de inferencia del alumno, el v1**, aunque el maestro corriera con el v2. `export_sft --prompt` (por defecto `v1`) reescribe el primer mensaje. En la fila queda `prompt_mestre` («v1»/«v2») y `canal` («text» o `voz-ca-teclat`).

- **Por qué:** el alumno se sirve con el v1 (`AGENT_PROMPT` por defecto en el runner, `run_candidate.sh` y la voz). Si se entrenara con el v2 en el contexto, en inferencia vería otro prompt y el comportamiento quedaría atado a unas instrucciones que no tendrá. Con el v1, lo que pedía el v2 pasa a los pesos: es destilar el prompt.
- **No cambia el aprobado:** `export_sft` puntúa el registro con el prompt con el que corrió. El scorer usa el system como respaldo de las cifras, pero el v2 no añade ninguna cifra (lo fija un test), así que el aprobado es el mismo con cualquiera de los dos.
- Si una regla posterior hace del v2 el prompt por defecto, se reexporta con `--prompt v2` y el v3 se vuelve a medir con ese prompt.
- Comprobado: reexportar con este código los registros del v2 (jobs 49458503 y 49462609, con `--fit-context 8192`) da las mismas 380 conversaciones (342 + 38) y el mismo system que `data/build/sft-conv-v2`.

### Regla de decisión (fijada el 28/11/2026, antes de generar los datos del v3)

Se corren `salamandra-7b-fc-lora2` y `salamandra-7b-fc-lora3` en modo `verificador`, con el prompt v1, en texto y k=4, en el mismo job y con el simulador de siempre, sobre `--set dev,dev-fora`. **El LoRA v3 sustituye al v2 si cumple las dos condiciones:**

1. **Pasa al menos 8 de las 10 tareas de `dev-fora`:** pass^1 medio de k=4 sumado sobre las 10 tareas, ≥ 8.
2. **El resto de dev no baja más de 3 puntos:** la diferencia pareada v3 − v2 sobre las 44 tareas de dev, con el mismo pass^1 medio de k=4, es ≥ −3,0 puntos. Vale la estimación puntual; el IC 95 % se da como información.

**Si falla alguna, se queda el LoRA v2.** Si alguna tarea no tiene sus 4 ejecuciones, la regla no se aplica (`incomplet`) y se repite lo que falte. Las filas de voz o de otro prompt son otras filas de `eval.bench.stats` y no cuentan. La regla está en código: `eval/bench/regla_lora3.py` (los umbrales son los de `regla_fora.py`). Si el v3 pasa, en un commit aparte se cambia `salamandra-7b-fc-lora2` por `-lora3` donde se elige el modelo (voz, prova, carga) y se anota en `cifras.md`.

### Comandos (en orden; ninguno lanzado)

Desde el worktree de la rama `bench/lora3`. Gastadas 26,67 de 40 GPU-h, con 6 reservadas para el hackathon: quedan 7,33. **Tope del v3: 3,5 GPU-h.** Los `--time` están puestos para que, aunque todos los jobs agoten su tiempo, la suma no pase de 3,5.

```sh
mn5/sync.sh push                       # código y train-fora.jsonl (sin push-data: snapshot y fixtures no cambian)
R='cd /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo &&'
M=/gpfs/projects/$MN5_ACCOUNT/$USER/models

# 1. Maestros en texto sobre train-fora, k=2, prompt v2, orquestador: qwen3.5-4b y mistral-small-3.2
ssh marenostrum "$R MCP=1 RUNS=2 RUNNER='sh mn5/run_candidate.sh' BENCH_ARGS='--set train-fora' \
  BENCH_MODES=orquestador BENCH_PROMPTS=v2 sbatch --job-name=lora3-mestres --time=00:25:00 \
  mn5/bench.sbatch qwen3.5-4b mistral-small-3.2"

# 2. Maestro con ruido de ASR: gestión de train-fora + train, k=1, teclado, ASR ca (limitado por tiempo)
ssh marenostrum "$R MCP=1 RUNS=1 RUNNER='sh mn5/run_candidate.sh' BENCH_ARGS='--set train-fora,train --tipus gestio' \
  BENCH_MODES=orquestador BENCH_PROMPTS=v2 VOZ_ASR=$M/whisper-large-v3-ca-punctuated-3370h-fp16 \
  VOZ_MATXA=$M/matxa-tts-v2/matxa_v2_multiaccent_graphemes_20_steps_wavenext.onnx VOZ_LANGS=ca VOZ_TECLATS=1 \
  VOZ_DEVICE=cuda:1 CAND_GPU_UTIL=0.70 sbatch --job-name=lora3-mestre-veu --time=00:30:00 mn5/bench.sbatch qwen3.5-4b"

# 3. Portátil: datos SFT = v2 (380) + texto fuera de ámbito + voz, con el prompt v1
mn5/sync.sh pull-results
V2=~/.t3/worktrees/ainahack26/T-2611-bench/eval/results/mn5     # registros de los maestros del v2
J1=<job 1>; J2=<job 2>
uv run python -m eval.bench.export_sft --fit-context 8192 --out data/build/sft-conv-v3 \
  $V2/49458503/qwen3.5-4b.jsonl $V2/49462609/mistral-small-3.2.orquestador.jsonl \
  eval/results/mn5/$J1/qwen3.5-4b.orquestador.v2.jsonl eval/results/mn5/$J1/mistral-small-3.2.orquestador.v2.jsonl \
  eval/results/mn5/$J2/qwen3.5-4b.orquestador.v2.voz-ca-teclat.jsonl
mn5/sync.sh push-sft data/build/sft-conv-v3

# 4. Entrenamiento (mismos hiperparámetros que el v2) y fusión, en gpfs_projects (ver «Disco» antes)
ssh marenostrum "$R OUT_ROOT=/gpfs/projects/$MN5_ACCOUNT/$USER/out sbatch --job-name=fc-lora-v3 --qos=acc_training \
  --time=00:40:00 mn5/train.sbatch salamandra-7b-fc-2607 --format conv --data data/build/sft-conv-v3 --max-len 8192 \
  --tokens-per-batch 8192 --epochs 3 --lr 2e-4 --rank 32 --max-minutes 30"

# 5. Evaluación para la regla: los dos LoRA, verificador, v1, k=4, dev + dev-fora, en el mismo job
ssh marenostrum "$R MCP=1 RUNS=4 RUNNER='sh mn5/run_candidate.sh' BENCH_ARGS='--set dev,dev-fora' \
  BENCH_MODES=verificador sbatch --job-name=lora3-regla --time=00:30:00 mn5/bench.sbatch \
  salamandra-7b-fc-lora2 salamandra-7b-fc-lora3"

# 6. Portátil: veredicto
mn5/sync.sh pull-results; J=<job 5>
uv run python -m eval.bench.scorer --set dev,dev-fora eval/results/mn5/$J/salamandra-7b-fc-lora2.verificador.jsonl \
  eval/results/mn5/$J/salamandra-7b-fc-lora3.verificador.jsonl > eval/results/lora3-scores.jsonl
uv run python -m eval.bench.regla_lora3 eval/results/lora3-scores.jsonl
uv run python -m eval.bench.stats eval/results/lora3-scores.jsonl -k 4 --mitjana --baseline salamandra-7b-fc-lora2+verificador
```

`train_lora.py` ya fusiona el mejor adaptador al acabar (`out/fc-lora-v3/merged`, la ruta de `mn5/models.tsv`), así que no hace falta `merge.sbatch`. Este solo se usa si la fusión falla por cuota: `sbatch mn5/merge.sbatch $WORK/models/salamandra-7b-fc-2607 <out>/adapter <out>/merged`, unas 0,03 GPU-h. Después de cada job: `sacct -j <job> -X --format=JobID,JobName,Elapsed,AllocTRES%50`, y la fila va a `cifras.md`.

| Job | Estimación | Por qué | Máximo (`--time`) |
|---|---:|---|---:|
| 1. Maestros en texto | 0,5 | 118 llamadas por maestro. En el ledger, qwen3.5-4b hizo 360 en 11 min y mistral 360 en 22 min (49458503, 49462609); las de fuera de ámbito son más cortas. Unos 16 min × 2 GPU | 0,83 |
| 2. Maestro con voz | 1,0 | Agota su tiempo a propósito, a unas 4 gestiones por voz por minuto (49479018) | 1,0 |
| 4. Entrenamiento | 0,5 | El v2 hizo 342 conversaciones × 3 épocas en 20 min (49463313). Con unas 470 son unos 28 min × 1 GPU | 0,67 |
| 5. Regla | 0,55 | 432 llamadas como el job 49491412 (14 min), más una segunda carga de modelo | 1,0 |
| **Total** | **≈ 2,55** | Quedan unas 0,95 para repetir un job dentro del tope | **3,5** |

**Si hay que gastar menos** (por orden): quitar mistral del job 1 (−0,2); limitar el job 2 a `--time=00:20`, unas 65 llamadas (−0,33); `--epochs 2` (−0,1). Sin el job 2, el v3 no lleva ruido de ASR y hay que decirlo así.

### Disco en MN5 (`bsc_quota` del 28/11, solo lectura)

- **gpfs_projects:** 248,73 de 250 GB (límite duro 262,5).
- **gpfs_scratch:** 241,61 de 250 GB, compartido con el grupo.
- **Lo que necesita el v3:** el modelo fusionado ocupa unos 15 GB y el adaptador unos 0,3 GB. Hoy no cabe en ninguno de los dos sin borrar algo. El job 4 escribe primero el adaptador y luego el fusionado; si no cabe, falla la fusión, como pasó con el v1 (49458968).

| Dónde | Qué | GB | ¿Se usa? |
|---|---|---:|---|
| projects | ~~`models/ALIA-40b-fc-2606`~~ | 76 | **Borrado el 29/11** (lo eligió Nico) para que quepa el v3. Medido en dev y test; se puede volver a subir |
| projects | `models/Qwen3.5-35B-A3B-FP8` | 35 | Medido en dev y test (k=1) |
| projects | `models/Qwen3.5-9B` | 19 | Medido en dev y test (k=1) |
| projects | `out/fc-lora/adapter` (v1) | 0,3 | Sustituido por el v2 |
| scratch | `out/smoke-2b` | 4,4 | Smoke de Àlex |
| scratch | `out/ft-2b` | 4,4 | Sustituido por `ft-2b-v2` (línea base del motor) |
| scratch | `out/ft-7b`, `models/salamandra-7b-instruct-2606` | 15 + 15 | Líneas base del motor, ya medidas en test |

**Propuesta:** borrar `ALIA-40b-fc-2606` de projects (76 GB; benchmark.md ya lo apuntaba para los secundarios) y escribir el v3 en `/gpfs/projects/$MN5_ACCOUNT/$USER/out/fc-lora-v3`, como el v2. Así sobra sitio para el v3 y para lo que venga. **Alternativa sin borrar un candidato medido:** borrar `out/smoke-2b` y `out/ft-2b` de scratch (8,8 GB, que con los 8,4 libres dan 17,2) y poner el v3 en scratch con `OUT_ROOT=$WORK/out` y su ruta en `models.tsv`. Esto deja scratch casi lleno, y lo comparten otros usuarios. Si el v3 no pasa la regla, se borra su `merged` y se conserva el adaptador. Nadie ha borrado nada: lo decide Nico.

## Calendario

| Fecha | Qué |
|---|---|
| **26/11 (jue)** | Nico pide acceso a `salamandra-7b-fc-2607` (concedido el 27/11). Primer intento de subida de pesos; se cortó a los 2 minutos |
| **27/11 (vie)** | Subida de pesos relanzada como servicio, con reanudación: salamandra-7b-fc, Qwen3.5-4B, Qwen3.5-9B, ALIA-40b, Mistral-Small y Qwen3.5-35B-A3B. `bench.sbatch` arreglado. Plantillas de chat y parsers comprobados. `telefon_mcp` con lectura y el esqueleto de sesión y `/admin`. Arreglos del JSON en vLLM, de CUDA en `retrieve.py` y del evaluador |
| **28/11 (sáb)** | Smoke test de parsers en `acc_debug`. Generador de tareas y 40 de dev. Piloto del simulador (15 conversaciones) |
| **29–30/11** | `telefon_mcp` con escrituras y estado. Runner con concurrencia de 16. Primera pasada en dev del núcleo, los frontera y las líneas base |
| **01/12 (mar) 12:00** | Inscripción. Iteración del prompt y del orquestador, solo en dev. Secundarios |
| **02/12 (mié)** | Pasada limpia en dev con el contrato casi congelado |
| **03/12 (jue)** | **Compuerta del LoRA.** Contrato congelado. Si se hace: trayectorias de los frontera (0 GPU-h) y `train_lora.py` adaptado a varios turnos con `tool_calls` |
| **04–05/12** | Barrido de LoRA. Capa B con degradación telefónica (filtro de 300–3400 Hz, ruido de 10–15 dB de SNR y μ-law a 8 kHz) y error de entidades |
| **06–07/12** | **Se abre el test una sola vez:** los mejores, los frontera, la ablación y transfer. Auditoría de 30 respuestas |
| **08/12** | Capa C: 30 tareas por voz, latencia por etapa y carga |
| **09–10/12** | `docs/cifras.md` congelado y gráficas del deck |

## Qué recortar si vamos tarde

En este orden:
1. Los secundarios.
2. La pasada 3 de dev.
3. k=4 solo en los 3 mejores.
4. El LoRA, porque la ablación sin él sigue valiendo.
5. Capa B con 2 ASR.
6. Capa C reducida a latencia y carga.

## Lo que el pitch necesita sí o sí

1. La tabla del test, con calidad frente a latencia y coste por llamada, y los modelos Aina dentro.
2. La ablación con 0 escrituras sin confirmar.
3. El WER y el error de entidades a 8 kHz.
4. La auditoría a mano.
5. La latencia de voz a voz por etapa.

## Pendiente de comprobar

- Que los parsers y `strict` de los dos modelos fc de Aina funcionan en vLLM 0.27. Se ve en el smoke test del 28/11.
- Que Qwen3.5 y Gemma 4 funcionan con transformers 5.15 y vLLM 0.27.
- El catalán real de Qwen3.5 y de Mistral-Small. Lo dice la pasada de dev.
- Que Nemotron-49B en FP8 sirve como ciudadano en catalán. Lo dice el piloto.
- Si los Whisper de Aina se entrenaron con los datasets públicos de la capa B. Hay que revisar sus model cards.
