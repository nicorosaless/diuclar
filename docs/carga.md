# Carga: llamadas simultáneas por GPU y coste por llamada

**Preguntas:**
1. ¿Cuántas llamadas simultáneas aguanta cada tipo de GPU con una latencia aceptable?
2. ¿Cuánto cuesta una llamada?

Las cifras van al pitch (§ «Despliegue» de [plan.md](plan.md#pitch-5-min-formato-maps)) y se copian a [cifras.md](cifras.md#carga-llamadas-por-gpu-y-coste).

## En corto (28/11: A100 y L4 en Colab, H100 en MN5)

| GPU | Llamadas simultáneas que cumplen el SLO | Qué limita | € por llamada | € por minuto |
|---|---|---|---:|---:|
| **A100 40 GB** | **2 sostenidas** (10 min, p95 1,06 s, 0 errores). La escalera da 4, pero a 4 el aguante sale con p95 1,40 s | El ASR (p95 1,1 s a N = 4). La GPU va al 22 % y la caché KV al 6 % | **0,047–0,087** | **0,015–0,028** |
| L4 24 GB | **0.** En bf16 no cabe con Whisper; en fp8 cabe, pero da p95 1,55 s con una sola llamada | Decodifica a 27 tok/s (la A100, a 87) | — | — |
| T4 16 GB | No cabe: los pesos en fp16 ocupan 15,5 GB y no hay FP8 | Memoria | — | — |
| **H100 64 GB (MN5)** | **2 sostenidas con OmniVoice en la misma GPU** (10 min, p95 1,43 s, 0 errores; a 4, p95 2,19 s). **8 sin TTS** (p95 1,03 s frente a 1,2; a 16, 1,50 s) | Con OmniVoice, el ASR y el TTS se pelean por la GPU (a N = 4: ASR p95 1,52 s, TTS 1,37 s). Sin TTS, el ASR (p95 1,28 s a N = 16) | **0,089–0,261** con TTS; **0,022–0,065** sin TTS | 0,029–0,084 / 0,007–0,021 |

- **OmniVoice a 32 pasos en la H100** da el primer audio en 0,55–0,58 s (p50; p95 0,69–0,79 s con 1 y 2 llamadas). Se quedan los 32 pasos.
- **Despliegue: el TTS en su propia GPU.** Una H100 con el ASR y el LLM atiende 8 llamadas; con OmniVoice dentro baja a 2. La caché KV no es el límite en ningún caso (59,6 GiB de memoria máxima, la misma con 1 que con 16 llamadas).
- **Con Matxa no se cumple el SLO ni con una llamada,** en ninguna GPU: en la A100, p95 3,95 s. Matxa tarda 1–4 s por frase en CPU, y más en CUDA. Las capacidades de arriba son las de la GPU para un TTS que dé el primer audio en 300 ms; en la H100, OmniVoice lo da en 0,55 s.
- **Dos arreglos en el agente** salieron de esta medición. Sin ellos, ni la A100 cumplía con una llamada:
  - el aviso «Un moment, ho consulto» se dice en cuanto empieza la llamada a la herramienta;
  - el ASR usa haz 1 (lo que midió la capa B) y 4 transcripciones a la vez.
- **El 012 cuesta unos 6,2 € por llamada atendida.** El LLM y el ASR en una A100 alquilada cuestan entre 0,05 y 0,09 €, sin contar el TTS ni la CPU.

## Reglas (fijadas el 28/11, antes de medir)

- **SLO:** del fin del habla del ciudadano al primer audio de Digui, **p95 ≤ 1,5 s** y **0 errores**. Un error es una petición al LLM, al ASR o al TTS que falla o tarda más de 60 s, o un turno que no acaba al cerrar el escalón.
- **Capacidad de una GPU:** la N más alta de la escalera (1, 2, 4, 8, 16, 24, 32, 48, 64) que cumple el SLO, con todos los escalones anteriores cumpliéndolo también. La escalera se para en el primer escalón que falla.
- **Escalones con pocos turnos:** con menos de 20 turnos medidos no hay p95. Ese escalón solo pasa si **todos** sus turnos quedan por debajo de 1,5 s.
  - **Cambiado el 28/11 a las 04:10, tras la ronda 1 de la A100:** con N = 1 y 120 s solo salieron 6 turnos. Un solo turno de 1.245 ms (frente al límite de 1.200 sin TTS; el p95 de los 6 era 1.188) tumbaba la escalera entera en el primer escalón. Desde la ronda 2, la ventana de cada escalón crece de 30 en 30 s hasta tener 20 turnos (como mucho 10 min). Así siempre hay p95, y el SLO no cambia.
- **Variables del servidor LLM**, una cada vez frente a la base:
  - **base:** bf16 con prefix caching;
  - **fp8:** pesos en FP8 (`--quantization fp8`), solo en GPU con FP8 (capacidad de cómputo ≥ 8,9: L4 y H100, no A100 ni T4);
  - **ngram:** decodificación especulativa por n-gramas (`prompt_lookup`, 4 tokens).
- **Precisión:** un cambio que altere los números del modelo (fp8) solo vale si en dev no baja más de 3 puntos frente a la base, con el comando de [Comprobación de precisión](#comprobación-de-precisión-de-fp8-mn5). Mientras no se lance, la fila de fp8 sale marcada como pendiente. ngram verifica cada token con el modelo completo, así que no cambia la salida con temperatura 0.
- **Aguante:** 10 minutos seguidos a la capacidad medida. Pasa con 0 errores, p95 ≤ 1,5 s y sin deriva: el p95 de los 3 últimos minutos no supera en más de un 25 % al de los 3 primeros.

**Añadido el 28/11 a las 03:45, antes de medir cualquier escalera:** en la A100 de Colab, Matxa tarda 3,6 s en sintetizar una frase de 7,4 s de audio con 3 hilos de CPU, 4,5 s con 12 hilos y 6,2 s con CUDA (el grafo ONNX añade 122 copias entre CPU y GPU). Una respuesta que empieza con una frase larga no puede cumplir 1,5 s con Matxa, con ninguna GPU. Por eso cada escalera se mide de dos formas:
- **Con Matxa** (en CPU, 4 sesiones de 3 hilos, como en producción hoy): es el SLO tal cual. Solo con la base, porque el TTS no depende de la configuración del LLM.
- **Sin TTS** (`sintts`): el primer audio es el momento en que la frase está lista y verificada. Mide la GPU (LLM y ASR) para un TTS que dé el primer audio en 300 ms, el presupuesto del TTS en [plan.md](plan.md#latencia). Su SLO es **p95 ≤ 1,2 s** (1,5 − 0,3) y 0 errores. La capacidad de una GPU y el coste salen de aquí; la fila con Matxa dice cuánto falta hasta tener ese TTS.

## Montaje

Todo en una GPU, como en producción: el LLM, Whisper y Matxa comparten la tarjeta. El generador corre en la misma máquina, contra `127.0.0.1`.

| Etapa | Servidor | Cómo |
|---|---|---|
| LLM | `vllm serve` del modelo fusionado `salamandra-7b-fc-lora2` | Prefix caching, parser `hermes`, `max-model-len 8192`, streaming |
| ASR | `eval/voz/asr_server.py --backend faster-whisper` | El 3370h en faster-whisper fp16, el backend que usa `gencat/voz/pipeline.py` por defecto. Configuración final: haz 1 (el de la capa B) y 4 transcripciones a la vez. Las rondas 2 y 3 usaron el haz de Pipecat (5) y una a la vez. En transformers fp16 (lo que usan `/prova` y la capa C en MN5) tarda 1–3,6 s por turno en la A100, frente a 0,27–0,86 s (ver [Resultados](#resultados)) |
| TTS | `eval/carga/tts_server.py` o `eval/voz/tts_server.py` | Matxa ONNX en CPU, 4 sesiones de 3 hilos. Es la etapa enchufable: otro TTS sirve el mismo `POST /tts` y el generador mide su primer byte. **OmniVoice** (`--tts-modes omnivoice`, 28/11): fp16 en la misma GPU, 32 pasos, voz F. Las frases de varias llamadas que llegan mientras la GPU está ocupada van juntas en la siguiente llamada a `generate` (hasta 8), y las frases fijas (saludo, aviso) salen de memoria, como en el pipeline |

**Generador** (`eval/carga/gen.py`). N llamadas a la vez, que arrancan escalonadas durante 30 s. Cuando una llamada acaba, entra otra en su hueco. Cada llamada reproduce una conversación real de la capa C (`eval/carga/perfil.py`):

1. **Saludo:** se sintetiza con el TTS.
2. **Turno del ciudadano:** se espera a que acabe el audio de Digui y luego el tiempo de habla del ciudadano en la traza (`audio_s`). Un turno solo tecleado cuenta 5 s.
3. **Fin del habla:** el audio del turno va al ASR. Es audio de verdad: frases de ciudadanos de las trazas, dichas por Matxa con la voz de la tarea y pasadas por el canal telefónico de la capa B (8 kHz, 300–3400 Hz, 15 dB, μ-law), enviadas a 16 kHz como hace el pipeline (`eval/carga/clips.py`; 96 clips, el de duración más cercana).
4. **Rondas del agente:** las mismas que hace `VoiceAgent`:
   - petición al LLM en streaming, con el historial de la traza y las herramientas de la fase (`Orchestrator`, compactación incluida);
   - cada frase completa pasa por el verificador y va al TTS;
   - si la primera frase falla, se regenera una vez con la misma nota;
   - antes de la primera herramienta, «Un moment, ho consulto».
5. **Historial:** lo que entra al historial es lo de la traza (el mensaje del asistente y los resultados de las herramientas). Así no hace falta el MCP, y cada llamada sigue su camino real. Se espera la latencia del MCP de la traza.
6. **TTS de la llamada:** va frase a frase y en orden, como en Pipecat. El primer audio es el primer byte de la primera frase.

**Primer turno al azar:** la primera llamada de cada hueco entra en un turno al azar, con el historial de la traza hasta ahí y una petición de 1 token que deja ese prefijo en la caché (como lo habría dejado el turno anterior). Sin esto, una ventana de 2 minutos solo vería primeros turnos.

**Escalón:** 30 s de rampa y 120 s de ventana (90 s en la H100, para que quepa en 1 h). La ventana crece de 30 en 30 s hasta tener 20 turnos, como mucho 10 min. Se miden los turnos cuyo habla acaba dentro de la ventana. Al cerrar, se esperan los turnos en curso hasta 60 s.

**Métricas** (p50 y p95):
- **Total:** fin del habla → primer audio, que es el SLO. También fin del habla → primer audio que no es el «Un moment».
- **LLM:** TTFT, tiempo a la primera frase completa, tokens/s por petición y en total.
- **ASR:** latencia por turno.
- **TTS:** primer audio de cada frase.
- **Servidor:** errores, memoria y uso de la GPU (`nvidia-smi` cada segundo), y los contadores de vLLM (caché KV, peticiones en espera, desalojos, aciertos de la caché de prefijos, aceptación especulativa).

**El tráfico** (331 llamadas de `vozC/final-ca` y `vozC-dev*/`; 9 descartadas porque la compactación de nivel 2 borró parte del historial guardado):

| | Media | p50 | p95 |
|---|---:|---:|---:|
| Turnos por llamada | 6,5 | 4 | 18 |
| Habla del ciudadano por turno | 11,0 s | 9,7 s | 23,8 s |
| Rondas del LLM por turno (con regeneraciones) | 1,72 | 2 | 3 |
| Tokens de entrada por turno (suma de rondas) | 6.114 | 5.373 | 11.175 |
| Tokens de salida por turno | 125 | 102 | 321 |

El 46 % de los turnos llama a alguna herramienta y el 9 % regenera. Habla Matxa, no una persona: su ritmo marca la duración.

**Lo que no simula:**
- **VAD y detección de turno:** es una espera fija tras el fin del habla, igual con 1 llamada que con 64. Hay que sumarla al SLO para la latencia que oye el ciudadano: unos 0,2 s de `stop_secs` de Silero más Smart Turn en CPU.
- **Red telefónica:** Twilio y la red, unos 0,2–0,3 s según plan.md.
- **Barge-in** y tiempo de pensar del ciudadano. Sin tiempo de pensar, la carga es más densa: es el caso conservador.

## Coste

- **Llamadas por hora** = capacidad × 3.600 / duración media de una llamada.
- **€ por llamada** = precio por hora / llamadas por hora.
- **€ por minuto de llamada** = precio por hora / (capacidad × 60).

Suponen la GPU llena todo el rato. Con tráfico real hay picos: con una ocupación media del 50 %, cada cifra se dobla.

**Duración media de una llamada:** sale de las trazas. Es el habla del ciudadano, más la voz de Digui (los caracteres que dijo, al ritmo medido de Matxa), más la latencia medida de cada turno.

**Precios bajo demanda** (USD por hora, la instancia más pequeña con esa GPU; consultados el 28/11/2026). Paso a euros con el cambio del BCE del 27/11/2026: 1 € = 1,0957 USD.

| GPU | Proveedor y máquina | USD/h | Fuente |
|---|---|---:|---|
| L4 24 GB | AWS g6.xlarge (us-east-1) | 0,805 | [Vantage, act. 28/11/2026](https://instances.vantage.sh/aws/ec2/g6.xlarge) |
| L4 24 GB | GCP g2-standard-8 (us-central1; europe-west4 0,897) | 0,854 | [gcloud-compute.com, act. 22/11/2026](https://gcloud-compute.com/g2-standard-8.html) |
| L4 24 GB | RunPod Secure Cloud | 0,69 | [runpod.io/pricing, act. 26/11/2026](https://www.runpod.io/pricing) |
| A100 40 GB | GCP a2-highgpu-1g (us-central1; europe-west4 3,748) | 3,673 | [gcloud-compute.com, act. 22/11/2026](https://gcloud-compute.com/a2-highgpu-1g.html) |
| A100 40 GB | AWS p4d.24xlarge ÷ 8 (solo se alquila con 8) | 2,745 | [Vantage, act. 28/11/2026](https://instances.vantage.sh/aws/ec2/p4d.24xlarge) |
| A100 40 GB | Lambda 1× A100 (40 GB) | 1,99 | [lambda.com/pricing, 28/11/2026](https://lambda.com/pricing) |
| H100 80 GB | AWS p5.4xlarge | 6,88 | [Vantage, act. 28/11/2026](https://instances.vantage.sh/aws/ec2/p5.4xlarge) |
| H100 80 GB | GCP a3-highgpu-1g (us-central1; europe-west4 14,07) | 11,06 | [gcloud-compute.com, act. 22/11/2026](https://gcloud-compute.com/a3-highgpu-1g.html) |
| H100 80 GB | Lambda 1× H100 PCIe (SXM 4,89) | 3,79 | [lambda.com/pricing, 28/11/2026](https://lambda.com/pricing) |
| T4 16 GB | AWS g4dn.xlarge | 0,526 | [Vantage, act. 28/11/2026](https://instances.vantage.sh/aws/ec2/g4dn.xlarge) |

Vantage y gcloud-compute.com copian las listas de precios de AWS y Google, porque las páginas oficiales se pintan con JavaScript. La H100 de MN5 es la de 64 GB: en una de 80 GB cabe más caché KV, así que su capacidad es una cota inferior.

**Comparación con el 012:**
- **Presupuesto:** el contrato de 2026 es de 16,78 M€ para un año, con fines de semana ([El Nacional, 05/08/2025](https://www.elnacional.cat/ca/societat/telefon-atencio-ciutadana-012-funcionara-caps-setmana-partir-gener-2026_1463658_102.html)).
- **Llamadas:** de enero a octubre de 2026 van 2,25 M ([plan.md](plan.md#business-case)), unos 2,7 M en el año.
- **Coste por llamada:** unos **6,2 € por llamada atendida**, con todo dentro: personal, plataforma y gestión, y sin saber si incluye el IVA. No hay una cifra pública por minuto.

## Resultados

Colab, 28/11/2026, vLLM 0.34.0, torch 2.14 (CUDA 13), faster-whisper (CTranslate2 con CUDA 12). Datos crudos en `eval/results/carga/colab-a100/` y `colab-l4/` (fuera de git). Un fichero `<etiqueta>.steps.jsonl` por escalera y `<etiqueta>.turns.jsonl.gz` con cada turno.

### A100 40 GB (sesión `ainahack-carga-a100`, 03:12–06:06)

Cuatro rondas. Cada una cambia una cosa frente a la anterior, y el cambio sale de lo que mostró la ronda previa.

| Ronda | Agente y ASR | Config | Resultado |
|---|---|---|---|
| Prueba | ASR transformers fp16 | base, N = 1 | Funciona de punta a punta. El ASR tarda 3,7–6 s por turno (en la VM, 1–3,6 s a solas con haz 1). Se pasa a faster-whisper: 0,27–0,86 s |
| 1 (`carga-a100`) | Aviso tras la herramienta; ASR haz 5, 1 a la vez | base, ngram | Descartada por el método: con 120 s, N = 1 da 6 turnos. El normalizador revienta con un número de 28 cifras (arreglado) |
| 2 (`-r2`) | Igual que la 1, escalones de al menos 20 turnos | base con Matxa | N = 1: p50 2.127 ms, **p95 3.955 ms**. No pasa |
| | | base sin TTS | N = 1: p50 673 ms, **p95 2.622 ms**. No pasa |
| | | ngram sin TTS | N = 1: p50 575 ms, **p95 1.740 ms**. No pasa |
| 3 (`-r3`) | **Aviso al primer token de la herramienta** | base sin TTS | N = 1: 1.001 ms; N = 2: 951 ms; N = 4: **2.359 ms**. Capacidad 2. **Aguante a 2: p95 1.405 ms, no pasa** |
| 4 (`-r4`, `-r4b`) | Lo mismo, **ASR haz 1 y 4 a la vez**. Empieza en N = 2: N = 1 ya pasaba en la ronda 3 con un ASR más lento | base sin TTS | N = 2: 855 ms; N = 4: 1.093 ms; N = 8: **1.587 ms**. Capacidad 4. Aguante a 4: p95 1.396 ms, no pasa. **Aguante a 2: p95 1.055 ms, pasa** |
| | | ngram sin TTS | N = 2: 676 ms; N = 4: **1.250 ms**. Capacidad 2 |

**Por qué fallaba con una sola llamada (ronda 2):**
- **Turnos con herramienta:** `VoiceAgent` decía «Un moment» cuando el modelo había escrito la llamada entera a la herramienta, de 160 a 190 tokens. Eso son unos 2 s a 85 tok/s, y esos turnos (p95 2,2–2,7 s) marcaban el p95. El resto iba en 0,25–0,8 s.
- **ngram:** la decodificación especulativa acelera justo eso, porque los argumentos se copian del contexto. Bajó el p95 de 2,6 a 1,7 s, pero no basta.
- **El arreglo:** decir el aviso al primer token de la llamada (`gencat/voz/agent.py`, commit `760890b`). El aviso no entra en el historial, así que el modelo ve lo mismo que en el benchmark.

**Ronda 4, por etapa** (ms; p50 / p95):

| N | Turnos | Total | Respuesta (sin el aviso) | ASR | TTFT | 1.ª frase | Decodificación (tok/s) | Uso de GPU | Caché KV | Memoria |
|---:|---:|---|---|---|---|---|---:|---:|---:|---:|
| 2 | 21 | 418 / **855** | — / 2.342 | 280 / 629 | 42 / 181 | 152 / 321 | 87 | 9 % | 4 % | 36,1 GiB |
| 4 | 26 | 528 / **1.093** | — / 2.768 | 356 / 901 | 79 / 203 | 146 / 343 | 87 | 22 % | 4 % | 36,3 GiB |
| 8 | 42 | 663 / **1.587** | — / 2.828 | 418 / 1.198 | 53 / 271 | 192 / 461 | 84 | 35 % | 9 % | 36,6 GiB |
| 2 (aguante, 10 min) | 55 | — / **1.055** | — / 2.355 | — / 639 | — / 181 | — / 324 | 86 | 12 % | 4 % | 36,1 GiB |
| 4 (aguante, 10 min) | 82 | 611 / **1.396** | — | 380 / 1.091 | 86 / 347 | 172 / 459 | 86 | 22 % | 6 % | 36,3 GiB |

**Lectura:**
- **El cuello de botella es el ASR, no el LLM.** A N = 8, el LLM tiene el TTFT p95 en 271 ms y la caché KV al 9 %, sin desalojos ni peticiones en espera. El ASR transcribe el turno entero al acabar el habla: un turno de 25 s tarda ~0,75 s incluso a solas, y con más llamadas se forma cola.
- **Aguante sin deriva y sin errores.** Los p95 por minuto a N = 4 van de 632 a 1.723 ms sin tendencia. La memoria se queda en 36,3 GiB y hay 0 errores en 82 turnos. Falla por cola, no por degradación.
- **Los escalones cortos salen optimistas:** con 20–40 turnos, el p95 es ruidoso (N = 4: 1.093 ms en 2,5 min frente a 1.396 ms en 10 min). Por eso la cifra que vale es la del aguante: **2 llamadas**.
- **«Respuesta»:** en los turnos con herramienta, el ciudadano oye el aviso enseguida, y la respuesta llega a los ~2,3–2,8 s (p95). Eso incluye la latencia real del MCP de la traza.
- **ngram:** a N = 2 baja el p95 de 855 a 676 ms. A N = 4 queda en 1.250 ms frente a 1.093 de la base, dentro del ruido de un sistema limitado por el ASR. No cambia la capacidad.

### L4 24 GB (sesión `ainahack-carga-l4`, 06:06–06:54)

- **base (bf16):** vLLM no arranca. Con Whisper al lado y el 78 % de la memoria, quedan **0,38 GiB para la caché KV**, y una petición de 8.192 tokens necesita 1,0 GiB. Con menos memoria para el ASR, el contexto máximo sería de 3.072 tokens, y las trazas piden hasta ~11.000 por turno (suma de rondas). No sirve.
- **fp8:** arranca y ocupa 19,3 GiB en total. N = 1, en la ventana máxima de 10 min (18 turnos):

  | Total | Respuesta | ASR | TTFT | 1.ª frase | Decodificación |
  |---|---|---|---|---|---:|
  | 953 / **1.549** | — / 9.192 | 466 / 862 | 280 / 686 | 513 / 1.710 | 27 tok/s |

  **No pasa ni con una llamada.** La L4 tiene 300 GB/s de memoria, y el 7B en fp8 decodifica a 27 tok/s. El prefill de un historial de 4.700 tokens sin caché lleva el TTFT a 0,7 s.
- **ngram** no se midió en la L4: con 27 tok/s y el TTFT y el ASR por encima de lo que permite el SLO, no lo arreglaría, y quedaban pocas CU.
- **El respaldo L4 de plan.md** («el LLM en int8/AWQ») no da para una llamada con este modelo y este SLO. Haría falta un modelo más pequeño, otro ASR o el ASR en otra máquina.

### Coste

- **Duración media de una llamada:** 186 s (3,1 min). Son 71 s de habla del ciudadano, 112 s de voz de Digui (los caracteres que dijo, a 14,55 caracteres por segundo de Matxa) y 6,5 turnos por la latencia p50 medida (~0,5 s).
- **Comprobación:** las 9 llamadas completas del aguante a N = 4 duraron 168 s de media. Las llamadas largas no caben en la ventana, así que esa media sale corta.

**A100 a 2 llamadas simultáneas (la capacidad sostenida):** 38,7 llamadas por hora.

| Proveedor | €/h | € por llamada | € por minuto |
|---|---:|---:|---:|
| GCP a2-highgpu-1g | 3,35 | 0,087 | 0,028 |
| AWS p4d ÷ 8 | 2,50 | 0,065 | 0,021 |
| Lambda 1× A100 | 1,82 | 0,047 | 0,015 |

- **Con la GPU a medias** (picos de tráfico, 50 % de ocupación media), las cifras se doblan.
- **A 4 llamadas** (la escalera, sin aguante) se dividen por dos.
- **No incluye** el TTS ni la CPU del pipeline (Pipecat, VAD, normalizador), ni la telefonía.
- **Frente al 012** (~6,2 € por llamada), el LLM y el ASR son el 0,8–1,4 %.

### Qué no se midió, y por qué

- **T4:** no cabe. Los pesos en fp16 ocupan 15,5 GB y la T4 tiene 15 GB, sin bf16 ni FP8 (Turing, capacidad de cómputo 7,5). Haría falta cuantizar a 4 bits, lo que cambia el modelo. No se gastaron CU en confirmarlo.
- **fp8 en la A100:** no tiene FP8 nativo (capacidad de cómputo 8,0). Además, el cuello de botella es el ASR, no la memoria del LLM.
- **Precisión de fp8:** pendiente de MN5 ([comando](#comprobación-de-precisión-de-fp8-mn5)). La fila de la L4 en fp8 vale para la carga, no para la calidad.
- **Un TTS que cumpla 300 ms:** no lo hay. Matxa en CPU tarda 1–4 s por frase. En CUDA (onnxruntime) es más lento por las copias entre CPU y GPU del grafo. OmniVoice tarda 0,75–1,5 s por frase en una L4 ([tts.md](tts.md)); en la H100, `TTS_MODES=omnivoice` lo mide con carga.
- **ngram en la L4,** y la escalera con Matxa tras los dos arreglos: por CU. Matxa ya fallaba con su p50 (2,1 s).
- **VAD, Smart Turn y red:** fijos, fuera del SLO medido. Para la latencia que oye el ciudadano hay que sumar ~0,2 s de `stop_secs`, Smart Turn y ~0,2–0,3 s de red.

### Riesgos y siguientes pasos

1. **ASR:** es lo que limita la A100. Opciones, de menos a más trabajo:
   - el ASR en otra GPU, o en la misma con más trabajadores;
   - un Whisper más pequeño (`large-v3-turbo` con el mismo ajuste), con la capa B repetida;
   - transcribir mientras el ciudadano habla, en vez de al final.
2. **`pipeline.py` usa el haz 5 de Pipecat;** la capa B midió con haz 1. Conviene fijar `beam_size=1` en el pipeline: es más rápido y es lo medido.
3. **TTS:** sin un TTS de ≤ 300 ms no hay SLO. Opciones:
   - Matxa con menos pasos de difusión (el ONNX publicado es de 20);
   - un TTS en streaming;
   - otro TTS catalán.
4. **El respaldo L4 no sirve** con este modelo: el plan B de la demo necesita otra GPU (A100 o H100).
5. **Escalones cortos:** para afinar la capacidad entre 2 y 4 haría falta un escalón de 3, o aguantes en cada escalón.


## H100 en MN5 (job 49491131, 28/11)

`mn5/carga.sbatch` sigue el estilo de `prova.sbatch`: `acc_debug`, 1 GPU, como mucho 1 h. Usa el mismo `servir.py` que Colab. Matxa va en CPU (20 núcleos del nodo), OmniVoice en la GPU, y la ventana es de 90 s.

Preparación, una vez, desde la caja. No gasta GPU-h. **Hecha el 28/11** (rutas y tamaños abajo):

```sh
mn5/sync.sh push
sh mn5/pylib_fw.sh          # faster-whisper y las librerías CUDA 12 en $WORK/pylib-fw
sh mn5/pylib_omnivoice.sh   # OmniVoice, soundfile y pydub en $WORK/pylib-omnivoice (el resto lo trae el contenedor)
MN5_DEST=/gpfs/projects/$MN5_ACCOUNT/$USER/models mn5/upload_models.sh BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h
MN5_DEST=/gpfs/projects/$MN5_ACCOUNT/$USER/models HF_REVISION=3fc979d1cd72492cd679c5ac2611e0d7ac047ba1 \
  mn5/upload_models.sh k2-fsa/OmniVoice
rsync -a eval/results/carga/inputs/profiles.jsonl.gz eval/results/carga/inputs/clips.npz \
  marenostrum-transfer:/gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/carga-inputs/
```

| Qué | Dónde | Tamaño |
|---|---|---|
| faster-whisper 3370h | `/gpfs/projects/$MN5_ACCOUNT/$USER/models/faster-whisper-large-v3-ca-punctuated-3370h` | 3,09 GB (`model.bin` y 5 ficheros pequeños) |
| OmniVoice `3fc979d1` (con `audio_tokenizer/`) | `/gpfs/projects/$MN5_ACCOUNT/$USER/models/OmniVoice` | 3,27 GB (`model.safetensors` 2,45 GB y `audio_tokenizer/model.safetensors` 0,81 GB) |
| `pylib-fw` (faster-whisper 1.2.1, CTranslate2 4.9.1, cuBLAS 12.6, cuDNN 9.5) | `$WORK/pylib-fw` | 1,6 GB (`du -sh`) |
| `pylib-omnivoice` (OmniVoice 0.2.1, soundfile 0.13.1, pydub 0.25.1) | `$WORK/pylib-omnivoice` | 5 MB |
| `carga-inputs` | `$WORK/carga-inputs` (`profiles.jsonl.gz`, `clips.npz`) | 18 MB |

Los tamaños coinciden byte a byte con Hugging Face. Tras subirlo todo, `bsc_quota` da 248,7 de 250 GB en
`gpfs_projects` y 241,6 de 250 GB en el scratch: no cabe otro modelo grande sin borrar algo.

En el nodo de login, dentro del contenedor, importan `omnivoice` (con torch 2.13, torchaudio 2.11 y transformers
5.15), `eval.voz.tts_server` con las 27 frases fijas, y faster-whisper 1.2.1 con CTranslate2 4.9.1 y las librerías
de CUDA 12. Sin GPU no se cargó ningún modelo.

Los jobs. El primero, ~1 GPU-h, es el de siempre. El segundo mide en la misma tanda la capacidad con OmniVoice
como TTS real y sin TTS, más el aguante con OmniVoice:

```sh
ssh marenostrum 'cd /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo && sbatch mn5/carga.sbatch'
# con la capacidad sin TTS que dé el primero (status.json, "base-sintts"):
ssh marenostrum 'cd /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo && CONFIGS=base LADDER=<N> SOAK=600 TTS_MODES=none sbatch --time=00:20:00 mn5/carga.sbatch'
# OmniVoice en la H100, escalera con TTS real y sin TTS, y aguante con OmniVoice (~1 GPU-h):
ssh marenostrum 'cd /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo && CONFIGS=base TTS_MODES=omnivoice,none SOAK=600 SOAK_CONFIG=base-omnivoice sbatch mn5/carga.sbatch'
mn5/sync.sh pull-results        # → eval/results/mn5/carga-<job>/
uv run python -m eval.carga.informe eval/results/mn5/carga-<job> --chars-per-s 14.55
```

Si `pylib_fw.sh` no se puede correr, `ASR_BACKEND=transformers` mide con el Whisper de la capa C. Sirve para ver el cuello de botella del ASR, no la capacidad.

## Comprobación de precisión de fp8 (MN5)

`mn5/models.tsv` tiene la fila `salamandra-7b-fc-lora2-fp8`: el mismo modelo fusionado, servido con `--quantization fp8`. El job pasa las 44 tareas de dev con el verificador, 4 veces cada una, con la base y con fp8 en el mismo job y con el mismo simulador. La diferencia sale pareada. Unas 0,9 GPU-h: 352 conversaciones, y 132 tardaron 8,5 min en el job 49464533.

```sh
mn5/sync.sh push
ssh marenostrum 'cd /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo && MCP=1 RUNS=4 RUNNER="sh mn5/run_candidate.sh" \
  BENCH_ARGS="--set dev" BENCH_MODES=verificador sbatch mn5/bench.sbatch salamandra-7b-fc-lora2 salamandra-7b-fc-lora2-fp8'
mn5/sync.sh pull-results
uv run python -m eval.bench.scorer eval/results/mn5/<job>/*.verificador.jsonl > eval/results/fp8-scores.jsonl
uv run python -m eval.bench.stats eval/results/fp8-scores.jsonl --baseline salamandra-7b-fc-lora2 -k 4
```

**Regla:** fp8 vale si su media en dev queda como mucho 3 puntos por debajo de la base. Con 44 tareas, el IC será ancho: es una decisión de despliegue, no una cifra para el pitch.

## Cómo reproducir en Colab

```sh
uv run python -m eval.carga.perfil --export eval/results/carga/inputs/profiles.jsonl.gz
uv run python -m eval.carga.clips --export-texts /tmp/texts.json --n 96     # los clips se sintetizan en la VM
scp -r marenostrum:/gpfs/projects/$MN5_ACCOUNT/$USER/out/fc-lora-v2/adapter eval/results/carga/inputs/fc-lora-v2-adapter
colabx new -s ainahack-carga-a100 --gpu A100
sh eval/carga/colab.sh setup ainahack-carga-a100          # paquetes, pesos públicos de HF y la fusión del LoRA v2
sh eval/carga/colab.sh run ainahack-carga-a100 --gpu a100 --model /content/merged --asr-model /content/models/faster-whisper \
  --asr-backend faster-whisper --asr-beam 1 --asr-workers 4 --asr-ld-library-path <lo que dice /content/fw_libs.txt en la VM> \
  --tts-model <matxa.onnx> --tts-threads 3 --tts-modes none --configs base,ngram --skip-low --ladder 2,4,8,16,24,32,48,64 \
  --soak-config base-sintts --profiles /content/profiles.jsonl.gz --clips /content/clips.npz --out /content/carga-a100-r4
sh eval/carga/colab.sh fetch ainahack-carga-a100 eval/results/carga/colab-a100
colabx stop -s ainahack-carga-a100
uv run python -m eval.carga.informe eval/results/carga/colab-a100/carga-a100-r4 --chars-per-s 14.55
```

Tests sin GPU: `uv run python -m unittest tests.test_carga` (19 tests, unos 25 s, servidores falsos en `127.0.0.1`).
