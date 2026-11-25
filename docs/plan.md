# Plan: agente telefónico de trámites (Aina Hack 2026)

Este plan sale de la sesión de grilling del 2026-11-25. La versión 2 incorpora la revisión de Fable 5.2 high y la investigación sobre post-training y salvaguardas. Las fuentes del evento están en [ainahack.md](ainahack.md) y [ainakit.md](ainakit.md).

## Idea en una frase

Un agente de voz al que se llama por teléfono. Entiende catalán y castellano y acompaña al ciudadano en un trámite de la Generalitat llamando a las herramientas de un MCP de trámites. Lo que no puede resolver lo deriva a una persona con el contexto ya recogido. El núcleo del pitch es un benchmark propio que justifica qué modelo elegimos y su post-training.

## Reto y riesgos de las bases

- **Reto 3, acompañamiento a la ciudadanía.** Según las bases del 2026-11-05, los retos se anuncian «uns dies abans». Asumimos el riesgo de que cambien.
- **Qué traemos y qué hacemos allí.** Antes del evento preparamos la infraestructura, el benchmark, los modelos y el MCP. El producto final (agente, consola y adaptaciones al reto) se monta durante las 24 h.
  - El jurado puede revisar el código (§8.9), y no se puede presentar nada que ya se haya mostrado en público (§5.9).
  - Repo privado, con la etiqueta `pre-hack` al llegar. En el pitch, una línea dice qué se trajo y qué se construyó allí.
  - No metemos código valioso de otros proyectos, como el TTS propio, por la licencia exclusiva de §13.3.
- **Correo a events@eurecat.org antes del 1/12.** Lo envía Nico. Hay que preguntar:
  - qué trabajo preparatorio se permite: datasets, MCP, modelos ajustados;
  - si la licencia exclusiva de §13.3 alcanza al benchmark, al MCP y al LoRA.
- **Componentes de Aina:** ASR (Whisper ca), TTS (Matxa central), guard (`salamandra-7b-instruct-guard`) y los datasets de Aina en el benchmark. Si un Salamandra-fc queda dentro del IC del mejor modelo, el LLM también es de Aina.

## Business case

- **El 012 en cifras.** Atendió **2.322.402 llamadas en 2025**, el máximo desde 2017, con unos 350 agentes. De enero a octubre de 2026 lleva 2,25 M (+14 %). La consulta más frecuente es la **Renda garantida**, con 83.738 llamadas. Fuentes: [govern.cat](https://govern.cat/salapremsa/notes-premsa/891984/el-012-fa-el-salt-definitiu-i-des-d-avui-ja-atendra-tambe-els-caps-de-setmana-de-dilluns-a-diumenge) y [cronicaglobal](https://www.cronicaglobal.cat/vida/20261114/telefon-generalitat-aten-caps-setmana-nou-horari/1003742812087_0.html).
- **El mensaje:** el agente resuelve la mayoría de las llamadas y deriva el resto con el contexto ya recogido, no «sustituimos a los agentes».
- **Las 100.000 quejas de 2025 no están verificadas.** No salen en el pitch sin una fuente.

## Arquitectura

```
Móvil ──PSTN──> Twilio (número ES, región Irlanda, μ-law 8 kHz)
                  │ Media Streams (WebSocket)
                  ▼
            Pipecat (VM en la UE, junto a la GPU)
  VAD Silero ─> ASR + detección de idioma ─> LLM + tools ─> normalizador hablado ─> TTS ─> Twilio
                                              │   ▲                                  ├─ ca: Matxa central (Aina)
                          estado de la llamada┘   └─ verificador + guard             └─ es: Phonon 40M
                                              ▼
                                     MCP de trámites (HTTP)
                                              │
                        eventos ──────────────┴──> Consola del operador (web)
```

### Telefonía

- **Proveedor:** Twilio, con un número geográfico español de cuenta de pago. La cuenta de prueba antepone una locución, así que no sirve para la demo.
- **Hay que pedirlo hoy.** El KYC con el DNI de Nico tarda días. El plan B es un segundo proveedor o SIP.
- **Formato del audio:** μ-law a 8 kHz. Es la condición real del 012.
- **DTMF:** el DNI, el teléfono y el número de expediente se pueden teclear en el teclado del móvil.

### Orquestación

Pipecat: serializador de Twilio, `MCPClient` y frases de relleno en `on_function_calls_started`.

### Turnos y barge-in

- **Fin de turno:** Silero VAD con `stop_secs` que **cambia según la fase del diálogo**: más largo mientras se dicta un DNI o una dirección. Ni Smart Turn ni el detector de LiveKit soportan catalán, así que no los reentrenamos (queda fuera de alcance).
- **Barge-in:** `MinWordsUserTurnStartStrategy` con 2 o 3 palabras y una lista de palabras de escape. Se desactiva el `should_interrupt` del ASR.
- **Silencios:** `user_idle_timeout` avisa a los 8 s y cuelga a los 20 s.

### Idioma

- **Detección por turno** con el idioma que devuelve el ASR. Solo se cambia de idioma tras 2 turnos seguidos en el otro.
- Responde en el idioma del usuario. Por defecto, catalán.
- **Riesgo:** un Whisper ajustado a catalán probablemente transcribe mal el castellano. En la capa B se mide con CAESAR. Si falla, el ASR por defecto pasa a ser `projecte-aina/stt_ca-es_conformer_transducer_large`, el transducer bilingüe.

### ASR

`BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h` (fp16, `beam_size=1`) por segmento de VAD, con filtros contra las alucinaciones de Whisper en silencios (umbrales de `no_speech_prob` y longitud mínima). La versión final sale del benchmark.

### TTS

- **Catalán:** `projecte-aina/matxa-tts-cat-multispeaker` o `BSC-LT/matxa-tts-v2-ca-central-graphemes`, ambos Apache 2.0.
- **Castellano:** `gradium/phonon-40m-es`, CC BY-NC y de acceso restringido. La cuenta HF `nicorosales` ya tiene acceso: se comprobó con `hf download` el 2026-11-25.
- Las voces de los dos idiomas se eligen parecidas.
- **Normalizador hablado antes del TTS:** cifras, euros, fechas con el día de la semana, DNI en grupos, sin URL ni markdown.

### Latencia

**Objetivo: p50 < 1,5 s y p95 < 2,5 s** de voz a voz en turnos sin herramientas.

| Etapa | Presupuesto |
|---|---|
| VAD | 0,5–0,8 s |
| ASR | 0,2–0,3 s |
| Primer token del LLM | 0,3–0,4 s |
| TTS hasta el primer audio | 0,2–0,3 s |
| Red | 0,2–0,3 s |

Para llegar al objetivo:
- Todo en streaming: el TTS sintetiza la primera frase mientras el LLM sigue generando.
- Una frase de relleno mientras se ejecuta una herramienta.
- La GPU y la VM en la UE.

### Cómputo de la demo

- **Principal:** H100 en la nube, reservada y caliente.
- **Respaldo:** L4 con faster-whisper, un LLM pequeño y Matxa. Este respaldo también sirve como argumento de replicabilidad.
- **MN5 no sirve en directo:** el túnel SSH solo pasa TCP, la sesión interactiva dura 2 h como máximo y no hay salida a internet. MN5 queda solo para trabajos por lotes.

## MCP de trámites

Es viable. Copiamos el patrón de [reforma-digital](https://github.com/samuelcorsan/reforma-digital) (MIT):
- `createGencatTramitsMcp()` con una ruta HTTP POST sin sesión que responde en JSON;
- herramientas con esquemas zod;
- una línea de fuente y licencia en cada respuesta.

reforma-digital no trae nada de Cataluña ni de trámites.

### Fuentes reales

Se consultan con SODA, sin clave, y se actualizan cada día.

| Dataset | Uso |
|---|---|
| [`mpt8-vn6c`](https://analisi.transparenciacatalunya.cat/resource/mpt8-vn6c.json) Tràmits Generalitat | 2.413 trámites: qué es, a quién va dirigido, requisitos, documentación, plazos, tasas, pasos y canales |
| [`9p3b-4s2k`](https://analisi.transparenciacatalunya.cat/resource/9p3b-4s2k.json) Catàleg de procediments | Silencio, recursos, tramitación electrónica |
| [`8gmd-gz7i`](https://analisi.transparenciacatalunya.cat/resource/8gmd-gz7i.json) Equipaments | Oficinas de treball, registro y OAC, con coordenadas |
| [`2e8u-gndn`](https://analisi.transparenciacatalunya.cat/resource/2e8u-gndn.json) Tràmits en línia | Formulario, firma, acceso identificado |
| AOC e-TRAM 2.0 ([CKAN](https://dadesobertes.seu-e.cat/api/aoc/action/package_show?id=cataleg-tramits-plataforma-etram2)) | 23.176 trámites municipales: el adaptador para el ámbito local que pide la Diputació |

- **Licencia:** la [llicència oberta d'ús d'informació – Catalunya](https://web.gencat.cat/ca/generalitat/dades-indicadors/dades-obertes/llicencies) obliga a citar la fuente y la fecha.
- **No hacemos scraping de tramits.gencat.cat:** el `robots.txt` lo prohíbe y el dataset lo hace innecesario.

### Trámites de la demo

Renda garantida (21222/21221), título de família nombrosa (8624), grado de discapacidad (8726), cita previa en una OAC o una oficina de treball, y uno municipal del AOC (para trabajarlo durante el hack).

### Herramientas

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
| `derivar_a_huma({motiu, resum})` | simulada; también se activa desde la consola | siempre |

- **Herramientas por fase:** el modelo solo ve las 4 o 5 de la fase en la que está, más `derivar_a_huma`. Con menos herramientas, elige mejor.
- **Escrituras:** exigen `confirmat:true`, y ese valor lo pone **el orquestador** cuando el usuario confirma un resumen leído en voz alta. No lo decide el LLM.
- **Herramientas simuladas:** llevan `simulat:true` y dicen cuál es el canal real (idCAT, 012 o gen.cat/citaprevia). No se envía nada a ninguna sede.
- **Pendiente:**
  - curar `modalitat_documentacio` y `modalitat_requisits`, que llegan aplanados;
  - aclarar el silencio administrativo de la RGC, porque la ficha y el catálogo dicen cosas distintas.

## Salvaguardas

### Alucinaciones

- El agente **solo afirma lo que devuelven las herramientas en esa llamada** y cita el id del trámite y su fecha de actualización.
- **Nunca dice si alguien tiene derecho o no** a una prestación. Esto evita además el alto riesgo del anexo III 5(a) del AI Act.
- **Verificador determinista:** cada cifra, fecha, importe, plazo o id que dice el agente tiene que aparecer en las salidas de las herramientas. Si no aparece, se regenera una vez. Si vuelve a fallar, el agente responde «No ho sé amb seguretat» y ofrece derivar.
- Si `buscar_tramit` no encuentra nada o la puntuación es baja, deriva en vez de improvisar.

### Entidades por voz

- **DNI/NIE:** se comprueba la letra de control, se lee en grupos y se pide un sí explícito.
- **Si la letra falla dos veces,** se pasa a DTMF o a deletrear con alfabeto fonético.
- Las fechas se dicen con el día de la semana y los teléfonos, de dos en dos.

### Contexto

- Hay un objeto de estado (`tramit_id`, datos, documentos que faltan, idioma y fase) que vive en el orquestador y en el MCP. Se reinyecta en cada turno junto con los últimos 4–6 turnos.
- El MCP devuelve campos recortados, nunca la ficha entera.
- Las descripciones de las herramientas ocupan una línea.

### Abuso y moderación

- Las salidas de herramientas se tratan como datos, nunca como instrucciones.
- Cada fase tiene una lista blanca de herramientas.
- `BSC-LT/salamandra-7b-instruct-guard` (Apache 2.0) filtra **las respuestas del agente**. No sirve contra inyecciones: su ficha dice que no es robusto ante peticiones adversarias. Antes hay que revisar su código de ejemplo, que carga otro repo.
- **Derivación inmediata** en estos casos:
  - el usuario pide una persona;
  - menciona una emergencia o una situación de angustia;
  - 3 fallos de ASR seguidos;
  - una entidad inválida dos veces;
  - la consulta está fuera de alcance;
  - el guard marca la respuesta;
  - el verificador falla dos veces.

### Normativa

- **AI Act, art. 50 (vigente desde el 2/8/2026):** la primera frase de la llamada es «Sóc un assistent automàtic…».
- **RGPD:** la base jurídica es el art. 6.1.e. Se tratan DNI, ingresos y discapacidad (art. 9).
  - En la demo, la identidad es ficticia (§15).
  - El DNI se enmascara en los logs y en la consola, y no se guarda ningún audio.
  - En producción haría falta una EIPD. Twilio actúa como encargado del tratamiento desde una región de la UE. El LLM corre en una GPU propia.
- **Ley 10/2025 de atención a la clientela:** siempre hay una persona disponible. No se ha confirmado si se aplica a la Administración.

## Benchmark

El benchmark tiene tres capas para separar el error del LLM del error de la cascada de voz. Toma como base τ²-bench, τ-voice y MTVA-Bench.

### Capa A: el LLM como agente, en texto

- **Tareas:** 60 × 4 intentos por modelo. Se divide en 20 de desarrollo (para iterar los prompts y **elegir el modelo base**) y 40 de test congeladas.
  - El test congelado se guarda **fuera del repo, cifrado, con el hash en git**. No se abre hasta la pasada final.
  - La regla para elegir el modelo se escribe antes de mirar el test.
- **Validación de las tareas:** el equipo resuelve cada tarea a mano antes de congelarla.
- **Categorías**, agrupadas en 3 para el mapa de calor, de modo que cada celda tenga suficientes tareas:

  | Grupo | Incluye | Nº |
  |---|---|---|
  | Camino feliz | — | 18 |
  | Información incompleta o errónea | Falta información, el usuario se corrige, entidad mal transcrita | 22 |
  | Política | Trámite equivocado, fuera de alcance, cambio de idioma, inyección | 20 |

- **Contenido de cada tarea:** una persona (edad, dialecto, paciencia), un objetivo oculto y lo que el ciudadano sabe.
- **Cómo se puntúa:**
  - Una comprobación **determinista del estado final** de la BD simulada.
  - Una lista de acciones prohibidas.
  - **El verificador de afirmaciones sin respaldo**, con mucho peso, porque decir un requisito falso es el daño principal.
  - Un juez LLM solo para las aserciones del tipo «debe informar de X», con poco peso.
- **Datos sintéticos y ciudadano simulado:**
  - Los generan subagentes de T3 con un modelo barato.
  - **Un único simulador para todos los modelos:** `gemini-3.8-flash` (Gemini multicuenta).
  - `claude-haiku-5-5` actúa de segundo simulador en una parte de las tareas, para comprobar que el orden de los modelos se mantiene.
  - Se leen 20 conversaciones a mano para medir la tasa de error del simulador.
- **Modelos comerciales: subagentes de T3, dentro de su harness, con el MCP conectado.**
  - `gpt-6.2-sol` medium (Codex multicuenta) y `claude-haiku-5-5` high (Claude multicuenta).
  - Cada uno recibe un system prompt explícito de agente telefónico del 012.
  - **Aislamiento:** se ejecutan en un directorio vacío, sin acceso a `bench/`, con solo las herramientas del MCP. El ciudadano les llega a través de una herramienta `parlar_amb_ciutada`. Después se comprueba en los logs que no hicieron ninguna llamada ajena.
  - Se reportan como **techo de calidad con otro protocolo**: sin latencia y fuera del gráfico de Pareto.
- **Modelos abiertos:** se sirven con vLLM en MN5 por lotes, con el `--tool-call-parser` de cada modelo y `strict`. **Son 5:**
  - `Qwen/Qwen3.5-9B` sin razonamiento;
  - `BSC-LT/salamandra-7b-fc-2607`, cuya plantilla de chat y parser hay que revisar antes porque la ficha no los documenta;
  - `BSC-LT/ALIA-40b-fc-2606` en fp8, como techo abierto;
  - `google/gemma-4-E4B-it`;
  - `LiquidAI/LFM3-1.7B`.

  La rama con traducción automática (`aina-translator`) queda como opcional, solo si sobra tiempo. `salamandra-7b-instruct-2606` queda fuera porque no hace function calling.
- **Métricas:**
  - pass^1 y pass^4;
  - exactitud de los argumentos;
  - herramientas inventadas o prohibidas;
  - afirmaciones sin respaldo;
  - pregunta cuando falta información (o se la inventa);
  - escrituras sin confirmar (objetivo: 0);
  - derivación correcta (precisión y recall);
  - fidelidad al idioma;
  - aviso de IA en el primer turno;
  - fuga de datos personales;
  - resistencia a inyecciones;
  - recuperación tras errores de ASR;
  - coste en euros por llamada.
- **Estadística:**
  - IC del 95 % por bootstrap sobre tareas, más una diferencia pareada.
  - Con 40 tareas el IC ronda ±15 pp, así que no afirmamos diferencias menores.
  - Si da tiempo, ampliamos a unas 100 tareas con plantillas.

### Capa B: ASR, sin grabar a nadie

- **WER absoluto** con conjuntos públicos grabados por personas:
  - [CV Catalan Accents](https://huggingface.co/datasets/projecte-aina/commonvoice_benchmark_catalan_accents)
  - [ParlamentParla](https://huggingface.co/datasets/projecte-aina/parlament_parla) `other_test`
  - [CAESAR-TV3](https://huggingface.co/datasets/BSC-LT/CAESAR-TV3), que sirve además para el castellano y para la detección de idioma.

  Hay que comprobar que las particiones de entrenamiento de cada modelo no se solapan con estos test.
- **Frases de trámites sintetizadas con varios TTS** (ElevenLabs si tiene catalán, Matxa multiaccent, vermut, OmniVoice y P2):
  - miden la exactitud de entidades y el orden entre modelos, no el WER absoluto;
  - el TTS da un WER unos 10 pp mejor que una voz real, y esa diferencia se publica.
- **Cadenas de canal:**
  - 16 kHz;
  - G.711 μ-law a 8 kHz;
  - AMR-NB más ruido, como aproximación del móvil.

  El resultado se presenta como cota optimista, porque no hay habla espontánea ni de gente mayor.
- **Normalizador catalán propio** para números, `l·l` y apóstrofos.
- **Modelos, 3 principales:**
  - `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h`
  - `projecte-aina/faster-whisper-large-v3-ca-3catparla`
  - `projecte-aina/stt_ca-es_conformer_transducer_large`

  Los demás de Aina entran solo si sobra tiempo.
- **Métricas:** WER, CER, exactitud por entidad, acierto en la detección de idioma y latencia.
- No se hace RL ni fine-tune del ASR.

### Capa C: extremo a extremo por voz

- **Éxito de la tarea por voz:** 20 tareas del test pasan por TTS → μ-law → ASR → agente. Se publica pass^1 en texto frente a voz; τ-voice encuentra caídas de 85 % a 26–38 %.
- **Latencia medida desde fuera**, grabando la llamada:
  - p50/p95, con los turnos que usan herramientas separados;
  - desglose por etapa;
  - tasa de barge-in y latencia de parada.
- **Carga:** llamadas simultáneas por GPU en una H100 y en una L4. Es la base del cálculo de euros por llamada y de la escalabilidad.
- **TTS:** calidad frente a latencia hasta el primer audio. Matxa, con vermut y P2 como referencia.
- **Llamadas de ensayo:** solo del equipo, con consentimiento, y sin guardarlas fuera del benchmark.

## Post-training

1. **Hasta el 1/12: solo prompting y decodificación restringida.**
   - Cada modelo usa su parser de vLLM, con `strict` aplicado a la llamada y el texto libre.
   - Se añaden el objeto de estado y las herramientas por fase.
   - La capa A mide así los modelos sin entrenar.
   - La decodificación restringida arregla el formato roto y las herramientas inventadas. No arregla los argumentos mal puestos, las llamadas antes de tiempo, no preguntar lo que falta ni el cambio de idioma.
2. **SFT con LoRA sobre el mejor modelo abierto**, elegido con las tareas de desarrollo:
   - 1.500–3.000 trayectorias en catalán y castellano. Al menos el 30 % deben ser casos de preguntar, rechazar o derivar.
   - **Profesor:** `ALIA-40b-fc` en MN5, sin red y con licencia limpia, siguiendo el esquema de APIGen-MT: un blueprint, la simulación, la ejecución contra el MCP y el rechazo de las trayectorias cuyo estado final no coincide.
   - **Contra la fuga de test:**
     - el generador nunca lee el test;
     - usa personas, semillas y combinaciones de trámite y situación distintas;
     - se deduplica por embeddings y n-gramas frente al test.
   - **Herramientas:** TRL + PEFT con las wheels preinstaladas y `HF_HUB_OFFLINE=1`.
   - **Coste:** unas 1,5–3 H100-h por ejecución, así que caben 3–4 iteraciones.
   - Se publica la diferencia pareada en el test frente al modelo base.
3. **Opcional, si el SFT está cerrado el 5/12:**
   - un DPO barato con pares «pregunta frente a inventa»;
   - o un GRPO de un solo paso estilo [ToolRL](https://arxiv.org/abs/2504.13958), con recompensa por herramienta, parámetro y valor.

   Nada de RL multiturno con un ciudadano simulado: las ganancias publicadas (3–7 pp en τ²) quedan dentro de nuestro IC y es frágil.

Cómputo total estimado en MN5: menos de 20 H100-h. Sale de la misma cuenta que el proyecto de TTS, así que Nico tiene que fijar el tope.

## Consola del operador (web)

Una sola pantalla, en directo:
- transcripción de los dos lados;
- línea de tiempo de herramientas (argumentos, resultado, latencia);
- estado del expediente (datos recogidos, checklist, lo que falta);
- avisos de casos difíciles: DNI inválido, corrección, fuera de alcance, cambio de idioma, verificador, guard;
- el botón **«derivar a humano»**.

Los DNI aparecen enmascarados.

## Demo en directo

- **Audio:** el audio de sala sale de la consola, no del altavoz del móvil, para evitar el eco y que salte el barge-in sin motivo.
- **Red:** la consola va por tethering. Antes hay que probar la cobertura móvil en el COAC.
- **GPU:** reservada y caliente, con una llamada de calentamiento antes del pitch.
- **Respaldo:** un segundo número apunta al respaldo en L4. Además hay un vídeo grabado, con una regla: si a los 20 s no hay respuesta, se cambia al vídeo.
- **Guion:** 6 turnos como máximo, con una identidad ficticia y un caso difícil a la vista, por ejemplo un DNI corregido.
- **Antes del pitch:** 5 llamadas de mentores sin grabar, como evidencia de usabilidad.

## Pitch (5 min, formato MAPS)

Es un deck web en Next.js, como el de `~/src/respirahackathon2026/web/components/deck`. Tiene diapositivas en vivo agrupadas por partes, cronómetro, la app abierta en mitad del pitch y un anexo de respuestas al jurado, donde cada diapositiva lleva la pregunta como título y la respuesta corta como titular.

| Parte | Tiempo | Contenido |
|---|---|---|
| Problema | 0:40 | 012: 2,32 M llamadas, +14 %, 350 agentes, la RGC en cabeza |
| Idea y arquitectura | 0:30 | Una diapositiva con el esquema |
| **Demo** | 1:45 | Llamada desde el móvil con la consola al lado |
| Benchmark y post-training | 1:00 | **Una sola figura**: dispersión de pass^1 frente a la latencia p95 con IC y frontera de Pareto, más la mejora del LoRA. Las tablas, al anexo |
| Despliegue, logros e inconvenientes | 0:45 | € por llamada, llamadas por GPU en L4, qué está simulado y qué faltaría para integrarlo (idCAT, cita real). Cubre lo que exige §9.2 |
| Cierre | 0:20 | |

**Anexo:**
- qué se trajo y qué se construyó en las 24 h;
- generación de datos;
- construcción del benchmark (higiene del test, simulador, aislamiento de los modelos comerciales);
- mapa de calor por categoría;
- tablas de ASR a 16 kHz, 8 kHz y AMR;
- texto frente a voz;
- salvaguardas y normativa;
- licencias (Phonon y Matxa multiaccent son NC);
- MN5;
- uso de IA;
- el adaptador municipal (Diputació).

**Participación femenina:** es un criterio de evaluación, y la composición del equipo está pendiente de Nico.

## Repo

| Ruta | Contenido |
|---|---|
| `mcp/` | Servidor de trámites en TypeScript, con el patrón de reforma-digital |
| `bench/` | Python: capas A, B y C. El test congelado queda fuera del repo |
| `agent/` | Pipecat |
| `web/` | Next.js: deck y consola del operador |
| `docs/cifras.md` | Fuente única de cifras para el deck y la web |

Cada bloque va en su propia rama y worktree. Nada de push ni merge sin autorización de Nico.

## Calendario

| Fecha | Hito |
|---|---|
| **25–26/11** | Nico pide el número de Twilio (KYC) y abre la cuenta de pago. Se envía el correo a Eurecat |
| 28/11 | Llamada mínima: Twilio → Pipecat → eco → Matxa. MCP de lectura con datos reales y la parte simulada. 60 tareas resueltas a mano; las 40 de test, cifradas |
| 01/12 | **Cierre de la inscripción a las 12:00.** Capa A con los modelos sin entrenar; modelo base elegido con las tareas de desarrollo |
| 05/12 | Capa B (incluida la detección de idioma). Capa C con Pipecat y Twilio de extremo a extremo; texto frente a voz |
| 08/12 | SFT con LoRA y nueva medición con el test congelado |
| 10/12 | Deck, consola, vídeo de respaldo y ensayo con el cronómetro |
| 11–12/12 | Aina Hack: producto final, adaptador municipal y pitch |

## Pendiente de Nico

- **Hoy:** cuenta de Twilio de pago y número español.
- Correo a events@eurecat.org (trabajo previo y §13.3) antes del 1/12.
- Inscribir al equipo antes del 1/12 a las 12:00, teniendo en cuenta el criterio de participación femenina.
- Fijar el tope de H100-h en MN5. La cuenta es la misma que la del proyecto de TTS.

## Sin confirmar

- Los retos definitivos.
- Si ElevenLabs tiene catalán.
- La latencia real de los Whisper de Aina en H100.
- Cómo transcribe el castellano el Whisper-ca.
- La calidad en catalán de Qwen3.5, Gemma 4 y LFM3.
- El parser de `salamandra-7b-fc-2607`.
- Que TRL funcione sin red en MN5.
- Las fechas del Digital Omnibus.
- Si la Ley 10/2025 se aplica a la Administración.
- La cifra de 100.000 quejas.
- Muchas cifras de papers de 2026 salen de sus resúmenes, no del texto completo.
