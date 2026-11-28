# TTS en catalán para Digui: comparativa (28/11)

El dueño encuentra muy mala la voz actual (Matxa v2 multiaccent, `elia`). Aquí se comparan los candidatos con las
mismas frases de Digui, por el mismo canal telefónico y con el mismo ASR que el benchmark. La elección es de oído y
la hace el dueño. Esta página le da los audios y las cifras.

Las secciones 1 y 2 se escribieron antes de ver ninguna cifra.

## 1. Pregunta y regla de decisión

**Pregunta:** ¿qué TTS catalán puede sustituir a Matxa `elia` en Digui sin empeorar lo que oye el ciudadano por
teléfono ni alargar la espera de cada turno?

**Regla.** Un candidato es elegible si cumple las tres condiciones:
1. **Inteligibilidad:** el CER por teléfono no supera el de Matxa en más de 2 puntos.
2. **Latencia:** el primer audio de un turno (la primera frase entera, porque se sintetiza por frases) sale en
   menos de 1,0 s en el p95 de una L4. Hoy, Matxa en la CPU de la caja tarda de 1 a 3 s por frase.
3. **Memoria:** cabe en la GPU con el 7B (vLLM) y Whisper large: 5 GB libres o menos en una L4 de 24 GB, o con
   holgura en una H100 de 80 GB.

Entre los elegibles decide el dueño de oído. Si ninguno lo es, se queda Matxa y se dice por qué.

**Presupuesto:** 15 CU de Colab como mucho. Si un candidato tarda más de 30 min en instalarse, se descarta y se
apunta por qué.

## 2. Método

- **Frases:** 20 frases que Digui dijo en las trazas de voz de dev (`vozC-dev`, `vozC-dev2`; nunca test). Se
  eligieron a mano para cubrir el saludo, una lista de modalidades, importes, fechas, plazos, códigos postales,
  siglas (RGC, OAC, SOC, idCAT, DNI, NIE), dígitos sueltos y preguntas. Están en `eval/tts/frases.jsonl`, generadas
  por `eval/tts/frases.py`, que comprueba que cada una esté en las trazas. Todas pasan antes por
  `gencat.voz.normalitzador.dir_en_veu`, como en el pipeline, y luego se parten por frases como hace
  `MatxaTTSService`. Salen 29 frases de TTS.
- **Canal:** `eval.asr.capa_b.phone_channel`, el mismo de la capa C: banda de 300 a 3400 Hz, 8 kHz, ruido a 15 dB de
  SNR y μ-law, con la semilla fija por frase e igual para todos los candidatos.
- **ASR:** `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h` en fp16, greedy, `language="ca"`, sin VAD (lo mismo
  que la capa B). **CER** contra el texto normalizado, el de cada turno entero, con la normalización de la capa B
  (`norm`). Los dos lados pasan antes por `gencat.voz.itn.to_digits`, para que «2026» y «dos mil vint-i-sis» cuenten
  igual. También se da el CER del audio limpio.
- **Velocidad:** en una L4 (y en una A100 si queda presupuesto), con dos frases de calentamiento. **Primer audio** =
  el tiempo de síntesis de la primera frase de cada turno (20 valores, p50 y p95). **RTF** = tiempo de síntesis
  entre la duración del audio, en las 29 frases. **VRAM** = el pico de memoria usada en la GPU (NVML) durante la
  carga y la síntesis, con el contexto de CUDA incluido.
- **Voces:**
  - **Matxa:** `elia`, como en el pipeline.
  - **OmniVoice:** clona de un audio de referencia. Se usan dos voces de OpenSLR 69, *Crowdsourced high-quality
    Catalan speech data set* (Google, **CC BY-SA 4.0**, grabado con locutores voluntarios para publicarse): una
    femenina, `caf_09901_02143620428` («Al mar Mort resulta molt fàcil fer-hi el mort», 6,1 s), y una masculina,
    `cam_08967_01421517524` («Encara recordo la cançoneta de l'anunci de Freixenet de quan érem petits.», 7,2 s).
    No se usa ninguna voz de LaFresCat: su ficha prohíbe imitar a los locutores.
  - **vermut:** su voz de serie (`voices/default.wav`, de un voluntario que dio permiso), semilla 0, tempo normal.
  - **Piper:** `ca_ES-ona-high`, la única voz del modelo.
- **Audios para escuchar:** 5 turnos (`01-salutacio` a `05-dades`), limpios y por el canal telefónico (8 kHz), en
  `~/tts-comparativa/<candidato>/`, con `index.html` para compararlos lado a lado.

**Cambio después de ver las cifras.** Whisper escribe «RGC» y «DNI» donde el normalizador le dio a la voz «erra ge
ce» y «de ena i». Eso penalizaba por igual a todos los candidatos aunque los hubieran dicho bien. Se añadió una tabla
de alias (`ALIASES` en `eval/tts/comparativa.py`) que pasa los dos lados a la misma forma. El orden de los
candidatos no cambia. Las cifras sin alias van entre paréntesis en la tabla.

## 3. Resultados (L4, 28/11)

Se ejecutó con `eval/tts/vm/correr.sh` en una L4 de Colab (`tts-ca-digui`, 68 min, unas 2,6 CU). Los datos en
bruto están en `~/tts-comparativa/dades/`: `metricas_L4.json`, `asr.jsonl` y un `meta.json` por candidato con el
tiempo de cada frase.

| Candidato | Licencia | CER teléfono (sin alias) | CER limpio | Primer audio p50 / p95 | RTF p50 / p95 | VRAM (pico) | ¿Cabe con el 7B y Whisper? | Pronunciación |
|---|---|---|---|---|---|---|---|---|
| **Matxa v2 multiaccent `elia`** (actual) | NC (`custom-ro-nc-openrail-m`) | 2,24 % (2,69) | 1,33 % | CPU, 4 hilos: 2,21 / 3,67 s · CUDA: 0,97 / 1,00 s · CUDA con `cudnn_conv_algo_search=DEFAULT`: **0,54 / 0,57 s** | CPU 0,40 / 0,46 · CUDA 0,12 / 0,24 | 0,7 GB (o CPU) | Sí, en cualquiera (o en la CPU) | Por teléfono pierde la letra del DNI («30766038 a») y un dígito del teléfono; «codi postal» → «puripustal»; «idCAT» → «liccat»; «erra ge ce» → «el registre»; «que van» → «llevant» |
| **OmniVoice**, voz F, 32 pasos | CC BY-NC (pesos); voz de OpenSLR 69, CC BY-SA 4.0 | **0,67 %** (1,56) | 0,48 % | 1,44 / 1,49 s | 0,31 / 0,75 | 3,6 GB | L4: justo (unos 5 GB libres). H100: sí | Lo mejor del grupo: dígitos, DNI, códigos postales e importes sin errores. «idCAT» sale bien. Por teléfono, «Quina necessites?» → «Qui la necessita?» |
| **OmniVoice**, voz M, 32 pasos | igual | 0,85 % (1,73) | 0,48 % | 1,46 / 1,52 s | 0,34 / 0,77 | 4,0 GB | L4: justo. H100: sí | Como la F. «OAC» → «oh», y una vez añade «al» («adreça al carrer») |
| **OmniVoice**, voz F, **16 pasos** | igual | 1,64 % (2,51) | 1,39 % | **0,75 / 0,80 s** | 0,17 / 0,36 | 3,6 GB | L4: justo. H100: sí | Algo menos limpio que a 32 pasos: se come «et» («quan demani») y la «a» de «trenta a quaranta» |
| **vermut-tts**, voz de serie (M) | CC BY-NC-SA 4.0 | 1,88 % (2,51) | 2,42 % | 4,10 / 7,97 s | 1,03 / 1,41 | 5,2 GB | L4: no (pasa de 5 GB). H100: sí | Habla un 20 % más deprisa que los demás. «al·legacions» → «negacions»; «idCAT» → «l'ibitak»; «de ena i» → «la ena i»; «per a menors» → «per menors» |
| **Piper `ca_ES-ona-high`** | CC BY-SA 3.0 (comercial permitido) | 2,18 % (2,51) | 2,24 % | CPU de la VM: 0,91 / 1,62 s | 0,14 / 0,22 | — (CPU, 110 MB) | No usa la GPU | «idCAT» → «qolipsa t»; «OAC» → «uat»; «de ena i» → «d'anna i»; «o l'IBAN» → «bolivar»; corta o deforma el final de «el coixinet» |
| **Higgs TTS 3 4B** | Boson Research/NC (prohíbe meterlo en un producto o servicio) | — | — | — (sin audio) | — | 22,7 GB tal como arranca SGLang-Omni (pesos: 9,3 GB) | L4: no. H100: solo si se limita su caché | Descartado: ver abajo |

Notas de la tabla:
- **Primer audio** = el tiempo de síntesis de la primera frase del turno, porque todos sintetizan por frases y
  ninguno de los medidos hace streaming. Es lo que espera el ciudadano desde que el agente termina su primera frase.
- **VRAM** = pico de NVML menos la memoria usada antes de cargar, con el contexto de CUDA incluido. OmniVoice:
  `torch.cuda.max_memory_allocated` = 3,1 GB.
- **«Cabe»:** según el reparto del informe de investigación. En una L4 de 24 GB, el 7B en bf16 (unos 15 GB más la
  caché KV) y Whisper large (unos 3 GB) dejan unos 5 GB libres. En una H100 de 80 GB cabe todo con holgura.
- **Matxa en CUDA:** con la búsqueda de cuDNN por defecto de onnxruntime (`EXHAUSTIVE`), cada frase de longitud
  nueva se vuelve a ajustar y tarda ~1 s se mida lo que se mida. Con `DEFAULT` baja a 0,54 s. `HEURISTIC` no mejora.
  Hoy el pipeline la corre en la CPU de la caja (`TTS_CUDA=0`), donde tarda de 1 a 3 s por frase.
- **Piper** se midió en la CPU de la VM de Colab, no en la de la caja.
- **Siglas que ningún TTS dice bien:** el normalizador deja tal cual «idCAT», «OAC», «SOC», «NIE», «IBAN» y «SMS».
  Cada TTS las lee a su manera («IBAN» sale «Ivan» en todos). Lo que falla ahí es el diccionario de siglas, no el TTS.

**Higgs TTS 3.** Se instaló SGLang-Omni (`sgl-project/sglang-omni`, sin Docker, en un venv de Python 3.12). Tras un
primer intento sin `ninja`, el servidor tardó unos 25 min en capturar los grafos de CUDA en la L4 y reservó 22,7 GB
(10,7 GB de caché KV). Respondió a las 29 peticiones (p50 de 4,5 s por frase y dos de 60 s, sin audio que medir), pero el
cliente no encontró `audio.data` en ningún evento del stream y no hay audio. Arreglarlo pedía volver a arrancar el
servidor (otros 25 min) y la regla de la sección 1 lo descarta. Además, su licencia prohíbe meterlo en un producto o
en un servicio. Si se retoma, hay que leer el formato real de los eventos en `sglang_omni/serve` y limitar la memoria
de la caché.

**A100:** no se pudo medir. Colab rechazó dos veces la sesión («precondition failed») porque la cuenta ya tenía viva
la A100 del estudio de carga de otro hilo, que no se tocó.

### Regla de la sección 1, candidato por candidato

| Candidato | 1. CER ≤ Matxa + 2 (4,24 %) | 2. Primer audio p95 < 1,0 s en L4 | 3. Memoria | Elegible |
|---|---|---|---|---|
| OmniVoice F/M, 32 pasos | Sí (0,67 / 0,85) | **No** (1,49 / 1,52 s) | Sí (3,6–4,0 GB) | No en L4. En H100, probablemente sí (sin medir) |
| OmniVoice F, 16 pasos | Sí (1,64) | Sí (0,80 s) | Sí (3,6 GB) | **Sí** |
| vermut | Sí (1,88) | No (7,97 s) | No en L4 (5,2 GB) | No |
| Piper ona-high | Sí (2,18) | No aplica (CPU; 1,62 s en la VM) | Sí (CPU) | Plan B en CPU |
| Higgs TTS 3 | Sin audio | — | No en L4 | No |

## 4. Recomendación

La decisión es del dueño, de oído. Lo que dicen las cifras:

1. **OmniVoice es el candidato.** Es el más inteligible por teléfono: con 32 pasos tiene un tercio del CER de Matxa,
   no falla ningún dígito y lee bien el DNI y el código postal. Cabe en 4 GB. Las dos voces son de OpenSLR 69
   (CC BY-SA 4.0), así que no imitan a nadie que no lo haya permitido.
2. **Cuántos pasos:** en una L4, 16 pasos (0,8 s por frase) entran en la regla y 32 (1,5 s) no. En la H100 de MN5,
   donde ya va el 7B, 32 pasos deberían bajar del segundo. No está medido, porque no hubo A100. Si suena bien a 16
   pasos, es la opción segura. Para elegir de oído, la página tiene la voz F a 32 y a 16 pasos.
3. **vermut** suena conversacional (vale la pena escucharlo), pero es 5 veces más lento y no cabe en la L4. No va
   para el teléfono.
4. **Piper ona-high** iguala a Matxa en CER, tiene licencia comercial y va en CPU. Es el plan B si se queda sin GPU.
5. **Lo que hay que arreglar sea cual sea la voz (normalizador):**
   - «Codi postal: 25004» se lee «vint-i-cinc mil quatre»: el `:` impide que salte la regla del código postal.
   - «31/01/2026» se lee «trenta-un/un/dos mil vint-i-sis».
   - Hace falta un diccionario de siglas: «idCAT» → «id cat», «OAC» → «o a ce», «SOC» → «soc», «NIE» →
     «ena i e», «IBAN» → «i ban» y «SMS» → «essa ema essa».

## 5. Integración en `gencat/voz` (hecha el 28/11)

OmniVoice, voz F y 32 pasos, es la voz de Digui. Lo que se planeó (abajo, tal cual) quedó así:

- **Servicio:** `gencat/voz/omnivoice.py` (`OmniVoiceVoice`) y `gencat/voz/tts.py` (el servicio de Pipecat para
  cualquier voz, la caché de frases fijas, `RemoteVoice` y `FallbackVoice`). `TTS_ENGINE=omnivoice|matxa`,
  `OMNIVOICE_STEPS` (32) y `OMNIVOICE_VOICE` (M por defecto, elegida por Nico de oído el 28/11; o F). Matxa queda de respaldo: dice cualquier frase que OmniVoice no
  pueda decir (servidor caído, túnel cortado).
- **Servidor:** `eval/voz/tts_server.py` (`POST /synthesize`, `POST /tts` con el contrato del estudio de carga,
  `GET /health`). Va en la GPU de MN5 con el 7B y Whisper (`mn5/prova.sbatch`), y el pipeline lo usa con `TTS_URL`.
- **Frases fijas** (`gencat/voz/frases.py`): el saludo, el aviso, la frase segura, «no t'he sentit», el traspaso, la
  oferta del teclado, los silencios, las respuestas de crisis y la de fallo, en los dos idiomas. Se sintetizan al
  arrancar, en el servidor y en el pipeline, y se sirven de memoria cuando el texto normalizado coincide.
- **Castellano:** cada frase que no está en la caché lleva `language="es"` si es castellana (por palabras
  funcionales), con la misma voz clonada. Sin escuchar todavía.
- **Lotes:** las frases que llegan mientras la GPU está ocupada van juntas en la siguiente llamada a `generate`.

### El servidor en una L4 (Colab `tts-ca-omnivoice`, 28/11, unos 10 min y 0,17 CU según `colabx usage`)

Con `eval/voz/tts_medir.py`, una frase por petición, como el pipeline. Mismas 20 frases que la sección 3 (29 frases de
TTS). Versiones: torch 2.14.1 (cu130), torchaudio 2.11, **transformers 5.15 y accelerate 1.14, las del contenedor de
MN5**, OmniVoice 0.2.1 en la revisión `3fc979d1`. Datos en `eval/results/tts-servidor-L4/` (fuera de git), con los
audios en `wav-32/` y `wav-16/`.

| | 32 pasos | 16 pasos |
|---|---|---|
| Primer audio por turno, p50 / p95 (20 turnos; el saludo sale de la caché) | 1.473 / 1.527 ms | 749 / 776 ms |
| Primer audio por frase, máximo (29 frases) | 1.555 ms | 804 ms |
| Frases fijas desde la caché, p95 (61 frases, 61 aciertos) | **1,2 ms** | **1,3 ms** |
| Arranque: carga del modelo y frases fijas | 12 s + 53 s | 12 s + 27 s |
| Memoria en la GPU (`nvidia-smi`, con el contexto de CUDA) | 4,7 GB | 4,7 GB |
| 4 frases a la vez: 1 sola y 3 en un lote, todas listas a los | 4,3 s | 2,2 s |
| 8 frases a la vez (1 de la caché, 1 sola, 6 en un lote) | 10,2 s | 5,3 s |

- **El primer audio coincide con la comparativa** (1,44 / 1,49 s y 0,75 / 0,80 s): el servidor y el HTTP no añaden
  nada que se note. Con 16 pasos cumple la regla de la sección 1 en la L4; con 32, no.
- **Las frases fijas salen en ~1 ms**, frente a 0,75–1,5 s si se sintetizaran.
- **En la L4, agrupar no da más rendimiento:** un lote de 3 frases tarda unas 3 veces lo que una sola. La L4 ya
  va llena con una sola frase (inferencia: los 32 pasos con guía sin clasificador ya duplican el lote por dentro). Con varias llamadas a
  la vez, el TTS es el cuello de botella en una L4. En la H100 no está medido: `TTS_MODES=omnivoice` en
  `mn5/carga.sbatch` ([carga.md](carga.md#h100-en-mn5-preparado-sin-lanzar)). Si allí tampoco gana nada,
  `OMNI_BATCH=1` deja salir antes las primeras frases de la cola.

### El plan (antes de integrarlo)


- **Servicio:** un `OmniVoiceTTSService` como `MatxaTTSService` (`gencat/voz/matxa.py`). Recibe una frase y
  devuelve PCM a 24 kHz, que Pipecat remuestrea a 8 kHz. Va por frases, porque OmniVoice no es autorregresivo y no
  hace streaming. El modelo se carga una vez en fp16 con la revisión fijada, y el `voice_clone_prompt` de la voz
  elegida se calcula al arrancar (`create_voice_clone_prompt`, como en `eval/tts/vm/synth_omnivoice.py`), no en
  cada frase. Con `torch.manual_seed` fijo por frase, la misma frase suena siempre igual. Hay que sintetizar con un
  candado, una frase cada vez por GPU, y conservar el troceo en bloques de 200 ms para poder interrumpir.
- **Dónde va:** en la GPU, con el LLM y Whisper. En `/prova`, el 7B y Whisper ya van en una H100 de MN5
  (`mn5/prova.sbatch`), así que lo más sencillo es un `tts_server.py` en ese mismo trabajo, como
  `eval/voz/asr_server.py`. Recibiría una frase y devolvería PCM, y la caja lo llamaría por el túnel que ya existe
  (un puerto más en `mn5/prova_tunnel.sh`). En la H100 caben los 4 GB. En una L4, solo si vLLM se limita a
  `gpu_memory_utilization` ≈ 0,7, lo que deja poca caché KV.
- **Latencia:** se puede mejorar sin cambiar de modelo. Basta con sintetizar en lote el resto de frases del turno
  mientras suena la primera (`generate` acepta listas) o con `torch.compile` o grafos de CUDA, porque el tiempo
  por frase es casi fijo (los 32 pasos sobre la secuencia entera).
- **Licencia:** OmniVoice es NC, igual que Matxa multiaccent, así que no cambia nada para el hackatón. La voz de
  referencia es CC BY-SA 4.0: hay que citar OpenSLR 69 (Kjartansson et al., SLTU 2020) en los créditos de la demo.
- **Prueba antes de cambiar:** repetir la capa C (`eval/bench/voz_channel.py`) con OmniVoice como voz del agente no
  cambia nada, porque allí el TTS es la voz del ciudadano. Lo que hay que medir es la latencia de punta a punta en
  `/prova` con OmniVoice en la H100.

## 6. Reproducir

```sh
uv run python -m eval.tts.frases --traces <worktree T-2711-voz>/eval/results         # eval/tts/frases.jsonl
uv run python -m eval.tts.comparativa bundle --ref <dir con los 2 wav de OpenSLR 69> --out /tmp/tts-cmp/bundle.tgz
colabx new -s tts-ca-<algo> --gpu L4 ; colabx upload -s … /tmp/tts-cmp/bundle.tgz /content/bundle.tgz
#   en la VM: tar xzf /content/bundle.tgz -C /content/tts
#   bash /content/tts/vm/correr.sh "setup matxa matxa_cuda piper omni_f omni_m omni_f16 asr vermut asr_vermut"
colabx download -s … /content/tts/salida.tar salida.tar ; colabx stop -s …
uv run --with scipy --with soundfile python -m eval.tts.comparativa metricas --run <salida> --gpu L4
uv run --with scipy --with soundfile python -m eval.tts.comparativa pagina --run <salida> --dest ~/tts-comparativa \
    --metricas <salida>/metricas_L4.json
```

Los dos wav de referencia salen de `https://www.openslr.org/resources/69/ca_es_{female,male}.zip`
(`caf_09901_02143620428.wav` y `cam_08967_01421517524.wav`). Revisiones fijadas: OmniVoice `3fc979d1`, vermut
`3e039bec` (CosyVoice `074ca6dc`) y Piper ona-high `6283b705`. Colab trae torch 2.14.1+cu130, así que Whisper
(CTranslate2) y onnxruntime-gpu van en un venv con las bibliotecas de CUDA 12 (`cu12()` en `correr.sh`).
