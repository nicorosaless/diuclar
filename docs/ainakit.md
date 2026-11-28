# Aina Kit: guía técnica práctica

Recopilada el 2026-11-25 de la documentación oficial (https://langtech-bsc.gitbook.io/aina-kit). Sigue la lista completa de páginas en [llms.txt](https://langtech-bsc.gitbook.io/aina-kit/llms.txt). Cualquier página se lee en Markdown añadiendo `.md` a la URL, y la documentación tiene un servidor MCP en `https://langtech-bsc.gitbook.io/aina-kit/~gitbook/mcp`.

## Qué es

El **Projecte Aina** es la iniciativa de la Generalitat para tener tecnología lingüística e IA abiertas en catalán. La desarrolla el Language Technologies Lab del **BSC‑CNS**.

El **Aina Kit** es la colección curada de los modelos, datasets y herramientas del proyecto. **No es un paquete que se instale** (no hay `pip install ainakit`) ni tiene API propia. Los modelos se publican como repositorios en Hugging Face y cada uno los despliega como quiera: Transformers, TGI o vLLM, Ollama/LM Studio si hay versión GGUF, Docker o HF Inference Endpoints ([FAQ](https://langtech-bsc.gitbook.io/aina-kit/integracio/adopcio-faq)).

- Hugging Face: https://huggingface.co/BSC-LT (modelos nuevos) y https://huggingface.co/projecte-aina (modelos anteriores y datasets)
- GitHub: https://github.com/projecte-aina y https://github.com/langtech-bsc
- Discord de soporte (canales de texto, habla, traducción y datasets): https://discord.gg/twy3GnBCaY
- Zenodo: https://zenodo.org/communities/catalan-ai

## Qué componente usar para cada cosa

| Necesidad | Componente recomendado | Notas |
|---|---|---|
| Chat o asistente general | `BSC-LT/salamandra-7b-instruct-2606` | Versión más reciente de Salamandra 7B. Requiere una GPU de 24 GB |
| Chat barato o en CPU | `BSC-LT/salamandra-2b-instruct` | Funciona en CPU con 4 núcleos y 8 GB, aunque lento. Recomendado: T4 |
| Agentes y function calling | `BSC-LT/ALIA-40b-fc-2606` (+ `-GGUF`) | Ajustado para tool calling y tareas agénticas, con razonamiento explícito. 40B: necesita GPU grande o GGUF cuantizado |
| LLM más potente | `BSC-LT/ALIA-40b-instruct-2606` (+ GGUF) | 35 lenguas europeas |
| RAG o QA sobre documentos oficiales | `projecte-aina/salamandra-7b-aligned-EADOP` | Prueba de concepto de chatbot RAG ajustado al dominio del DOGC/EADOP |
| Moderación | `BSC-LT/salamandra-7b-instruct-guard` | Clasificador de seguridad en ca/es/en |
| Embeddings y búsqueda semántica | `projecte-aina/ST-NLI-ca_paraphrase-multilingual-mpnet-base`, `roberta-base-ca-v2-cased-sts` | **ST-NLI-ca no tiene licencia publicada** |
| Encoder para clasificación | `BSC-LT/MrBERT-ca` (ModernBERT), `BSC-LT/RoBERTa-ca`, `projecte-aina/roberta-base-ca-v2` | Variantes ya ajustadas: `-cased-ner`, `-cased-tc`, `-cased-qa`, `-cased-pos`, `-cased-te`, `-massive` (intents) |
| NER | `projecte-aina/DEBERTA_CIEL`, `multiner_ceil`, `roberta-base-ca-v2-cased-ner` | |
| Textos largos | `projecte-aina/longformer-base-4096-ca-v2` | Hasta 4096 tokens |
| Traducción | `BSC-LT/salamandraTA-7b-instruct` / `-2b-instruct` (+ GGUF) | Multilingüe |
| Traducción ligera por pares | `projecte-aina/aina-translator-{ca-es, es-ca, ca-en, en-ca, ca-pt, pt-ca, ca-it, it-ca, ca-fr, fr-ca, ca-de, de-ca, ca-zh, zh-ca, gl-ca, eu-ca}` | Fairseq, rápidos en CPU. Hay imagen Docker `projecteaina/mt-api` |
| Transcripción (ASR) | `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h`, `projecte-aina/faster-whisper-large-v3-ca-3catparla` | Las versiones *faster* son más ligeras. Las *punctuated* devuelven texto con puntuación |
| ASR con mezcla de catalán y castellano | `BSC-LT/whisper-timestamped-cs`, `projecte-aina/stt_ca-es_conformer_transducer_large`, `projecte-aina/whisper-large-v3-tiny-caesar` | |
| Síntesis de voz (TTS) por dialecto | `projecte-aina/matxa-tts-cat-multiaccent` + vocoder `alvocat-vocos-22khz` | Balear, central, noroccidental y valenciano; 8 voces. **CC BY‑NC** |
| TTS, licencia comercial | `projecte-aina/matxa-tts-cat-multispeaker` | 47 voces, central. Apache 2.0. Funciona en CPU. Más reciente: `BSC-LT/matxa-tts-v2-ca-central-graphemes`, que es GPL-3.0 según Hugging Face (28/11) |

La lista completa está en [Models de text](https://langtech-bsc.gitbook.io/aina-kit/models/models-de-text), [Models de parla](https://langtech-bsc.gitbook.io/aina-kit/models/models-de-parla) y [Traducció automàtica](https://langtech-bsc.gitbook.io/aina-kit/models/models-de-traduccio-automatica).

### Licencias

Según [Llicències dels models](https://langtech-bsc.gitbook.io/aina-kit/models/llicencies-dels-models), casi todo es Apache 2.0 y los datos son Creative Commons. Las excepciones que importan son:

- **CC BY‑NC (no comercial):** Matxa‑TTS Multiaccent y alvocat‑vocos‑22khz.
- **CC BY:** los word embeddings Floret y `stt_ca-es_conformer_transducer_large`.
- **Sin licencia:** ST‑NLI‑ca.

## Cómo usarlo

### 1. Prototipo sin coste: Spaces de Hugging Face

Son Spaces con API gratuita ([Demostradors](https://langtech-bsc.gitbook.io/aina-kit/demostradors/a-spaces-de-hugging-face)), accesibles desde Python con `gradio_client`, desde JS o con curl:

- Chat con los modelos del kit: https://huggingface.co/spaces/BSC-LT/ChatUI
- Traducción: https://huggingface.co/spaces/BSC-LT/SalamandraTA-7B-Demo
- TTS multiparlante: https://huggingface.co/spaces/projecte-aina/matxa-alvocat-tts-ca
- Transcripción fonética: https://huggingface.co/spaces/projecte-aina/transcripcio-fonetica-catala
- Arena de TTS: https://huggingface.co/spaces/projecte-aina/catalan_tts_arena

Un Space gratuito puede estar dormido o saturado. No basta para una demo en directo.

### 2. Local con Transformers

```bash
python -m venv .venv && . .venv/bin/activate
pip install torch transformers accelerate
```

```python
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch

model_id = "BSC-LT/salamandra-2b-instruct"
tok = AutoTokenizer.from_pretrained(model_id)
model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch.bfloat16, device_map="auto")

messages = [{"role": "user", "content": "Explica'm què és el Projecte Aina en dues frases."}]
inputs = tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt").to(model.device)
out = model.generate(inputs, max_new_tokens=200)
print(tok.decode(out[0][inputs.shape[-1]:], skip_special_tokens=True))
```

Cada model card de HF tiene su propio ejemplo («Use this model»). Para las versiones GGUF se puede usar Ollama o LM Studio, por ejemplo `ollama run hf.co/BSC-LT/salamandraTA-7B-instruct-GGUF`. **No he probado** ese comando con estos repos.

### 3. Servidor compatible con OpenAI (TGI o vLLM)

En 2024 los endpoints del hackathon eran TGI (Text Generation Inference) y se llamaban con el SDK de OpenAI pasando `model="tgi"` ([LLMs](https://langtech-bsc.gitbook.io/aina-kit/aina-hack/large-language-models)). Si lo servimos nosotros, el cliente es el mismo:

```python
from openai import OpenAI
client = OpenAI(base_url=BASE_URL + "/v1/", api_key=HF_TOKEN)
r = client.chat.completions.create(
    model="tgi",
    messages=[{"role": "system", "content": "Respon sempre en català."},
              {"role": "user", "content": "Quins tràmits calen per demanar una subvenció?"}],
    max_tokens=500)
print(r.choices[0].message.content)
```

### 4. Docker (TTS y traducción)

Según [Via Docker](https://langtech-bsc.gitbook.io/aina-kit/testing/via-docker):

- TTS, con API REST e interfaz web: imagen `projecteaina/tts-api` ([GitHub](https://github.com/projecte-aina/tts-api)).
- Traducción, con API REST: imagen `projecteaina/mt-api` ([GitHub](https://github.com/projecte-aina/mt-api)).

Consulta el puerto y las variables en el README de cada repo. **No los he arrancado.**

### 5. HF Inference Endpoints (de pago)

Guía en [Via Hugging Face](https://langtech-bsc.gitbook.io/aina-kit/testing/via-hugging-face). Hace falta una cuenta de HF con un método de pago. Pasos: New endpoint → modelo → instancia según la tabla de hardware. Para ahorrar, pon el autoscaling a mínimo 0, que apaga el endpoint tras 15 minutos sin uso; el primer arranque devuelve 503 hasta que el endpoint está listo. Para un 7B también se puede usar SageMaker o AutoTrain.

### Hardware de referencia

| Modelo | VRAM mínima | ¿CPU? |
|---|---|---|
| salamandra-7b(-instruct) | 24 GB (A10G o L4) | No |
| salamandra-2b(-instruct) | — (recomendada T4 16 GB) | Sí, lento (4 núcleos, 8 GB) |
| whisper-large-v3-ca-3catparla | 16 GB (T4) | No |
| matxa-tts-cat-multiaccent | — (probado en GTX1060) | Sí |

Regla del FAQ: suma RAM y VRAM, y elige un fichero de pesos 1–2 GB más pequeño que ese total.

## Formatos de las API del Aina Hack 2024

Estas son las API que el BSC dio en la 1.ª edición ([sección Aina Hack](https://langtech-bsc.gitbook.io/aina-kit/aina-hack/general-info)). Los endpoints tenían URL `*.endpoints.huggingface.cloud` y se autenticaban con `Authorization: Bearer <hf_token>`, con un token que daba la organización. **No sabemos si seguirán activos o si en 2026 habrá otros.** Lo útil es el formato de las peticiones, que se repite si desplegamos lo mismo.

**LLM** (Salamandra 2B/7B instruct, y las variantes `-aina-hack` ajustadas para seguir mejor el system prompt). TGI con `/v1/chat/completions` (OpenAI) o `/generate` (`{"inputs": prompt}` con el prompt ya formateado mediante `apply_chat_template`).

**Traducción** (`BSC-LT/salamandraTA-2B`). Usa completions, no chat, con este formato de prompt:

```python
prompt = f"[Spanish] {sentence} \n[Catalan]"
client.completions.create(model="tgi", prompt=prompt, max_tokens=1000, temperature=0.1)
```

**TTS** (Matxa). `POST {URL}/api/tts` con JSON y respuesta WAV:

```python
requests.post(f"{URL}/api/tts", headers={"Authorization": f"Bearer {HF_TOKEN}"},
              json={"text": "Bon dia", "voice": "quim", "accent": "balear"})  # multiaccent
# multispeaker: {"text": "...", "voice": 20}   (id 0–46)
```

- Opcionales: `temperature` 0.2–0.67 y `length_scale` 0.75–0.9 (más alto = más lento).
- Voces del multiaccent: balear Quim/Olga, central Grau/Elia, noroccidental Pere/Emma, valenciano Lluc/Gina ([detalle](https://langtech-bsc.gitbook.io/aina-kit/aina-hack/text-to-speech/matxa-multiaccent-endpoint)).
- En curl, cuidado con los apóstrofos del catalán: pasa el JSON desde un fichero (`-d @data.json`).

**ASR** (whisper-large-v3-ca-3catparla, su versión faster y Citrinet). `POST {URL}` con el audio en bruto (`Content-Type: audio/wav` o `audio/flac`) y respuesta JSON. Si devuelve 401, el token es inválido. Si devuelve 503, el endpoint está arrancando: reintenta.

## Datasets

Están en https://huggingface.co/projecte-aina, con licencias Creative Commons. Destacan:

- **CATalog**: corpus de texto catalán de unos 17.450 M de palabras, para preentrenamiento.
- Datasets de tareas: AnCora (NER/POS), CatalanQA, TeCla, STS‑ca, TE‑ca, Parafraseja, MASSIVE‑ca, CEIL.
- Habla: Festcat, OpenSLR69, LaFrescat, 3CatParla y Common Voice ca.

También hay herramientas de datos: un extractor de Viquipèdia, [CURATE corpus‑cleaner](https://github.com/langtech-bsc/corpus-cleaner-v2), Datapipe y Found speech pipeline, para alinear audio con transcripciones.

Índices: [texto](https://langtech-bsc.gitbook.io/aina-kit/datasets/dades-i-eines-per-a-models-de-text), [voz](https://langtech-bsc.gitbook.io/aina-kit/datasets/dades-i-eines-per-a-models-de-veu), [traducción](https://langtech-bsc.gitbook.io/aina-kit/datasets/dades-per-a-la-traduccio-automatica), [evaluación](https://langtech-bsc.gitbook.io/aina-kit/datasets/dades-davaluacio) y [licencias](https://langtech-bsc.gitbook.io/aina-kit/llicencies-dels-datasets).

## Recomendaciones para el hackathon

1. **Haz que Aina sea central, no decorativo**: es un criterio puntuado. Por ejemplo, un LLM de Aina como generador o router, Whisper‑ca para la entrada de voz, Matxa con el acento del usuario para la salida, y RoBERTa‑ca o embeddings para recuperar documentos.
2. **Calcula el coste de la replicabilidad**, que también puntúa. Los modelos 2B, faster‑whisper y Matxa funcionan en CPU o en una T4. Llévalo medido al pitch.
3. **Ten un plan B de inferencia** antes de llegar: un endpoint propio (HF o GPU propia) o los Spaces, por si los endpoints de la organización no están o van saturados.
4. **Cita fuentes en el RAG**: en dos versiones de los retos se pide trazabilidad o citas oficiales.
5. Para un producto comercial, evita Matxa Multiaccent y alVoCat (no comerciales) o asume esa restricción.

## Sin confirmar

- Endpoints, tokens o créditos de computación del Aina Hack 2026. Las bases solo dicen «recursos opcionales».
- Que funcionen los comandos de Ollama y Docker de esta guía. No los he ejecutado.
- Que `ALIA-40b-instruct-2606-GGUF` esté en el repo que enlaza la documentación: el enlace apunta a `ALIA-40b-instruct-2601-GGUF`, una posible errata de la propia documentación.
