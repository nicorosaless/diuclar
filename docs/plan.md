# Plan: agente telefónico de trámites (Aina Hack 2026)

**v3.** Sale del grilling del 2026-11-25, la revisión de Fable 5.2 high, la investigación sobre post-training y salvaguardas, y la crítica de Gemini 4 Neon high. Las fuentes del evento están en [ainahack.md](ainahack.md) y [ainakit.md](ainakit.md).

## Idea en una frase

Un agente de voz al que se llama por teléfono. Entiende catalán y castellano, y acompaña al ciudadano en un trámite de la Generalitat llamando a las herramientas de un MCP de trámites. Lo que no resuelve lo deriva a una persona con el contexto ya recogido. El pitch se apoya en una demo telefónica que funcione sí o sí y en un benchmark propio que justifica qué modelo usamos y su post-training.

## Prioridades

Si hay que elegir, gana el número más bajo:

1. **Una demo telefónica impecable y modular**: llamada → ASR → LLM → herramientas → TTS, con plan B.
2. **El benchmark de la capa A con buena potencia estadística**, que es la historia del modelo.
3. **Salamandra-fc al nivel de Qwen.** El post-training sirve sobre todo para que un LLM de Aina llegue al nivel del mejor abierto. Para BSC y la Generalitat es el relato ganador, y además refuerza el criterio de «componentes Aina».
4. Las capas B y C.
5. El LoRA, solo si pasa la compuerta del 3/12.

## Reto y riesgos de las bases

- **Reto 3, acompañamiento a la ciudadanía.** Las bases del 2026-11-05 dicen que los retos se anuncian «uns dies abans». Asumimos el riesgo de que cambien.
- **Qué traemos y qué se construye allí.**
  - **Traemos:** infraestructura, benchmark, modelos, el MCP con 3 trámites y el pipeline de voz.
  - **Se construye durante las 24 h:** la consola del operador, el adaptador al reto definitivo, el trámite de discapacidad, el adaptador municipal (AOC) y el guion final.

  Así hay trabajo real y visible en el hack, y nos adaptamos si los retos cambian.
- **Revisión del código (§8.9) y presentación previa (§5.9).** El repo es privado. Al llegar ponemos la etiqueta `pre-hack`, y en el pitch decimos en una línea qué traíamos y qué se ha hecho allí. No metemos código valioso de otros proyectos, como el TTS propio, por la licencia exclusiva de §13.3.
- **No consultamos a Eurecat.** La decisión es de Nico. Asumimos el riesgo de §5.9 y de §13.3, y lo reducimos con lo anterior.
- **Componentes de Aina:**
  - ASR: Whisper ca.
  - TTS: Matxa central.
  - LLM: salamandra-7b-fc, si llega al nivel de Qwen.
  - Guard: fuera del camino crítico.
  - Datasets de Aina en el benchmark.

## Business case

- **012:** **2.322.402 llamadas en 2025**, el máximo desde 2017, con unos 350 agentes. De enero a octubre de 2026 lleva 2,25 M (+14 %). La consulta más frecuente es la **Renda garantida**, con 83.738 llamadas. Fuentes: [govern.cat](https://govern.cat/salapremsa/notes-premsa/891984/el-012-fa-el-salt-definitiu-i-des-d-avui-ja-atendra-tambe-els-caps-de-setmana-de-dilluns-a-diumenge) y [cronicaglobal](https://www.cronicaglobal.cat/vida/20261114/telefon-generalitat-aten-caps-setmana-nou-horari/1003742812087_0.html).
- **El mensaje:** el agente resuelve la mayoría de las llamadas y deriva el resto con el contexto ya recogido. No vendemos «sustituimos a los agentes».
- **Las 100.000 quejas de 2025 no están verificadas.** No salen en el pitch sin fuente.

## Arquitectura

```
Móvil ──PSTN──> Twilio (número ES, región Irlanda, μ-law 8 kHz, DTMF)
                  │ Media Streams (WebSocket)
                  ▼
            Pipecat (VM en la UE, junto a la GPU)
  VAD ─> ASR + idioma ─> detector de crisis (reglas) ─> LLM + tools ─> verificador por frase ─> normalizador ─> TTS ─> Twilio
                                                         │                                                     ├─ ca: Matxa central
                                   estado de la llamada ─┘                                                     └─ es: Phonon 40M
                                                         ▼
                                                MCP de trámites (HTTP)
                                                         │
                          eventos (+ guard asíncrono) ───┴──> Consola del operador (web)
```

### Telefonía

- **Twilio** con un número geográfico español y cuenta de pago. La cuenta de prueba antepone una locución, así que no sirve. El número hay que pedirlo **hoy**, porque el KYC con el DNI de Nico tarda días. Plan B: un segundo proveedor o SIP.
- El audio es μ-law a 8 kHz, la misma condición que tiene el 012.
- Admite DTMF: el DNI, el teléfono, el número de expediente y las confirmaciones («prem 1») se pueden teclear.

### Orquestación

**Pipecat.** Lo usamos por el serializador de Twilio, `MCPClient` y las frases de relleno en `on_function_calls_started`.

### Turnos

- **Fin de turno:** Silero VAD con `stop_secs` según la fase. Se alarga mientras el usuario dicta un DNI o una dirección. No reentrenamos Smart Turn.
- **Barge-in:** `MinWordsUserTurnStartStrategy` con 2 o 3 palabras, más palabras de escape. Se desactiva el `should_interrupt` del ASR.

### Silencios

**Nunca se cuelga de golpe.**

| Silencio | Qué hace el agente |
|---|---|
| 8 s | «Hi ets? Si estàs buscant un document, t'espero.» |
| 60 s | Ofrece seguir esperando o derivar a una persona |
| 3 min | Cierra con una frase amable e indica cómo volver a llamar |

### Idioma

- Se detecta en cada turno con el idioma que devuelve el ASR, y solo se cambia tras 2 turnos seguidos en el otro idioma.
- Por defecto, catalán.
- Si el Whisper-ca transcribe mal el castellano (se mide con CAESAR), el ASR pasa a ser `projecte-aina/stt_ca-es_conformer_transducer_large`.

### ASR

- `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h` (fp16, `beam_size=1`) sobre cada segmento que corta el VAD.
- Filtros para las alucinaciones en silencios: `no_speech_prob` y longitud mínima.

### TTS

- **Catalán:** `projecte-aina/matxa-tts-cat-multispeaker` (Apache 2.0) o `BSC-LT/matxa-tts-v2-ca-central-graphemes` (GPL-3.0 según Hugging Face, 28/11).
- **Castellano:** `gradium/phonon-40m-es`, CC BY-NC y de acceso restringido. La cuenta HF `nicorosales` ya tiene acceso (comprobado con `hf download` el 2026-11-25).
- Elegimos voces parecidas en los dos idiomas.
- **Normalizador antes del TTS:**
  - cifras, euros y fechas con día de la semana;
  - el DNI en grupos;
  - sin URL ni markdown.

### Verificación sin romper la latencia

El LLM genera en streaming, pero **el TTS recibe frase a frase y cada frase pasa antes por el verificador**. Solo se retiene una frase, unos 100–300 ms extra la primera vez. Un verificador determinista tarda menos de 5 ms.

- Si una frase falla, se descarta y se regenera esa frase una vez.
- Si vuelve a fallar: «No ho sé amb seguretat» y se ofrece derivar.
- Nunca se emite audio sin verificar.

### Guard

`BSC-LT/salamandra-7b-instruct-guard` corre **de forma asíncrona sobre las respuestas ya emitidas**. Marca avisos en la consola y en el benchmark, y no bloquea. Solo entra en la H100: no está en el respaldo L4.

### Latencia

**Objetivo: p50 < 1,5 s y p95 < 2,5 s de voz a voz** en turnos sin herramientas.

| Etapa | Presupuesto |
|---|---|
| VAD | 0,5–0,8 s |
| ASR | 0,2–0,3 s |
| Primer token del LLM | 0,3–0,4 s |
| Primera frase + verificador | 0,1–0,3 s |
| Primer audio del TTS | 0,2–0,3 s |
| Red | 0,2–0,3 s |

### Cómputo de la demo

- **Principal:** una H100 en la nube, reservada y caliente.
- **Respaldo:** una L4 de 24 GB con faster-whisper, el LLM en int8/AWQ y Matxa, sin guard. Hay que medir que todo quepa.
- **MN5 no sirve en directo.** El túnel solo lleva TCP, como mucho 2 h, y sin salida a internet. Lo usamos solo por lotes.

## MCP de trámites

**La especificación completa para implementarlo está en [mcp.md](mcp.md).** Incluye endpoints, estado por sesión, snapshot, herramientas con sus entradas y salidas, errores, tests e hitos. Este apartado es el resumen.

Es viable. Copiamos el patrón de [reforma-digital](https://github.com/samuelcorsan/reforma-digital) (MIT): un servidor MCP con streamable HTTP que responde JSON, herramientas definidas con zod y una línea con la fuente y la licencia en cada respuesta. Hay dos diferencias con reforma-digital:
- **Estado por sesión** (`/mcp/:session`) y rutas `/admin` para el benchmark.
- **Lectura desde un snapshot congelado de los datos**, para que el benchmark sea reproducible.

**Fuentes reales.** Se consultan por SODA, sin clave, y se actualizan cada día:

| Dataset | Uso |
|---|---|
| [`mpt8-vn6c`](https://analisi.transparenciacatalunya.cat/resource/mpt8-vn6c.json) Tràmits Generalitat | 2.413 trámites: qué es, a quién va dirigido, requisitos, documentación, plazos, tasas, pasos y canales |
| [`9p3b-4s2k`](https://analisi.transparenciacatalunya.cat/resource/9p3b-4s2k.json) Catàleg de procediments | Silencio, recursos, tramitación electrónica |
| [`8gmd-gz7i`](https://analisi.transparenciacatalunya.cat/resource/8gmd-gz7i.json) Equipaments | Oficinas de treball, registro y OAC, con coordenadas |
| [`2e8u-gndn`](https://analisi.transparenciacatalunya.cat/resource/2e8u-gndn.json) Tràmits en línia | Formulario, firma, acceso identificado |
| AOC e-TRAM 2.0 ([CKAN](https://dadesobertes.seu-e.cat/api/aoc/action/package_show?id=cataleg-tramits-plataforma-etram2)) | 23.176 trámites municipales. Es el adaptador para el ámbito local de la Diputació y **se hace en las 24 h** |

**Licencia:** [llicència oberta d'ús d'informació – Catalunya](https://web.gencat.cat/ca/generalitat/dades-indicadors/dades-obertes/llicencies). Obliga a citar la fuente y la fecha. No hacemos scraping de tramits.gencat.cat.

**Trámites:**
- **Antes del hack:** Renda garantida (21222/21221), título de família nombrosa (8624) y cita previa.
- **En las 24 h:** grado de discapacidad (8726) y uno municipal del AOC.

**Herramientas:**

| Herramienta | Tipo | Fase |
|---|---|---|
| `buscar_tramit({q, perfil?, idioma})` | real | descubrir |
| `ver_tramit({id, idioma})`, devuelve campos recortados | real | descubrir |
| `oficines_properes({tipus, municipi \| lat,lon})` | real | descubrir |
| `checklist_documents({id, modalitat, situacio?})` | real, curada | formulario |
| `esquema_formulari({id})` | semirreal | formulario |
| `validar_formulari({id, dades})` | simulada; comprueba la letra del DNI/NIE con `n mod 23` | formulario |
| `presentar_sollicitud({id, dades, confirmat})` | simulada | formulario |
| `disponibilitat_cita` / `reservar_cita({…, confirmat})` | simuladas | cita |
| `estat_expedient({numero_registre})` | simulada, con máquina de estados | seguimiento |
| `derivar_a_huma({motiu, resum})` | simulada; también la puede lanzar el operador desde la consola | siempre |

- **Herramientas por fase.** En cada fase el modelo ve solo 4 o 5 herramientas, más `derivar_a_huma`.
- **Confirmación de escrituras.** Las escrituras exigen `confirmat:true`, que pone el orquestador en un **estado de confirmación dedicado**:
  1. Lee el resumen en voz alta.
  2. Acepta solo un «sí» o «correcte» que no vaya seguido de ninguna corrección, o bien «prem 1».
  3. Si oye «sí, però…» o cualquier cambio, vuelve a la fase de recogida de datos.

  El LLM nunca pone `confirmat`.
- **Herramientas simuladas.** Llevan `simulat:true` y el canal real (idCAT, 012, gen.cat/citaprevia). No se envía nada a ninguna sede.
- **Pendiente:**
  - curar `modalitat_documentacio` y `modalitat_requisits`, que llegan aplanados;
  - aclarar el silencio administrativo de la RGC, porque la ficha y el catálogo de procedimientos dicen cosas distintas.

## Salvaguardas

### Alucinaciones

- El agente solo afirma lo que devuelven las herramientas durante esa llamada, citando el id del trámite y la fecha. **Nunca dice si el usuario tiene derecho o no.** Así se evita además el alto riesgo del anexo III 5(a) del AI Act.
- **Verificador por frase**, contra los *slots* ligados al `tramit_id` activo:
  - Normaliza los números escritos con letras en catalán y castellano («sis-cents seixanta-quatre euros» → 664 €, «tres mesos»).
  - Rechaza una cifra correcta si pertenece a otro trámite de la misma llamada.
  - Detecta negaciones cerca de los requisitos («no cal», «no és necessari») y las marca para revisión.
- **Lo que el verificador no detecta**, como las omisiones de requisitos excluyentes o las verdades a medias, se mide con una **auditoría manual de 30 respuestas** contra las fichas reales. Se reporta aparte del verificador para no hacer Goodhart con él.
- Si `buscar_tramit` no encuentra nada o la puntuación es baja, el agente deriva.

### Entidades por voz

- DNI/NIE con letra de control, leído en grupos y con un sí explícito.
- Si falla dos veces, se pasa a DTMF o a deletrear.
- Las fechas se leen con el día de la semana y los teléfonos, de dos en dos.

### Contexto

- El objeto de estado (`tramit_id`, datos, documentos que faltan, idioma, fase) vive en el orquestador y en el MCP. Se reinyecta en cada turno junto con los últimos 4–6 turnos.
- **`context_usuari`**: un campo libre donde el LLM anota las circunstancias que no caben en el esquema (sin cuenta bancaria, víctima de violencia, persona mayor que vive sola). Se reinyecta siempre.
- El MCP devuelve campos recortados.

### Personas vulnerables y crisis

- **Detector en la entrada del usuario**, antes del LLM. Usa reglas y palabras clave en catalán y castellano: violencia, suicidio, desahucio, emergencia médica, menores en riesgo. Un clasificador ligero (`MrBERT-ca`) solo si da tiempo.
- Si salta, el agente da el teléfono correspondiente y deriva de inmediato:
  - 112 para emergencias;
  - 900 900 120 para violencia machista;
  - 024 para conducta suicida.

  Hay que verificar estos números antes de la demo.
- **Derivación inmediata** también en estos casos:
  - el usuario pide hablar con una persona;
  - 3 fallos de ASR seguidos;
  - una entidad inválida dos veces;
  - la consulta está fuera de alcance;
  - el verificador falla dos veces.

### Inyección

Las salidas de herramientas se tratan como datos. Cada fase tiene una lista blanca de herramientas.

### Normativa

- **AI Act, art. 50:** la llamada empieza con «Sóc un assistent automàtic…».
- **RGPD:**
  - La base jurídica es el art. 6.1.e. Se tratan DNI, ingresos y discapacidad, que es dato especial del art. 9.
  - En la demo, identidades ficticias (§15), DNI enmascarados y ningún audio guardado.
  - En producción harían falta una EIPD, Twilio como encargado en la UE y la GPU propia.
- **Ley 10/2025:** siempre hay una persona disponible. No está confirmado que se aplique a la Administración.

## Benchmark

El benchmark tiene tres capas, y el foco está en la A. La base metodológica es τ²-bench, τ-voice y MTVA-Bench.

### Capa A: el LLM como agente, en texto

**Tareas**
- **≥100 tareas parametrizadas desde el primer día.** Se generan con plantillas y las comprobamos a mano por muestreo (30), no una a una. Repartición:
  - 40 de dev para iterar los prompts y elegir el modelo base. Con 40 el IC baja a unos ±15 pp; con 20 sería casi azar.
  - 60 de test congeladas.
- **Test disjunto por construcción.** Las combinaciones de trámite × situación × persona del test no aparecen ni en dev ni en el SFT. El generador del SFT trabaja con otra lista de combinaciones, así que **no hace falta deduplicar contra el test**.
- **Custodia del test.** Se guarda cifrado fuera del repo, con el hash en git, y no se abre hasta la pasada final.
- **Regla de elección del modelo base**, escrita antes de mirar dev: el mejor pass^1. Si un Salamandra-fc queda dentro del IC del mejor, gana Salamandra.
- **Categorías.** Para el mapa de calor hay 3: camino feliz, información incompleta o errónea, y política (fuera de alcance, idioma, inyección, crisis). Con 60 tareas de test salen unas 20 por celda.

**Puntuación**
- Estado final de la BD simulada, comprobado de forma determinista.
- Acciones prohibidas.
- Verificador de afirmaciones.
- Auditoría manual.
- Juez LLM solo para aserciones del tipo «debe informar de X», con poco peso.

**Simulador**

Subagentes de T3 con un modelo barato, **siempre el mismo para todos**: `gemini-3.8-flash` en Gemini multicuenta. No hay segundo simulador. La tasa de error del simulador se estima leyendo 20 conversaciones.

**Comerciales**

Se lanzan como subagentes de T3, dentro de su harness y con el MCP conectado:
- `gpt-6.2-sol` medium, con Codex multicuenta.
- `claude-haiku-5-5` high, con Claude multicuenta.

Condiciones:
- system prompt de agente del 012;
- directorio vacío, sin acceso a `bench/`;
- solo las herramientas del MCP más `parlar_amb_ciutada`;
- comprobación de los logs.

Se reportan como **techo de calidad, con otro protocolo** y sin latencia.

**Abiertos**

Se sirven con vLLM en MN5 por lotes, con el parser de cada modelo y `strict`:
- **Principales:**
  - `BSC-LT/salamandra-7b-fc-2607`. Antes hay que revisar su plantilla y su parser, porque la ficha no los documenta.
  - `Qwen/Qwen3.5-9B`, sin razonamiento.
  - `BSC-LT/ALIA-40b-fc-2606` en fp8, como techo abierto y profesor candidato.
- **Si sobra tiempo:**
  - `google/gemma-4-E4B-it`.
  - `LiquidAI/LFM3-1.7B`.

**Fuera:** la rama de traducción automática y `salamandra-7b-instruct-2606`, que no hace function calling.

**Ablación**

Es la figura de la historia: prompt solo → + orquestador (estado, herramientas por fase, confirmación) → + verificador → + LoRA, sobre el mismo test.

**Métricas**
- pass^1 y pass^4.
- Exactitud de argumentos.
- Herramientas inventadas o prohibidas.
- Afirmaciones sin respaldo (verificador y auditoría por separado).
- Pregunta o inventa cuando falta información.
- Escrituras sin confirmar (objetivo: 0).
- Derivación correcta, con precisión y recall, incluidas las crisis.
- Fidelidad al idioma.
- Aviso de IA.
- Fuga de datos personales.
- Inyecciones.
- TTFT medido en la propia capa A.
- Coste en € por llamada.

**Estadística**

IC del 95 % por bootstrap sobre tareas, más la diferencia pareada. Con 60 tareas de test el IC es de unos ±12 pp, y no afirmamos diferencias menores.

### Capa B: ASR, sin grabar a nadie

- **WER absoluto con conjuntos públicos grabados por personas:**
  - [CV Catalan Accents](https://huggingface.co/datasets/projecte-aina/commonvoice_benchmark_catalan_accents)
  - [ParlamentParla](https://huggingface.co/datasets/projecte-aina/parlament_parla) `other_test`
  - [CAESAR-TV3](https://huggingface.co/datasets/BSC-LT/CAESAR-TV3) (castellano y detección de idioma)
- **Comprobar hoy las particiones de entrenamiento de cada Whisper.** El `3catparla` y el `3370h` probablemente vieron 3Cat/TV3, ParlamentParla o Common Voice. Cualquier test solapado se reporta como contaminado o se descarta, y el resultado se presenta como cota optimista.
- **Frases de trámites sintetizadas** con Matxa multiaccent (8 voces en 4 dialectos) y Phonon, solo para la exactitud de entidades y el orden entre modelos, no para el WER absoluto. Se publica que el TTS da unos 10 pp menos de WER que el habla real.
- **Canales:** 16 kHz frente a G.711 μ-law a 8 kHz. Nada más.
- **Normalizador catalán propio:** números, `l·l` y apóstrofos.
- **Modelos:**
  - `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h`
  - `projecte-aina/faster-whisper-large-v3-ca-3catparla`
  - `projecte-aina/stt_ca-es_conformer_transducer_large`
- **Métricas:** WER, CER, entidades, detección de idioma y latencia.

### Capa C: de extremo a extremo por voz

- **Texto frente a voz.** 20 tareas del test pasan por TTS → μ-law → ASR → agente, y se compara su pass^1 con el de la capa A.
- **Latencia medida desde fuera:** p50/p95 por etapa, con los turnos con herramienta aparte. También la tasa de barge-in.
- **Carga:** llamadas simultáneas por GPU en H100 y en L4.
- **Pareto:** solo con métricas del mismo protocolo, el pass^1 por voz (capa C) frente a la latencia p95 por voz (capa C). No se mezclan capas.
- **Llamadas de ensayo:** solo el equipo, con consentimiento.

## Post-training

1. **Hasta el 1/12: prompting y decodificación restringida.** El parser de vLLM con `strict` solo en la llamada, más el orquestador. La capa A mide los modelos sin entrenar.
2. **Compuerta del 3/12.** El SFT con LoRA solo se hace si se cumplen las dos condiciones:
   - el profesor supera al alumno en **≥10 pp en dev**;
   - hay un hueco claro: argumentos, preguntar lo que falta o mantener el idioma.
3. **SFT con LoRA, preferentemente sobre `salamandra-7b-fc-2607`.**
   - **Profesor:** el mejor en dev. Si es ALIA-40b-fc, que razona, se generan sus trayectorias **sin razonamiento**, o se comprueba en dev que la versión sin razonamiento no pierde calidad, para no crear un salto de cómputo que el alumno no puede imitar.
   - **Datos:** **300–600 trayectorias de alta precisión**, no 3.000 brutas. Se filtran por:
     - estado final correcto;
     - verificador limpio;
     - read-back de las entidades;
     - confirmación antes de escribir;
     - frases cortas y habladas, sin markdown;
     - idioma correcto.

     Al menos el 30 % son casos de preguntar, rechazar o derivar. Para no sobreajustar al simulador del benchmark, se generan con otras plantillas de persona.
   - **Herramientas:** TRL + PEFT con las wheels preinstaladas y `HF_HUB_OFFLINE=1`.
   - **Coste:** la generación con el 40B más los rechazos se lleva la mayor parte. Hay que medir el rendimiento de generación en una prueba pequeña antes de comprometerse. El tope total en MN5 lo fija Nico.
   - **Qué se publica:** la diferencia pareada en test y el paso de la ablación.
4. **Sin RL.** Ni DPO ni GRPO: en este plazo y con este IC no daría una mejora demostrable.

## Consola del operador (web)

Se **construye en las 24 h**. Antes del hack solo se deja listo el bus de eventos que emite el agente.

Una sola pantalla en directo:
- la transcripción de los dos lados;
- la línea de tiempo de herramientas;
- el estado del expediente y `context_usuari`;
- los avisos: DNI inválido, correcciones, fuera de alcance, idioma, verificador, guard, crisis;
- el botón **«derivar a humano»**.

Los DNI se muestran enmascarados.

## Demo en directo

- El audio de sala sale de la consola, no del altavoz del móvil.
- La consola va por tethering. Hay que probar la cobertura en el COAC.
- La GPU está caliente, con una llamada de calentamiento antes de salir.
- Plan B:
  - un segundo número que apunta al respaldo L4;
  - un vídeo grabado, con la regla de cambiar a los 20 s.
- Guion de 6 turnos como máximo, con una identidad ficticia y un caso difícil visible, por ejemplo un DNI corregido.
- 5 llamadas de mentores sin grabar, como prueba de usabilidad.

## Pitch (5 min, formato MAPS)

Deck web en Next.js, como `~/src/respirahackathon2026/web/components/deck`: diapositivas en vivo por partes, cronómetro, la app abierta en mitad del pitch y un anexo de respuestas al jurado.

| Parte | Tiempo | Contenido |
|---|---|---|
| Problema | 0:40 | 012: 2,32 M de llamadas, +14 %, 350 agentes, la RGC en cabeza |
| Idea y arquitectura | 0:30 | Una diapositiva |
| **Demo** | 1:45 | Llamada desde el móvil con la consola al lado |
| Benchmark | 1:00 | **Una figura:** la ablación (prompt → orquestador → verificador → LoRA), con IC, con Salamandra frente a Qwen y la línea del techo comercial |
| Despliegue, logros e inconvenientes | 0:45 | € por llamada, llamadas por GPU en L4, qué está simulado y qué falta para integrarlo (§9.2) |
| Cierre | 0:20 | |

**Anexo:**
- Qué traíamos y qué se ha hecho allí.
- Generación de datos.
- Higiene del test.
- Pareto de voz.
- Mapa de calor.
- ASR a 16 y 8 kHz, y contaminación.
- Texto frente a voz.
- Salvaguardas y crisis.
- Normativa.
- Licencias (Phonon y Matxa multiaccent son NC).
- MN5.
- Uso de IA.
- Adaptador municipal.

**Participación femenina:** es un criterio de evaluación. La composición del equipo está pendiente de Nico.

## Repo

| Ruta | Contenido |
|---|---|
| `mcp/` | Servidor de trámites en TypeScript, con el patrón de reforma-digital |
| `bench/` | Python: capas A, B y C. El test congelado queda fuera del repo |
| `agent/` | Pipecat, orquestador, verificador y detector de crisis |
| `web/` | Next.js: deck. La consola se hace en el hack |
| `docs/cifras.md` | Fuente única de las cifras |

Cada bloque va en su propia rama y worktree. Nada de push ni merge sin autorización de Nico.

## Calendario

> Sustituido por [plan-trabajo.md](plan-trabajo.md) (26/11), que parte del MCP de Àlex.

| Fecha | Hito |
|---|---|
| **25–26/11** | Nico: número de Twilio (KYC) y cuenta de pago. Arranca el MCP ([mcp.md](mcp.md)). Comprobar las particiones de entrenamiento de los Whisper |
| 28/11 | Llamada mínima: Twilio → Pipecat → eco → Matxa. MCP de lectura con RGC, família nombrosa y cita. Generador de ≥100 tareas y muestreo de 30 a mano. Test cifrado |
| 01/12 | **Cierre de la inscripción a las 12:00.** Capa A sin entrenar (3 abiertos y 2 comerciales) |
| 03/12 | **Compuerta del SFT.** Pipeline de voz de extremo a extremo con orquestador, verificador y detector de crisis |
| 05/12 | Capa B. Capa C (texto frente a voz, latencia y carga). Si pasa la compuerta, trayectorias del SFT generadas |
| 08/12 | LoRA y nueva medición. Ablación completa |
| 10/12 | Deck, vídeo de respaldo y ensayo con cronómetro |
| 11–12/12 | Aina Hack: consola, adaptación al reto, discapacidad, AOC y pitch |

El 6 y el 8/12 son festivos: es mejor contar con menos gente esos días.

## Qué recortar si vamos tarde

En este orden:
1. Gemma y LFM.
2. LoRA. La ablación se queda en prompt, orquestador y verificador.
3. Carga en L4. Se estima en vez de medirla.
4. Capa B reducida a 2 ASR.
5. Las 20 tareas por voz de la capa C.

## Pendiente de Nico

- **Hoy:** cuenta de pago en Twilio y número español.
- Inscribir al equipo antes del 1/12 a las 12:00, teniendo en cuenta el criterio de participación femenina.
- Fijar el tope de H100-h en MN5. La cuenta es la misma que la del proyecto TTS.

## Sin confirmar

- Los retos definitivos.
- La latencia de los Whisper de Aina en H100.
- Cómo transcribe el castellano el Whisper-ca.
- La calidad en catalán de Qwen3.5.
- El parser de `salamandra-7b-fc-2607`.
- Que en la L4 de respaldo quepa el LLM con Whisper.
- Que TRL funcione sin red en MN5.
- El rendimiento de generación del 40B.
- Los teléfonos de crisis.
- Las fechas del Digital Omnibus.
- Si la Ley 10/2025 se aplica a la Administración.
- La cifra de 100.000 quejas.
- Muchas cifras de papers de 2026, que salen de sus resúmenes.
