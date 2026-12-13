# API y chat de la plataforma del Aina Hack

La organización da a cada equipo una clave para una API compatible con OpenAI y un usuario para un chat web. Somos el **equipo10**. Las credenciales no están en el repo; se leen del entorno:

- `aina.env` (copia de [`aina.env.example`](../aina.env.example)), para la terminal: `set -a; . ./aina.env; set +a`, o `uv run --env-file aina.env …`.
- [`gencat/aina_api.py`](../gencat/aina_api.py), para Python: `from gencat.aina_api import client`.

La guía oficial de la organización, con ejemplos en Python, curl y PowerShell y las voces de Matxa para escuchar, está guardada en [aina-hack-guia-models.html](aina-hack-guia-models.html). Se abre en el navegador.

## Credenciales

| | |
|---|---|
| API (OpenAI) | `https://hackathon-api.applied-intelligence.bsc.es/v1` |
| Clave | variable de `aina.env` |
| Chat web | https://hackathon.applied-intelligence.bsc.es/ |
| Usuario del chat | variable de `aina.env` |
| Contraseña del chat | variable de `aina.env` |

- **La clave del equipo caducó el 14/12/2026.**
- **Límite por equipo:** 60 peticiones por minuto y 20 a la vez. Con agentes o el benchmark, limitad las llamadas en paralelo. Si se pasa, devuelve un `429`.

Comprobar que funciona (lista los modelos):

```sh
uv run python -m gencat.aina_api
```

## Modelos

Todos van por la misma URL base; solo cambian la ruta y el nombre del modelo.

| Modelo | Ruta | Para qué |
|---|---|---|
| `alia-40b` | `/chat/completions` | LLM del BSC. Modo rápido (sin razonamiento) para respuestas directas y traducción; con razonamiento, para herramientas y lógica |
| `prelude-9b` | `/chat/completions` | Compacto, con razonamiento y llamada a herramientas. Para agentes |
| `salamandra-ta-7b` | `/chat/completions` | Traducción, con un formato de prompt fijo |
| `whisper-large-v3-ca` | `/audio/transcriptions` | Voz a texto en catalán, con puntuación (`language=ca`) |
| `matxa-tts-ca` | `/audio/speech` | Texto a voz en catalán, voces `"0"` a `"7"` |
| `catdecide-1` | `/chat/completions` | No redacta: elige, responde sí o no y puntúa, con probabilidades |

También hay modelos generales (`glm5.3`, `glm5.3-flash`, `deepseek-v4-flash`, `qwen3.6`, `gemma4`, `qwen4-35b-a3b`), `kokoro` (voz en castellano e inglés), `whisper` (multilingüe), `qwen3-embedding` y `rerank`. Lista completa: `GET /v1/models`.

No están nuestros modelos: Digui sigue usando `salamandra-7b-fc` con el LoRA v2, OmniVoice y el Whisper 3370h en MN5 ([voz.md](voz.md)).

## Configuración recomendada (de la guía)

| Perfil | `temperature` | `top_p` | `frequency_penalty` | `max_tokens` | Razonamiento |
|---|---|---|---|---|---|
| `alia-40b` rápido | 0.1 | — | — | 8192 | no |
| `alia-40b` razonando | 0.1 | — | 0.2 | 16384 | sí |
| `prelude-9b` estándar | 0.6 | 0.95 | — | 16384 | sí |
| `prelude-9b` rápido | 0.6 | 0.95 | — | 8192 | no |

- **Contexto:** 32.768 tokens en ALIA y Prelude, entre el prompt y `max_tokens`. Si se pasa, `400`.
- **Razonamiento:** activo por defecto. Se quita con `"chat_template_kwargs": {"enable_thinking": false}` (en el SDK de Python, dentro de `extra_body`). El razonamiento llega aparte, en `message.reasoning_content`.
- **Herramientas:** con Prelude, mejor con razonamiento; sin él suele pedir confirmación en lugar de llamar a la herramienta.
- **`frequency_penalty`** solo con razonamiento y nunca para traducir.
- **Respuestas largas:** con `"stream": true`. Sin streaming, lo que tarda más de unos 2 minutos acaba en `408`.

```python
from gencat.aina_api import client

r = client().chat.completions.create(
    model="alia-40b",
    messages=[{"role": "user", "content": "Quina és la capital de Catalunya? Respon en una frase."}],
    temperature=0.1, max_tokens=8192,
    extra_body={"chat_template_kwargs": {"enable_thinking": False}},  # modo rápido
)
print(r.choices[0].message.content)
```

## Traducción: `salamandra-ta-7b`

Mensaje de sistema vacío, `temperature` 0 y los idiomas en inglés (`Catalan`, `Spanish`, `English`), con este formato exacto, espacios incluidos:

```
Translate the following text from Spanish into Catalan.\nSpanish: <texto> \nCatalan: 
```

Contexto de 8.192 tokens (`max_tokens` 4096): los textos largos, por partes.

## Voz a texto: `whisper-large-v3-ca`

`multipart/form-data` con `model`, `language=ca` y `file` (WAV, MP3 u OGG/Opus).

- No pidáis `response_format=verbose_json`: ahora mismo devuelve el texto vacío.
- Hasta 10 minutos por audio; más largo da `400`. Para cortar: `ffmpeg -i largo.wav -f segment -segment_time 540 -ac 1 -c:a libopus -b:a 32k parte_%03d.ogg`.

## Texto a voz: `matxa-tts-ca`

Devuelve el audio directamente (WAV a 22.050 Hz por defecto, o `mp3`). Parámetros: `input`, `voice` de `"0"` a `"7"` y `speed` opcional.

- Solo catalán.
- «12/12» suena «dotze dotze»: escribid «12 de desembre» (nuestro [normalizador](../gencat/voz/normalitzador.py) ya lo hace).
- Para textos largos, frase a frase.

```python
client().audio.speech.create(model="matxa-tts-ca", voice="2", input="Bon dia!", response_format="wav").write_to_file("hola.wav")
```

## Decisión: `catdecide-1`

Se le pasa un `state` (texto o JSON) y preguntas tipadas, todo como texto JSON en el mensaje del usuario, sin `temperature` ni `max_tokens`. Devuelve JSON en `message.content` con una respuesta por pregunta, su `confidence` y `decided`.

| `type` | Para qué | `criteria` |
|---|---|---|
| `choice` | elegir una opción | objeto `id: descripción`, 2 o más |
| `noul` | sí o no | ninguno |
| `score` | puntuar en una escala | lista de niveles, de menos a más |

`decided: false` significa que no llega al umbral calibrado: pedir más datos o pasarlo a una persona. Mejor todas las preguntas sobre un mismo `state` en una sola llamada.

## Errores frecuentes

| Error | Qué hacer |
|---|---|
| `content` vacío y `finish_reason: length` | El razonamiento se comió los tokens: `max_tokens` 16384 o quitar el razonamiento |
| El razonamiento se repite sin parar | Poner siempre `max_tokens` y mirar `finish_reason`; con ALIA, `frequency_penalty: 0.2` |
| `401` | Clave mal copiada o URL base equivocada |
| `403` | Nombre de modelo inexacto: copiarlo de `GET /v1/models` |
| `408` | Usar streaming o bajar `max_tokens` |
| `429` | Más de 60 por minuto o de 20 a la vez: esperar y reintentar |
| La conexión se corta | Timeout y un reintento; si se repite, avisar a la organización |
