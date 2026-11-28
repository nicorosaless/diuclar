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

## H100 en MN5 (preparado, sin lanzar)

`mn5/carga.sbatch` sigue el estilo de `prova.sbatch`: `acc_debug`, 1 GPU, como mucho 1 h. Usa el mismo `servir.py` que Colab. Matxa va en CPU (20 núcleos del nodo), y la ventana es de 90 s para que quepan las tres configuraciones.

Preparación, una vez, desde la caja. No gasta GPU-h; ocupa ~1 GB en `$WORK` y ~3 GB en `gpfs_projects`:

```sh
mn5/sync.sh push
sh mn5/pylib_fw.sh        # faster-whisper y las librerías CUDA 12 en $WORK/pylib-fw
MN5_DEST=/gpfs/projects/$MN5_ACCOUNT/$USER/models mn5/upload_models.sh BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h
rsync -a eval/results/carga/inputs/profiles.jsonl.gz eval/results/carga/inputs/clips.npz \
  marenostrum-transfer:/gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/carga-inputs/
```

Los dos jobs (~1 GPU-h el primero y ~0,3 el segundo):

```sh
ssh marenostrum 'cd /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo && sbatch mn5/carga.sbatch'
# con la capacidad sin TTS que dé el primero (status.json, "base-sintts"):
ssh marenostrum 'cd /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo && CONFIGS=base LADDER=<N> SOAK=600 TTS_MODES=none sbatch --time=00:20:00 mn5/carga.sbatch'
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
  --asr-backend faster-whisper --asr-ld-library-path <libs CUDA 12> --tts-model <matxa.onnx> --tts-threads 3 \
  --configs base,ngram --skip-low --soak-config base-sintts --profiles /content/profiles.jsonl.gz --clips /content/clips.npz \
  --out /content/carga-a100-r2
sh eval/carga/colab.sh fetch ainahack-carga-a100 eval/results/carga/colab-a100
colabx stop -s ainahack-carga-a100
uv run python -m eval.carga.informe eval/results/carga/colab-a100/carga-a100-r2 --chars-per-s 14.55
```

Tests sin GPU: `uv run python -m unittest tests.test_carga` (17 tests, unos 25 s, servidores falsos en `127.0.0.1`).
