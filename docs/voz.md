# Voz (F3): la llamada en Pipecat

Estado al 27/11: el pipeline funciona de extremo a extremo en local, con un cliente que imita a Twilio. Falta el número real de Twilio, la voz en castellano y la capa C en GPU.

```
teléfono (μ-law 8 kHz) → Silero VAD + Smart Turn → Whisper 3370h → reglas de crisis → VoiceAgent
  (salamandra-7b-fc + LoRA v2, verificador, herramientas de telefon_mcp) → normalizador → OmniVoice → teléfono
```

**Voz (28/11):** OmniVoice con la voz F de OpenSLR 69, la ganadora de la comparativa ([tts.md](tts.md)), en la GPU de
MN5 junto al LLM y Whisper. Matxa, en la CPU de la caja, dice cualquier frase que OmniVoice no pueda decir. Las frases
fijas (saludo, aviso, traspaso, teclado, silencios, crisis…) se sintetizan una vez al arrancar y salen de memoria.

## Piezas (`gencat/voz/`)

| Fichero | Qué hace |
|---|---|
| `pipeline.py` | Servidor FastAPI con `/ws` (Twilio Media Streams), `/twiml` y `/health`. Pipecat se encarga del audio, el VAD, los turnos y las interrupciones. `CallProcessor` atiende una llamada: saludo, crisis, turno del agente, silencios y colgar. |
| `agent.py` | `VoiceAgent`: el mismo bucle que `eval/bench/runner.py`, con el mismo prompt, el mismo saludo, las herramientas por fase, la compuerta de escrituras, la compactación y el verificador. La diferencia es que habla cada frase en cuanto está completa y revisada. |
| `tts.py` | El servicio TTS de Pipecat para cualquier voz: parte el texto en frases, saca de la caché (`PhraseCache`) las que ya tiene y manda el audio en trozos de 200 ms para que se pueda interrumpir. También `RemoteVoice` (el servidor TTS de MN5 por el túnel) y `FallbackVoice` (Matxa si la voz principal falla en una frase). |
| `omnivoice.py` | OmniVoice (k2-fsa, revisión fijada) en fp16, cargado una vez. El prompt de clonación de la voz (`OMNIVOICE_VOICE`: F o M, en `veus/`) se calcula al arrancar. 32 pasos por defecto (`OMNIVOICE_STEPS`), semilla fija y un candado: una síntesis a la vez por GPU, con varias frases por llamada a `generate` si llegan juntas. |
| `frases.py` | Todas las frases que la llamada dice tal cual, en un solo sitio, para presintetizarlas. |
| `veus/` | Los dos clips de referencia (OpenSLR 69, CC BY-SA 4.0) y sus créditos. |
| `matxa.py` | Matxa-TTS v2 (BSC, catalán, 16 voces) en ONNX, por defecto con la voz `elia` (central). La tabla de grafemas está copiada, así que no hace falta clonar Matcha-TTS. Es la voz de respaldo, y la única si no hay `TTS_URL`. |
| `normalitzador.py` | El texto, tal como se lee por teléfono: números, fechas, horas, euros, DNI/NIE, IBAN, teléfonos, 012/016/024/112 y siglas entre paréntesis (que no se leen). |
| `crisi.py` | Reglas de crisis (suicidio, violencia, emergencia): respuesta fija con el teléfono que toca, `derivar_a_huma` con motivo `crisi` y fin de la llamada. |
| `politica.py` | Silencios (8 s, 60 s y 180 s, tras los que cuelga) e idioma: cambia tras dos turnos seguidos en el otro idioma, con detección por palabras funcionales. |
| `itn.py` | Lo que escribe Whisper, de vuelta a cifras («cinc set tres…» → 573…, «mil nou-cents noranta» → 1990, deletreo con guiones, letra del DNI). Va entre el ASR y el agente. |
| `teclat.py` | Teclado (DTMF) para el DNI/NIE, el código postal y el IBAN. La primera vez que el agente los pide o los enumera, la llamada invita a teclearlos y acabar con `#`; el teclado sigue abierto el resto de la llamada. La letra del DNI se calcula (mod 23). Un NIE empieza con `*` y 0/1/2 para X/Y/Z. |
| `interrupcions.py` | El *barge-in*: con Digui hablando, solo un transcrito de `INTERRUPT_MIN_WORDS` palabras (2) corta; el VAD solo (una tos, «mm», ruido de la línea) no. Transcribe la voz que pisa a Digui mientras dura (`early_words`) y sigue lo que la línea ha sonado de verdad (`Heard`) para que el historial guarde solo lo oído. |
| `consola.py` | Lo que la consola ve y oye de todas las llamadas: eventos enmascarados (DNI/NIE como `****5678Z`, IBAN), avisos, trámite en curso, el estado de cada una para el panel (en curso, necesita una persona, con el operador, resuelta), el audio de los dos lados, la toma por el operador y las rutas `/consola*` (`mount`, compartidas con la demo). |
| `web/linia.js` | El teléfono en el navegador, compartido por `/prova`, `/telefon` y `/consola`: micro → AudioWorklet → 8 kHz → μ-law → `/ws`, reproducción, `clear`, DTMF y tonos. |
| `web/telefon.html` | `/telefon`: la PWA de la demo, una copia de la app Teléfono de iOS 26/27 que llama a Digui. |
| `web/trucades.html` | `/consola`: el panel del operador, «Bon dia, Manel» y una tarjeta por llamada. |
| `web/consola.html` | `/consola?trucada=<id>`: una llamada en directo a 1920×1080 (`?trucada=ultima`: la última que empezó). |
| `web/gencat.css` | Lo común de las dos páginas: tokens de Eixam, cabecera, botones y etiquetas de estado ([design.md](design.md)). |
| `web/prova.html` | Página de prueba `/prova`: un teléfono en el navegador (micro → μ-law a 8 kHz por `/ws`, el mismo protocolo que Twilio, con teclado) y un chat de texto con el mismo agente. Muestra lo que oye, dice y llama el agente. |

**Por qué un bucle propio y no el `OpenAILLMService` + `MCPClient` de Pipecat (plan.md):** el ganador del test es el modelo *con* orquestador y verificador. El servicio de Pipecat no tiene herramientas por fase, ni la compuerta de confirmación, ni la regeneración del verificador. Si se hubiera usado, el teléfono correría otro sistema que el medido. Pipecat se queda con el transporte, el VAD, los turnos y el TTS.

**Lo que cambia respecto al benchmark (para la capa C):**
- Si la primera frase de un turno no pasa el verificador, el modelo la regenera una vez, como en el benchmark. Si ya se ha dicho algo en ese turno, la frase que falla se quita y no se dice (lo mismo que hace `scrub` al final de un turno del benchmark).
- Si el ciudadano interrumpe, se calla el resto de la respuesta, pero las herramientas ya llamadas terminan. El historial guarda solo lo que oyó (ver «Interrupciones»).
- Antes de la primera herramienta de un turno se dice «Un moment, ho consulto».

## Probarlo

```sh
uv sync --extra voz
uv run python -m unittest tests.test_voz tests.test_voz_agent      # sin GPU ni red, < 1 s
uv run python -m eval.voz.e2e_local --out out/e2e                   # unos 2 min en CPU
uv run python -m eval.voz.e2e_local --out out/e2e-crisi --frase "No vull viure, em vull matar."
```

`e2e_local` arranca `telefon_mcp` (real), un LLM con guion (llama a `buscar_tramit` y contesta con el título) y el pipeline. Un cliente hace de Twilio: envía la voz de Matxa (`pere`) en μ-law a 8 kHz y en tramas de 20 ms a ritmo real. Después guarda lo que vuelve, lo transcribe y muestra el registro de la llamada. Comprueba la fontanería, no el modelo.

Resultado el 27/11, en esta caja (CPU, Whisper medium int8):
- **Trámite:** saludo → «Bon dia. Vull demanar l'ajut per als llibres de text del meu fill.» → «Un moment, ho consulto» → `buscar_tramit` real → título del trámite → «Vols que t'expliqui els requisits?». La transcripción de vuelta coincide.
- **Crisis:** respuesta fija con el 112 y el 024, y el servidor cierra la llamada.
- **Latencia en CPU:** unos 8–15 s desde que calla el ciudadano. Casi todo es Whisper en CPU (6–14 s) y Matxa (2–5 s por frase); en GPU se mide en la capa C.

## Probarlo con el modelo de verdad (`/prova`)

![La página de prueba](img/prova.png)

El modelo, Whisper y OmniVoice van en MN5 (1 GPU); el pipeline, el MCP y Matxa (de respaldo), en la caja. Solo por
el tailnet. `/prova`, `/telefon` y `/consola` salen del mismo servidor de voz, así que las tres hablan con OmniVoice.

```sh
# en MN5: el agente (vLLM), Whisper (faster-whisper con haz 1 si están pylib-fw y su modelo) y OmniVoice
# (eval/voz/tts_server.py) en una GPU, hasta que exista $WORK/prova-<job>.stop
ssh marenostrum 'cd /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo && sbatch --qos=acc_training --time=01:30:00 mn5/prova.sbatch'
# en la caja: túnel a los tres puertos, MCP y servidor de voz
sh mn5/prova_tunnel.sh <job> 18001 18002 18003 &
uv run python -m gencat.telefon_mcp --port <mcp> &
LLM_URL=http://127.0.0.1:18001/v1 ASR_URL=http://127.0.0.1:18002 TTS_URL=http://127.0.0.1:18003 \
  MCP_URL=http://127.0.0.1:<mcp> uv run --extra voz python -m gencat.voz.pipeline --port <voz> &
curl -s 127.0.0.1:<voz>/health/tts     # «fixed_ready»: true cuando las frases fijas ya están en memoria
# el micro necesita HTTPS; TCP con TLS terminado (HTTP/1.1): con --https (HTTP/2) el websocket no abrió en el navegador de Nico
tailscale serve --bg --tls-terminated-tcp=<puerto libre> tcp://127.0.0.1:<voz>
```

Se abre `https://<màquina>.<tailnet>.ts.net:<puerto>/prova`, mejor con auriculares.
- Con `TTS=none sbatch mn5/prova.sbatch`, el job no arranca OmniVoice y habla Matxa en la CPU de la caja (1–3 s por frase).
- Sin `TTS_URL`, el pipeline usa Matxa. `TTS_ENGINE=omnivoice` sin `TTS_URL` carga OmniVoice en la GPU local: no
  en la caja.

Para cerrar:
1. `tailscale serve --tls-terminated-tcp=<puerto> off`.
2. Parar los procesos por PID.
3. `touch $WORK/prova-<job>.stop` en MN5, que libera la GPU.

## La demo: `/telefon` y `/consola`

Las dos pantallas salen del mismo servidor de voz y se publican igual que `/prova` (TCP con TLS terminado por el tailnet; el micro necesita HTTPS).

**`/telefon` (el iPhone de Nico).** Se abre en Safari y se añade a la pantalla de inicio («Digui»). En modo standalone es la app Teléfono: teclado, «Trucant…» con un tono, la llamada con cronómetro (Altaveu, FaceTime, Silencia, Més, Finalitza, Teclat), el teclado durante la llamada (manda DTMF por `/ws`, como Twilio), «Trucada finalitzada» y «Trucada fallida» si se cae la línea. Cualquier número llama a Digui; con el campo vacío, Truca recupera el último (el 012).
- Silencia manda silencio por la línea; Altaveu, FaceTime y Més no hacen nada (una web no elige el auricular).
- iOS pinta la barra de estado en blanco (`black-translucent`): sobre el teclado blanco no se ve. Con el iPhone en modo oscuro, o con `?tema=fosc` una vez (se recuerda), el teclado sale en negro y la barra se lee. `?tema=auto` lo deshace.
- Comprobar antes de la demo, en el iPhone: el permiso del micro en standalone, que la pantalla no se apague (Wake Lock) y por dónde sale el audio con `play-and-record`.

**`/consola` (el portátil, a la megafonía): el panel.** Saluda al operador («Bon dia, Manel»; de momento `?nom=`, sin login) y enseña las llamadas en una lista, una fila por llamada, con el estado, el trámite o el tema y la duración: arriba las rojas, en medio las grises y abajo las 6 últimas acabadas. El resto está en el detalle:
- **Gris, «En curs»:** Digui la está atendiendo.
- **Rojo, «Cal atenció», y la primera:** necesita una persona, porque hay una crisis o Digui la deriva. Tiene el botón **Atén la trucada**. Si ya se ha colgado, sale «Penjada · cal revisar» con **Revisa la trucada**, y se queda hasta que alguien la abre.
- **Naranja, «Amb tu»:** el operador la tiene.
- **Verde, «Resolta»:** ha acabado bien (cuelga el ciudadano o el agente, con el resultado). Se queda verde un momento y baja a las acabadas.

Una tarjeta se abre en **`/consola?trucada=<id>`**, la llamada en directo: transcripción de los dos lados, trámite y expediente (estado de la sesión del MCP), avisos (DNI no válido, teclado, verificador, crisis, fuera de ámbito, turnos fusionados, derivación) y el botón **Passa a una persona**. Las **herramientas** (en curso, correcta, error, bloqueada por el orquestador) son de depuración: salen con **Mostra les eines**, y el navegador lo recuerda. Los DNI/NIE e IBAN se enmascaran en el servidor, también en la transcripción y en lo tecleado; el registro en disco (`CALL_LOG_DIR`) los guarda enteros.
- **Activa l'àudio** (un clic, lo exige el navegador) reproduce las dos voces por los altavoces de la sala (`/consola/audio`: un byte de pista y μ-law a 8 kHz) y pide el micro del portátil.
- **Toma de la llamada:** con la consola abierta, si el agente llama a `derivar_a_huma`, Digui dice la frase de traspaso, deja de responder y la llamada espera en rojo hasta que alguien pulsa **Atén la trucada**, en el panel o en la propia llamada. Con **Passa a una persona** la toma es inmediata. Cuando la frase acaba y alguien la ha atendido, el micro del portátil es lo que oye el ciudadano y la consola enseña «En línia amb l'operador». Lo que dice el ciudadano se sigue transcribiendo. Sin consola abierta, la derivación cuelga como antes. Mejor con unos auriculares con micro: con la megafonía, el micro del portátil puede devolver al ciudadano su propia voz.
- **En el deck:** el servidor no manda cabeceras que impidan el iframe. `<iframe src="https://…/consola" allow="autoplay; microphone">` (el panel) o `…/consola?trucada=ultima` (directamente la última llamada).

**Sin GPU ni teléfono (ensayo del pitch o plan C):** `eval/voz/consola_demo.py` sirve el mismo panel y la misma consola, con las rutas y el `Hub` reales (máscaras, avisos, trámite, expediente y estados como en llamadas de verdad), y llamadas guionizadas. Entra una nueva cada 18 s, con 5 a la vez como máximo, y solo una de cada ocho necesita una persona (la derivación y, a la vuelta siguiente, la crisis):
- **`tramit`:** familia numerosa de la búsqueda a la solicitud registrada, con teclado y un DNI mal tecleado, verificador, interrupción, bloqueo del orquestador y una consulta fuera de ámbito. Al final Digui la deriva y se queda en rojo hasta **Atén la trucada**; si nadie la atiende en 2 minutos, el ciudadano cuelga.
- **`cita`, `estat` e `informacio`:** llamadas que Digui resuelve sola. Salen en verde y desaparecen.
- **`crisi`:** respuesta de crisis y cuelgue. Queda en rojo hasta que alguien la revisa.

«Passa a una persona» funciona en cualquier momento. La etiqueta DEMO del panel (se esconde y vuelve con **Ctrl+P**) lanza una llamada al momento, y **Torna a començar** cuelga todas, vacía el panel, pone «Resoltes» a cero y vuelve a empezar la rotación (`POST /demo/reinicia`). Sin audio.

```sh
uv run --extra voz python -m eval.voz.consola_demo --port 8078     # http://127.0.0.1:8078/consola (--speed 2: el doble de rápido; --every, --most)
```

```sh
uv run python -m unittest tests.test_voz_consola                     # máscara, avisos, panel, audio y operador, < 1 s
uv run --extra voz python -m eval.voz.e2e_pantalles --out out/pantalles   # unos 3 min en CPU, Node con Playwright
```

`e2e_pantalles` arranca lo mismo que `e2e_local` (MCP real, LLM con guion, Whisper en CPU) y lleva las dos pantallas con Playwright: un iPhone 16e emulado (390×844, ×3) con un wav de Matxa en catalán como micro falso, y la consola a 1920×1080. Llama al 012, habla, teclea un NIE imposible y un DNI, el operador toma la llamada y cuelga; después, una línea caída. Deja las capturas en `out/pantalles/captures` y cada pantalla del teléfono al lado de su referencia de iOS en `out/pantalles/comparacio`.

## Interrupciones (*barge-in*, 28/11)

Con Digui hablando, el ciudadano lo corta cuando el ASR ha transcrito **al menos 2 palabras** suyas (`INTERRUPT_MIN_WORDS`). El VAD solo no corta: una tos, un «mm» o el ruido de la línea no son un turno. Con Digui callado, el VAD abre el turno al momento, como antes.

- **Digui callado:** la salida de Pipecat manda un `BotStoppedSpeakingFrame` tras cada frase (cada una es su propio contexto de TTS). Si aún viene más respuesta (el agente sigue contestando o hay frases en cola: `CallProcessor.more_coming`), Digui cuenta como callado 0,8 s después, para que el hueco hasta la siguiente frase no deje cortar con el VAD ni con una palabra, y los transcritos parciales siguen durante ese hueco. Si no viene nada más, Digui está callado al momento y una respuesta rápida se atiende sin espera. Si el ciudadano empezó a hablar sobre Digui y sigue cuando Digui se calla, el turno empieza entonces.
- **Respuestas cortas:** un transcrito final de menos de 2 palabras sobre Digui («Sí.», «Vale.») no lo corta, pero tampoco se pierde: se guarda y entra como turno normal cuando Digui se calla, pero no mientras la llamada sigue contestando (sobre el «Un moment, ho consulto» de una herramienta), porque reiniciaría el turno: espera a que Digui acabe esa respuesta. Si el ciudadano sigue hablando y empieza otro turno, la respuesta guardada abre ese turno. Si es solo un sonido («mm», «mhm», «eh», «ehm», «ah»…, lista `NOISE`), se descarta. La consola lo muestra (evento `curta`: `descartada`, `ajornada`, `lliurada`). Una respuesta guardada que entra con el ciudadano ya callado tarda `STT_TTFS` − 0,2 s en cerrar el turno (no hubo fin de voz dentro del turno).

- **Quién decide:** las estrategias de inicio de turno del agregador de usuario (`interrupcions.turn_strategies`): un VAD que solo cuenta con Digui callado y el `MinWordsUserTurnStartStrategy` de Pipecat, que con Digui hablando pide `min_words` palabras (también de transcritos parciales).
- **Las palabras a tiempo:** el Whisper de aquí es segmentado (un transcrito al final de la voz, tarde para cortar). Mientras la voz del ciudadano pisa a Digui, `early_words` transcribe los últimos 5 s de lo dicho cada `INTERRUPT_PARTIAL_S` (0,3 s; la primera vez a los 0,5 s del inicio del VAD) y lo manda como transcrito parcial. Cada vistazo tiene 2 s como máximo (el transcrito final mantiene su propio límite), tras uno lento el siguiente espera 0,3 s enteros, y paran a los 8 s de voz, con el fin de la voz, cuando empieza el turno, cuando Digui se calla o cuando acaba la llamada. Cada tramo de voz nuevo empieza sus vistazos. Con Digui callado no hace nada extra. El corte llega unos 0,3 s + una transcripción después de la segunda palabra: en GPU, ~0,4–0,7 s.
- **El corte:** la interrupción para el TTS, vacía el audio en cola y manda `{"event":"clear","streamSid":…}` por `/ws` (el serializador de Twilio). `linia.js` (`/telefon`, `/prova`) para al momento todo el audio programado (`Player.clear`).
- **El historial:** un procesador detrás de la salida (`heard_processor`) ve qué frases de la respuesta han empezado a sonar en la línea (su primer audio, no su `TTSStartedFrame`, que sale antes, mientras la frase aún se sintetiza). Al cortar, el agente guarda todas esas (la que sonaba, entera) y ninguna de las que seguían en cola, también si el corte cae en un hueco entre frases, y no hace más llamadas al modelo en ese turno; una respuesta de la que no se oyó nada no queda en el historial. Las herramientas ya llamadas terminan. Tras un corte no se ofrece el teclado; si el corte cae durante la invitación al teclado, la invitación sale del historial y se puede volver a ofrecer.
- **Registro y consola:** evento `{"interrupcio": {"dites", "no_dites", "tallada", "parlava"}}` en el JSON de la llamada; en `/consola`, la línea «El ciutadà interromp: Digui calla» y el aviso «El ciutadà interromp».
- `INTERRUPT_MIN_WORDS=1` (o 0) vuelve al comportamiento de Pipecat: cualquier voz corta, sin transcripciones parciales.

## Configuración (variables de entorno)

| Variable | Por defecto | |
|---|---|---|
| `LLM_URL`, `LLM_MODEL` | `http://127.0.0.1:8000/v1`, `salamandra-7b-fc-lora2` | vLLM con `--enable-auto-tool-choice --tool-call-parser hermes` |
| `AGENT_MODE`, `MAX_MODEL_LEN` | `verificador`, `8192` | Igual que en el benchmark |
| `AGENT_PROMPT` | `v1` | System prompt del agente (`eval/bench/prompts.py`). `v2` es el candidato para las peticiones fuera de ámbito; pasa a ser el de por defecto solo si cumple su regla ([benchmark.md](benchmark.md#peticiones-fuera-de-ámbito-2811)) |
| `MCP_URL`, `MCP_FIXTURE` | `http://127.0.0.1:8010`, `buit` | Una sesión de `telefon_mcp` por llamada (`call-<CallSid>`) |
| `STT_MODEL` | `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h` | El ganador de la capa B |
| `STT_DEVICE`, `STT_COMPUTE`, `STT_LANGUAGE` | `auto`, `default`, `ca` | |
| `STT_NO_SPEECH` | `0.8` | Pipecat descarta los segmentos de Whisper con una probabilidad de no-voz igual o superior a este valor. Con su 0,4 se perdían turnos enteros a 8 kHz |
| `STT_BEAM`, `STT_WORKERS` | `1`, `4` | Whisper local: el haz que midió la capa B (Pipecat usa 5) y las transcripciones a la vez entre llamadas ([carga.md](carga.md)) |
| `ASR_URL` | — | Whisper remoto (`eval/voz/asr_server.py`) |
| `STT_TTFS`, `USER_TURN_STOP_TIMEOUT`, `TTS_TIMEOUT` | `1.0`, `5.0`, `8.0` s | Subirlos solo en CPU (`e2e_local` usa 25, 30 y 20) |
| `TTS_URL` | — | El servidor TTS remoto (`eval/voz/tts_server.py`, en MN5 por el túnel) |
| `TTS_ENGINE` | `omnivoice` con `TTS_URL`; si no, `matxa` | `omnivoice` sin `TTS_URL` lo carga en la GPU local |
| `TTS_FALLBACK` | `1` | Matxa en CPU para las frases que OmniVoice no pueda decir. Tras un fallo, Matxa dice las frases de los 15 s siguientes sin volver a probar el servidor |
| `TTS_REMOTE_TIMEOUT` | `4` s | Espera máxima por una frase del servidor remoto, por debajo de `TTS_TIMEOUT` para que a Matxa le dé tiempo. Con varias llamadas a la vez, las frases esperan en cola: subirlo si hay respaldos de más |
| `OMNIVOICE_STEPS`, `OMNIVOICE_VOICE`, `OMNIVOICE_MODEL` | `32`, `M`, `k2-fsa/OmniVoice` | Solo con OmniVoice local; en MN5 los fija `prova.sbatch` (`OMNI_STEPS`, `OMNI_VOICE`) |
| `TTS_SPEAKER`, `TTS_CUDA` | `elia`, `0` | Matxa |
| `INTERRUPT_MIN_WORDS`, `INTERRUPT_PARTIAL_S` | `2`, `0.3` s | Palabras del ciudadano sobre Digui para cortarlo (≤ 1: cualquier voz corta) y cada cuánto se transcribe su voz mientras tanto |
| `CALL_LOG_DIR` | `out/trucades` | Un JSON por llamada: eventos, turnos y mensajes |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` | — | Solo para que Pipecat cuelgue la llamada en Twilio |
| `PUBLIC_HOST` | — | El host `wss://` que devuelve `/twiml` |

El servidor solo escucha en `127.0.0.1`.

## Capa C (27/11)

Detalle en [cifras.md](cifras.md#capa-c-texto-frente-a-voz-job-49473718). Por voz, el ganador pasa del 66,4 % al 44,7 % (−21,7 puntos). La lectura no pierde nada (−2,1); la gestión pierde 39 puntos porque el DNI llega bien solo 11 de 106 veces y el código postal 18 de 30. ASR en `ca` (empata con `auto`, también en castellano). Entre Whisper y el agente va `gencat/voz/itn.py`, que devuelve los números a cifras: sin él, la solicitud del smoke se atascaba hasta `max_torns`.

## Pendiente

- **Voz del agente.** OmniVoice integrado (28/11). En la H100 da el primer audio en 0,55 s y deja 2 llamadas por GPU si comparte la GPU con el ASR y el LLM ([carga.md](carga.md#h100-en-mn5-job-49491131-2811)). Falta la prueba de punta a punta en `/prova`.
- **Twilio real.** Hace falta una URL `wss://` pública y la cuenta y el número de Nico (con KYC). Cómo exponer el servidor lo decide Nico: va contra la regla de no exponer servicios fuera de Tailscale.
- **Castellano.** OmniVoice recibe `language="es"` cuando la frase es castellana (por palabras funcionales), con la misma voz clonada. Sin escuchar todavía. Matxa, el respaldo, es solo catalán.
- **Capa C en GPU.** Pasar 20 tareas del test por voz (TTS → μ-law → ASR → agente), medir la latencia por etapa y la carga, y llamar al LLM y al ASR reales en MN5 o Colab.
- **DTMF para el DNI/NIE y el código postal.** Es lo que más ganaría en la gestión según la capa C. Hace falta el `DTMFAggregator` de Pipecat en el pipeline, la instrucción en el prompt y que el harness simule el teclado.
- **Apellidos:** pedir que se deletreen (16 de 45 llegan bien).
- **Castellano:** el 3370h lo pasa a medio catalán también con `auto`. Probar un Whisper general para los turnos en castellano.
- **Turnos (plan.md).** Falta el `stop_secs` por fase (más largo mientras se dicta un DNI). El barge-in de 2 palabras está hecho; falta medirlo con el modelo de verdad en GPU (latencia del corte, alucinaciones de Whisper sobre ruido).
- **Traspaso a humano.** Hoy se registra en `telefon_mcp` y se cuelga. Con Twilio habría que redirigir la llamada.
