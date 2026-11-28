# Carga: llamadas simultáneas por GPU y coste por llamada

**Preguntas:**
1. ¿Cuántas llamadas simultáneas aguanta cada tipo de GPU con una latencia aceptable?
2. ¿Cuánto cuesta una llamada?

Las cifras van al pitch (§ «Despliegue» de [plan.md](plan.md#pitch-5-min-formato-maps)) y se copian a [cifras.md](cifras.md#carga-llamadas-por-gpu-y-coste).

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
| ASR | `eval/voz/asr_server.py --backend faster-whisper` | El 3370h en faster-whisper fp16, con el haz de Pipecat (5), una transcripción a la vez. Es lo que corre `gencat/voz/pipeline.py` por defecto. En transformers fp16 (lo que usan `/prova` y la capa C en MN5) tarda 1–3,6 s por turno en la A100, frente a 0,27–0,86 s (ver [Resultados](#resultados)) |
| TTS | `eval/carga/tts_server.py` | Matxa ONNX en CPU, 4 sesiones de 3 hilos. Es la etapa enchufable: otro TTS sirve el mismo `POST /tts` y el generador mide su primer byte |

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

**Escalón:** 30 s de rampa y 120 s de ventana (90 s en la H100, para que quepa en 1 h). Se miden los turnos cuyo habla acaba dentro de la ventana. Al cerrar, se esperan los turnos en curso hasta 60 s.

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

<!-- RESULTADOS -->
