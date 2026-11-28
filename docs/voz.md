# Voz (F3): la llamada en Pipecat

Estado al 27/11: el pipeline funciona de extremo a extremo en local, con un cliente que imita a Twilio. Falta el número real de Twilio, la voz en castellano y la capa C en GPU.

```
teléfono (μ-law 8 kHz) → Silero VAD + Smart Turn → Whisper 3370h → reglas de crisis → VoiceAgent
  (salamandra-7b-fc + LoRA v2, verificador, herramientas de telefon_mcp) → normalizador → Matxa → teléfono
```

## Piezas (`gencat/voz/`)

| Fichero | Qué hace |
|---|---|
| `pipeline.py` | Servidor FastAPI con `/ws` (Twilio Media Streams), `/twiml` y `/health`. Pipecat se encarga del audio, el VAD, los turnos y las interrupciones. `CallProcessor` atiende una llamada: saludo, crisis, turno del agente, silencios y colgar. |
| `agent.py` | `VoiceAgent`: el mismo bucle que `eval/bench/runner.py`, con el mismo prompt, el mismo saludo, las herramientas por fase, la compuerta de escrituras, la compactación y el verificador. La diferencia es que habla cada frase en cuanto está completa y revisada. |
| `matxa.py` | Matxa-TTS v2 (BSC, catalán, 16 voces) en ONNX, por defecto con la voz `elia` (central). La tabla de grafemas está copiada, así que no hace falta clonar Matcha-TTS. Sintetiza frase a frase. |
| `normalitzador.py` | El texto, tal como se lee por teléfono: números, fechas, horas, euros, DNI/NIE, IBAN, teléfonos, 012/016/024/112 y siglas entre paréntesis (que no se leen). |
| `crisi.py` | Reglas de crisis (suicidio, violencia, emergencia): respuesta fija con el teléfono que toca, `derivar_a_huma` con motivo `crisi` y fin de la llamada. |
| `politica.py` | Silencios (8 s, 60 s y 180 s, tras los que cuelga) e idioma: cambia tras dos turnos seguidos en el otro idioma, con detección por palabras funcionales. |
| `itn.py` | Lo que escribe Whisper, de vuelta a cifras («cinc set tres…» → 573…, «mil nou-cents noranta» → 1990, deletreo con guiones, letra del DNI). Va entre el ASR y el agente. |
| `teclat.py` | Teclado (DTMF) para el DNI/NIE, el código postal y el IBAN. La primera vez que el agente los pide o los enumera, la llamada invita a teclearlos y acabar con `#`; el teclado sigue abierto el resto de la llamada. La letra del DNI se calcula (mod 23). Un NIE empieza con `*` y 0/1/2 para X/Y/Z. |
| `consola.py` | Lo que la consola ve y oye de la llamada activa: eventos enmascarados (DNI/NIE como `****5678Z`, IBAN), avisos, trámite en curso, el audio de los dos lados y la toma por el operador. |
| `web/linia.js` | El teléfono en el navegador, compartido por `/prova`, `/telefon` y `/consola`: micro → AudioWorklet → 8 kHz → μ-law → `/ws`, reproducción, `clear`, DTMF y tonos. |
| `web/telefon.html` | `/telefon`: la PWA de la demo, una copia de la app Teléfono de iOS 26/27 que llama a Digui. |
| `web/consola.html` | `/consola`: la consola del operador a 1920×1080, también dentro del iframe del deck. |
| `web/prova.html` | Página de prueba `/prova`: un teléfono en el navegador (micro → μ-law a 8 kHz por `/ws`, el mismo protocolo que Twilio, con teclado) y un chat de texto con el mismo agente. Muestra lo que oye, dice y llama el agente. |

**Por qué un bucle propio y no el `OpenAILLMService` + `MCPClient` de Pipecat (plan.md):** el ganador del test es el modelo *con* orquestador y verificador. El servicio de Pipecat no tiene herramientas por fase, ni la compuerta de confirmación, ni la regeneración del verificador. Si se hubiera usado, el teléfono correría otro sistema que el medido. Pipecat se queda con el transporte, el VAD, los turnos y el TTS.

**Lo que cambia respecto al benchmark (para la capa C):**
- Si la primera frase de un turno no pasa el verificador, el modelo la regenera una vez, como en el benchmark. Si ya se ha dicho algo en ese turno, la frase que falla se quita y no se dice (lo mismo que hace `scrub` al final de un turno del benchmark).
- Si el ciudadano interrumpe, se calla el resto de la respuesta, pero las herramientas ya llamadas terminan. El historial guarda la respuesta entera.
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

El modelo y Whisper van en MN5 (1 GPU, `acc_training`); el pipeline, el MCP y Matxa, en la caja. Solo por el tailnet.

```sh
# en MN5: el agente (vLLM) y Whisper en una GPU, hasta que exista $WORK/prova-<job>.stop
ssh marenostrum 'cd $WORK/repo && sbatch --qos=acc_training --time=01:30:00 mn5/prova.sbatch'
# en la caja: túnel a los dos puertos, MCP y servidor de voz
sh mn5/prova_tunnel.sh <job> 18001 18002 &
uv run python -m gencat.telefon_mcp --port <mcp> &
LLM_URL=http://127.0.0.1:18001/v1 ASR_URL=http://127.0.0.1:18002 MCP_URL=http://127.0.0.1:<mcp> \
  uv run --extra voz python -m gencat.voz.pipeline --port <voz> &
# el micro necesita HTTPS; TCP con TLS terminado (HTTP/1.1): con --https (HTTP/2) el websocket no abrió en el navegador de Nico
tailscale serve --bg --tls-terminated-tcp=<puerto libre> tcp://127.0.0.1:<voz>
```

Se abre `https://<màquina>.<tailnet>.ts.net:<puerto>/prova`, mejor con auriculares. Matxa en CPU tarda 1–3 s por frase.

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

**`/consola` (el portátil, a la megafonía).** Sigue la última llamada que empezó: transcripción de los dos lados, herramientas (en curso, ok, error, bloqueada por el orquestador), trámite y expediente (estado de la sesión del MCP), avisos (DNI no válido, teclado, verificador, crisis, fuera de ámbito, turnos fusionados, derivación) y el botón **Passa a una persona**. Los DNI/NIE e IBAN se enmascaran en el servidor, también en la transcripción y en lo tecleado; el registro en disco (`CALL_LOG_DIR`) los guarda enteros.
- **Activa l'àudio** (un clic, lo exige el navegador) reproduce las dos voces por los altavoces de la sala (`/consola/audio`: un byte de pista y μ-law a 8 kHz) y pide el micro del portátil.
- **Toma de la llamada:** con la consola abierta, si el agente llama a `derivar_a_huma` o se pulsa el botón, Digui dice la frase de traspaso y deja de responder; cuando acaba, el micro del portátil es lo que oye el ciudadano y la consola enseña «En línia amb l'operador». Lo que dice el ciudadano se sigue transcribiendo. Sin consola abierta, la derivación cuelga como antes. Mejor con unos auriculares con micro: con la megafonía, el micro del portátil puede devolver al ciudadano su propia voz.
- **En el deck:** el servidor no manda cabeceras que impidan el iframe. `<iframe src="https://…/consola" allow="autoplay; microphone">`.

```sh
uv run python -m unittest tests.test_voz_consola                     # máscara, avisos, audio y operador, < 1 s
uv run --extra voz python -m eval.voz.e2e_pantalles --out out/pantalles   # unos 3 min en CPU, Node con Playwright
```

`e2e_pantalles` arranca lo mismo que `e2e_local` (MCP real, LLM con guion, Whisper en CPU) y lleva las dos pantallas con Playwright: un iPhone 16e emulado (390×844, ×3) con un wav de Matxa en catalán como micro falso, y la consola a 1920×1080. Llama al 012, habla, teclea un NIE imposible y un DNI, el operador toma la llamada y cuelga; después, una línea caída. Deja las capturas en `out/pantalles/captures` y cada pantalla del teléfono al lado de su referencia de iOS en `out/pantalles/comparacio`.

## Configuración (variables de entorno)

| Variable | Por defecto | |
|---|---|---|
| `LLM_URL`, `LLM_MODEL` | `http://127.0.0.1:8000/v1`, `salamandra-7b-fc-lora2` | vLLM con `--enable-auto-tool-choice --tool-call-parser hermes` |
| `AGENT_MODE`, `MAX_MODEL_LEN` | `verificador`, `8192` | Igual que en el benchmark |
| `MCP_URL`, `MCP_FIXTURE` | `http://127.0.0.1:8010`, `buit` | Una sesión de `telefon_mcp` por llamada (`call-<CallSid>`) |
| `STT_MODEL` | `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h` | El ganador de la capa B |
| `STT_DEVICE`, `STT_COMPUTE`, `STT_LANGUAGE` | `auto`, `default`, `ca` | |
| `STT_NO_SPEECH` | `0.8` | Pipecat descarta los segmentos de Whisper con una probabilidad de no-voz igual o superior a este valor. Con su 0,4 se perdían turnos enteros a 8 kHz |
| `STT_TTFS`, `USER_TURN_STOP_TIMEOUT`, `TTS_TIMEOUT` | `1.0`, `5.0`, `8.0` s | Subirlos solo en CPU (`e2e_local` usa 25, 30 y 20) |
| `TTS_SPEAKER`, `TTS_CUDA` | `elia`, `0` | |
| `CALL_LOG_DIR` | `out/trucades` | Un JSON por llamada: eventos, turnos y mensajes |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` | — | Solo para que Pipecat cuelgue la llamada en Twilio |
| `PUBLIC_HOST` | — | El host `wss://` que devuelve `/twiml` |

El servidor solo escucha en `127.0.0.1`.

## Capa C (27/11)

Detalle en [cifras.md](cifras.md#capa-c-texto-frente-a-voz-job-49473718). Por voz, el ganador pasa del 66,4 % al 44,7 % (−21,7 puntos). La lectura no pierde nada (−2,1); la gestión pierde 39 puntos porque el DNI llega bien solo 11 de 106 veces y el código postal 18 de 30. ASR en `ca` (empata con `auto`, también en castellano). Entre Whisper y el agente va `gencat/voz/itn.py`, que devuelve los números a cifras: sin él, la solicitud del smoke se atascaba hasta `max_torns`.

## Pendiente

- **Voz del agente.** Matxa `elia` suena mal. Hay una comparativa de TTS (OmniVoice, vermut, Piper y Higgs) por el canal telefónico en [tts.md](tts.md). La voz la elige el dueño de oído.
- **Twilio real.** Hace falta una URL `wss://` pública y la cuenta y el número de Nico (con KYC). Cómo exponer el servidor lo decide Nico: va contra la regla de no exponer servicios fuera de Tailscale.
- **Castellano.** Matxa es solo catalán. Phonon u otra voz para `es`; hasta entonces, Matxa lee el castellano con acento catalán.
- **Capa C en GPU.** Pasar 20 tareas del test por voz (TTS → μ-law → ASR → agente), medir la latencia por etapa y la carga, y llamar al LLM y al ASR reales en MN5 o Colab.
- **DTMF para el DNI/NIE y el código postal.** Es lo que más ganaría en la gestión según la capa C. Hace falta el `DTMFAggregator` de Pipecat en el pipeline, la instrucción en el prompt y que el harness simule el teclado.
- **Apellidos:** pedir que se deletreen (16 de 45 llegan bien).
- **Castellano:** el 3370h lo pasa a medio catalán también con `auto`. Probar un Whisper general para los turnos en castellano.
- **Turnos (plan.md).** Falta el `stop_secs` por fase (más largo mientras se dicta un DNI) y el barge-in de 2 o 3 palabras.
- **Traspaso a humano.** Hoy se registra en `telefon_mcp` y se cuelga. Con Twilio habría que redirigir la llamada.
