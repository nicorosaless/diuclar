# Plan: agente telefónico de trámites (Aina Hack 2026)

Decidido en la sesión de grilling del 2026-11-25. Las fuentes y los datos del evento están en [ainahack.md](ainahack.md) y [ainakit.md](ainakit.md).

## Idea en una frase

Un agente de voz al que se llama por teléfono. Entiende catalán y castellano y acompaña al ciudadano en un trámite de la Generalitat. Para ello llama a herramientas de un MCP de trámites. Si no puede resolver el caso, lo deriva a una persona con todo el contexto ya recogido. El núcleo del pitch es un benchmark propio que justifica la elección y el post-training del modelo.

## Reto y riesgos de las bases

- Reto: el **3, acompañamiento a la ciudadanía**. Las bases del 2026-11-05 dicen que los retos se anuncian «uns dies abans»; asumimos el riesgo de que cambien.
- Antes del evento preparamos la infraestructura, el benchmark, los modelos y el MCP. El producto se monta durante las 24 h. La propuesta no se puede haber presentado en público antes (§5.9).
- Componentes de Aina: ASR (Whisper ca), TTS (Matxa central) y datos de Aina en el benchmark. Así se cumple §8.8, y Aina tiene un papel central, no decorativo.

## Business case

- El 012 atendió **2.322.402 llamadas en 2025**, más que ningún año desde 2017, con unos 350 agentes. De enero a octubre de 2026 lleva 2,25 M, un 14 % más que el año anterior. La consulta más frecuente es la **Renda garantida**, con 83.738 llamadas. Fuentes: [govern.cat](https://govern.cat/salapremsa/notes-premsa/891984/el-012-fa-el-salt-definitiu-i-des-d-avui-ja-atendra-tambe-els-caps-de-setmana-de-dilluns-a-diumenge) y [cronicaglobal](https://www.cronicaglobal.cat/vida/20261114/telefon-generalitat-aten-caps-setmana-nou-horari/1003742812087_0.html).
- El mensaje es «el agente resuelve la mayoría de llamadas y deriva el resto con el contexto», no «sustituimos a los agentes».
- La cifra de 100.000 quejas y sugerencias de 2025 **no está verificada**. No sale en el pitch sin fuente.

## Arquitectura

```
Móvil ──PSTN──> Twilio (número ES, μ-law 8 kHz)
                  │ Media Streams (WebSocket)
                  ▼
            Pipecat (VM pública)
  VAD Silero ─> ASR Whisper-ca ─> LLM + tools ─> TTS ─> Twilio
                                   │              ├─ ca: Matxa central (Aina)
                                   │              └─ es: Phonon 40M (gradium/phonon-40m-es)
                                   ▼
                          MCP de trámites (HTTP)
                                   │
                    eventos ───────┴──> Consola del operador (web)
```

- **Telefonía:** Twilio con número geográfico español. Pide KYC con el DNI de Nico, y el número lo pide él. El audio es μ-law a 8 kHz: la red telefónica no lleva banda ancha, y es la misma condición del 012.
- **Orquestación:** Pipecat (serializador de Twilio, `MCPClient`, frases de relleno en `on_function_calls_started`).
- **Turnos:** Silero VAD con `stop_secs` ajustado. Ni Smart Turn v3 ni el detector de LiveKit soportan catalán.
- **Naturalidad:** todo en streaming. Mientras el LLM sigue generando, el TTS ya sintetiza la primera frase, y durante las herramientas se dice una frase de relleno («Un moment, ho comprovo…»). Hay barge-in: el usuario puede interrumpir al agente.
- **Idioma:** entiende catalán y castellano y responde en el idioma del usuario. Por defecto habla catalán, y castellano si el usuario habla en castellano.
- **ASR:** `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h` (fp16, `beam_size=1`) por cada segmento que corta el VAD. La versión final sale del benchmark.
- **TTS ca:** `projecte-aina/matxa-tts-cat-multispeaker` o `BSC-LT/matxa-tts-v2-ca-central-graphemes`, ambos Apache 2.0, con acento central.
- **TTS es:** `gradium/phonon-40m-es`. Es CC BY‑NC, con acceso restringido, pero la cuenta HF `nicorosales` ya tiene acceso (comprobado con `hf download` el 2026-11-25).
- **Cómputo de la demo:** una H100 en la nube, con un respaldo pequeño en L4/T4 o CPU: faster-whisper, un LLM pequeño y Matxa. MN5 no sirve para la llamada en directo: el túnel SSH solo lleva TCP, la sesión interactiva dura como mucho 2 h y no hay salida a internet.

## MCP de trámites

Es viable. Seguimos el patrón de [reforma-digital](https://github.com/samuelcorsan/reforma-digital) (MIT): `createGencatTramitsMcp()`, ruta HTTP POST sin sesión que responde JSON, herramientas con esquemas zod y una línea de fuente y licencia en cada respuesta. reforma-digital no tiene nada de Cataluña ni de trámites.

**Fuentes reales** (SODA, sin clave, actualización diaria):

| Dataset | Uso |
|---|---|
| [`mpt8-vn6c`](https://analisi.transparenciacatalunya.cat/resource/mpt8-vn6c.json) Tràmits Generalitat | 2.413 trámites: qué es, a quién se dirige, requisitos, documentación, plazos, tasas, pasos y canales |
| [`9p3b-4s2k`](https://analisi.transparenciacatalunya.cat/resource/9p3b-4s2k.json) Catàleg de procediments | Silencio administrativo, recursos y tramitación electrónica |
| [`8gmd-gz7i`](https://analisi.transparenciacatalunya.cat/resource/8gmd-gz7i.json) Equipaments | Oficinas de treball, registro y OAC, con coordenadas |
| [`2e8u-gndn`](https://analisi.transparenciacatalunya.cat/resource/2e8u-gndn.json) Tràmits en línia | Formulario, firma y acceso con identificación |

Licencia: [llicència oberta d'ús d'informació – Catalunya](https://web.gencat.cat/ca/generalitat/dades-indicadors/dades-obertes/llicencies), que obliga a citar la fuente y la fecha. No se hace scraping de tramits.gencat.cat: su `robots.txt` lo prohíbe y el dataset lo hace innecesario.

**Trámites de la demo:** Renda garantida (21222/21221), título de família nombrosa (8624), grado de discapacidad (8726) y cita previa en una OAC u oficina de treball.

**Herramientas:**

| Herramienta | Tipo |
|---|---|
| `buscar_tramit({q, perfil?, idioma})` | real |
| `ver_tramit({id, idioma})` | real |
| `checklist_documents({id, modalitat, situacio?})` | real, curada para los 4 trámites |
| `oficines_properes({tipus, municipi \| lat,lon})` | real |
| `esquema_formulari({id})` | semirreal, campos curados |
| `validar_formulari({id, dades})` | simulada: DNI/NIE con su letra de control, campos obligatorios |
| `presentar_sollicitud({id, dades})` | simulada, `simulat:true` |
| `disponibilitat_cita` / `reservar_cita` | simuladas |
| `estat_expedient({numero_registre})` | simulada, con máquina de estados |
| `derivar_a_huma({motiu, resum})` | simulada; también la puede lanzar el operador desde la consola |

Las simuladas llevan `simulat:true` e indican el canal real: idCAT, 012 o gen.cat/citaprevia. No se envía nada a ninguna sede.

Pendiente de curar: `modalitat_documentacio` y `modalitat_requisits` llegan como texto aplanado. Además, el silencio de la RGC difiere entre la ficha y el catálogo de procedimientos.

## Benchmark

Tiene tres capas, para separar el error del LLM del error de la cascada de voz. Se basa en τ²-bench, τ-voice y MTVA-Bench.

### Capa A: el LLM como agente, en texto

- **Tareas:** 60 × 4 intentos por modelo. 20 de desarrollo, para iterar los prompts, y 40 de test congeladas, que no se miran hasta la pasada final.

  | Categoría | Nº |
  |---|---|
  | Camino feliz | 18 |
  | Falta información | 10 |
  | Trámite equivocado o ambiguo | 8 |
  | Fuera de alcance | 6 |
  | El usuario se corrige | 6 |
  | Cambio entre catalán y castellano | 6 |
  | Entidad mal transcrita | 6 |

- **Cada tarea** lleva una persona (edad, dialecto, paciencia), un objetivo oculto y lo que el ciudadano sabe. Se comprueba de forma **determinista contra el estado final de la BD simulada**, más una lista de acciones prohibidas. Un juez LLM solo valora las aserciones del tipo «debe informar de X», con poco peso.
- **Datos sintéticos y ciudadano simulado:** los generan **subagentes de T3 con un modelo barato** (`gemini-3.8-flash` en Gemini multicuenta, o `claude-haiku-5-5`). El simulador es de una familia distinta a la del modelo que se evalúa. Se leen 20 conversaciones a mano para medir su tasa de error, y una parte se repite con un segundo simulador para comprobar que el orden de los modelos se mantiene.
- **Modelos comerciales:** se evalúan **como subagentes de T3, dentro de su harness, con el MCP conectado**. Cada uno recibe un system prompt explícito: es un agente telefónico del 012 y tiene que resolver la tarea usando solo las herramientas del MCP. Sin API directa.
  - `gpt-6.2-sol`, medium (Codex multicuenta).
  - `claude-haiku-5-5`, high (Claude multicuenta).
  - Su latencia no es comparable con la de vLLM, así que en la diapositiva salen como **techo de calidad** y sin latencia.
- **Modelos abiertos,** servidos con vLLM en MN5 en lotes:
  - `Qwen/Qwen3.5-9B` sin razonamiento.
  - `BSC-LT/salamandra-7b-fc-2607`.
  - `BSC-LT/ALIA-40b-fc-2606` en fp8, como techo abierto.
  - `google/gemma-4-E4B-it`.
  - `LiquidAI/LFM3-1.7B`, directo y con una rama de traducción: catalán a castellano con `projecte-aina/aina-translator-ca-es`, el LLM, y de vuelta con `aina-translator-es-ca`. Esta rama es solo un experimento, porque añade dos saltos de latencia y estropea entidades.
  - `salamandra-7b-instruct-2606` **queda fuera**: su ficha dice «No Function Calling». `Salamandra-7B-fc-evo-2611` también queda fuera por ahora: es experimental y de acceso restringido.
- **Métricas:**
  - pass^1 y pass^4 (fórmula de τ-bench).
  - Exactitud de los argumentos.
  - Tasa de herramientas inventadas o prohibidas.
  - Desglose por categoría.
  - € por llamada en los abiertos.
- **Estadística:** IC 95 % por bootstrap por tarea, más la diferencia pareada entre modelos. Con 40 tareas de test el IC ronda ±15 pp, así que una diferencia menor no la afirmamos.

### Capa B: ASR, sin grabar a nadie

- **WER absoluto** con conjuntos públicos humanos:
  - [CV Catalan Accents](https://huggingface.co/datasets/projecte-aina/commonvoice_benchmark_catalan_accents), 5 dialectos.
  - [ParlamentParla](https://huggingface.co/datasets/projecte-aina/parlament_parla) `other_test`.
  - [CAESAR-TV3](https://huggingface.co/datasets/BSC-LT/CAESAR-TV3), para el cambio entre catalán y castellano.
  - El WER de 3CatParla está inflado porque comparte hablantes entre particiones. No se usa como cifra principal.
- **Frases de trámites** con DNI/NIE, fechas, teléfonos, direcciones y nombres, sintetizadas con **varios TTS**: ElevenLabs si tiene catalán, Matxa multiaccent, vermut, OmniVoice y P2. Sirven para medir la exactitud por entidad y el orden entre modelos, no el WER absoluto, porque el TTS da unos 10 pp de WER mejor que una voz real. Esa diferencia se publica.
- **Todo se mide a 16 kHz y después pasado por G.711 μ-law a 8 kHz.** La degradación por teléfono es un resultado en sí misma.
- **Normalizador propio para catalán:** números («vint-i-u» = 21), `l·l` y apóstrofos. El `BasicTextNormalizer` de Whisper parte «col·legi» y «l'Ajuntament».
- **Modelos:**
  - `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h`
  - `projecte-aina/faster-whisper-large-v3-ca-3catparla`
  - `BSC-LT/whisper-bsc-large-v3-cat`
  - `BSC-LT/whisper-timestamped-cs`
  - `projecte-aina/stt_ca-es_conformer_transducer_large`
  - `BSC-LT/ConMamba-small-ca`
  - `projecte-aina/stt-ca-citrinet-512`

  Se mide WER, CER, exactitud por entidad y latencia hasta la transcripción final.
- Sin RL ni fine-tune sobre el ASR.

### Capa C: de extremo a extremo por voz

- Entre 100 y 200 turnos sobre el pipeline real de Pipecat, con audio sintético inyectado y las llamadas de ensayo grabadas.
- La latencia se mide **desde fuera, grabando la llamada**: desde que el usuario termina de hablar hasta el primer audio del agente.
  - p50 y p95, con los turnos con herramienta aparte.
  - Desglose por etapa: fin de turno, ASR, TTFT del LLM y primer audio del TTS.
  - Barge-in: tasa de parada y latencia de parada.
- TTS: calidad frente a latencia hasta el primer audio, comparando Matxa con vermut y P2 solo como referencia.

## Post-training

Se decide con los resultados de la capa A.

1. **Principal:** LoRA de tool calling en catalán sobre el mejor modelo abierto, con trayectorias sintéticas generadas contra el MCP. Se entrena en MN5 y se vuelve a medir con el test congelado.
2. **Si el VAD corta o tarda demasiado:** reentrenar Smart Turn para catalán.

## Consola del operador (web)

Una sola pantalla en directo, conectada a la llamada:

- La transcripción de los dos lados.
- La línea de tiempo de herramientas: argumentos, resultado y latencia.
- El estado del expediente: datos recogidos, checklist de documentos y lo que falta.
- Avisos de casos difíciles: DNI inválido, el usuario se corrige, fuera de alcance, cambio de idioma.
- El botón **«derivar a humano»**.

## Pitch (5 min, formato MAPS)

Es un deck web en Next.js como el de `~/src/respirahackathon2026/web/components/deck`: diapositivas en vivo agrupadas por partes, cronómetro, la app abierta en medio de la presentación y un anexo de respuestas al jurado (la pregunta como título y la respuesta corta como titular).

| Parte | Tiempo | Contenido |
|---|---|---|
| Problema | 0:40 | 012: 2,32 M de llamadas, +14 %, 350 agentes, la RGC en cabeza |
| Idea y arquitectura | 0:30 | Una diapositiva con el esquema |
| **Demo** | 1:45 | Llamada en directo desde el móvil, con la consola del operador al lado |
| Benchmark y post-training | 1:15 | Dispersión con pass^1 frente a latencia p95 (IC y frontera de Pareto) y mapa de calor modelo × categoría, más la tabla de ASR a 16 y 8 kHz |
| Despliegue y negocio | 0:30 | Coste por llamada y H100 frente a CPU (replicabilidad) |
| Cierre | 0:20 | |

Al anexo van: recogida y generación de datos, construcción del benchmark, detalles del entrenamiento, casos límite, licencias (Phonon y Matxa multiaccent son NC), MN5 y uso de IA.

## Repo

| Ruta | Contenido |
|---|---|
| `mcp/` | Servidor de trámites en TypeScript, con el patrón de reforma-digital |
| `bench/` | Python: capas A, B y C |
| `agent/` | Pipecat |
| `web/` | Next.js: deck y consola del operador |
| `docs/cifras.md` | Fuente única de las cifras del deck y de la web |

Cada bloque va en su propia rama y worktree. Nada de push ni merge sin autorización de Nico.

## Calendario

| Fecha | Hito |
|---|---|
| 28/11 | MCP de lectura con datos reales y partes simuladas. 60 tareas generadas (20 de desarrollo y 40 de test congeladas) |
| 01/12 | **Cierre de la inscripción a las 12:00.** Resultados de la capa A |
| 05/12 | Capa B, más la capa C con Pipecat y Twilio funcionando |
| 08/12 | Post-training y nueva medición |
| 10/12 | Deck y consola del operador |
| 11–12/12 | Aina Hack: construir el producto final y hacer el pitch |

## Pendiente de Nico

- Inscribir al equipo antes del 1 de diciembre a las 12:00.
- Abrir la cuenta de Twilio y pedir el número español, que requiere KYC con su DNI.
- Decir cuántas horas de MN5 se pueden gastar. La cuenta es la misma que la del proyecto de TTS.
- Decidir si se pregunta a events@eurecat.org por el trabajo preparatorio y por la cláusula de licencia exclusiva (§13.3).

## Sin confirmar

- Los retos definitivos.
- Que ElevenLabs tenga catalán.
- La latencia real de los Whisper de Aina en una H100 (la estimación es de 0,15–0,3 s por frase).
- La calidad en catalán de Qwen3.5, Gemma 4 y LFM3 más allá de CLAM.
- La cifra de 100.000 quejas.
