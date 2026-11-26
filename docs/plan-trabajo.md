# Plan de trabajo (26/11 → 12/12)

Este plan sustituye al calendario de [plan.md](plan.md). La arquitectura, las salvaguardas y el diseño del benchmark siguen valiendo. Lo que cambia es la base de código: partimos del MCP de Àlex (ramas `Latorre` y `Architecture`), no del servidor en TypeScript de [mcp.md](mcp.md).

## Dónde estamos (26/11)

**Lo que ya existe** (rama `Latorre`, que contiene casi todo `Architecture`):
- MCP en Python (FastMCP) con 68 herramientas de solo lectura. Cubre los 2.413 trámites del catálogo, con modalidades, pasos, canales y documentos, y muchas fuentes públicas más.
- Snapshot con manifiesto y sha256, errores tipados, derivación a otras administraciones, detector de crisis y rechazo de consultas con datos personales.
- Motor de texto (`gencat/engine.py`): recuperación BM25 más bge-m3, una sola llamada a Salamandra 7B instruct con JSON restringido y comprobación de cifras.
- `gencat/mcp_chat.py`: un cliente que encadena herramientas con unas 2.800 líneas de reglas. El modelo no elige las herramientas.
- Inspector del pipeline (`gencat/inspector.py` y `web/inspector.html`).
- Evaluación con Claude headless restringido al MCP (`eval/claude_mcp/`).
- Scripts de MN5 para generar datos, aplicar LoRA y servir (solo en `Latorre`; `Architecture` los borra).

**Lo que hemos medido en la caja:**
- 10 de 12 tests pasan en Linux. Los 2 fallos tienen una causa: el dispositivo de embeddings está fijado a `mps`/`cpu`, así que en Linux se cae a búsqueda léxica sin avisar y las frases coloquiales devuelven 0 resultados.
- Forzando CUDA, la búsqueda acierta 5 de 6 frases coloquiales (TSI, família nombrosa en castellano, discapacidad, RGC, prestación por hijos) en unos 20 ms. El arranque en frío cuesta ~60 s.
- Las 68 herramientas ocupan ~34k tokens de esquema, mientras que el Modelfile de Ollama usa `num_ctx 4096`.

**Salamandra ya se ha probado y sale mal.** Los números están en `eval/results/`, que está en `.gitignore`, así que no están en el repo. Las hipótesis, de más a menos probable:
1. `salamandra-7b-instruct-2606` no tiene function calling. Las reglas deciden casi todo y el modelo solo rellena un JSON.
2. Contexto de 4k en Q5 con Ollama: las fichas y el historial se recortan.
3. El LoRA (ft-2b y ft-7b) se entrenó con etiquetas sintéticas de un teacher (Nemotron-49B) sobre la tarea del motor, no sobre tool calling.

**Lo que falta para nuestro producto:**
- Escrituras simuladas.
- Estado por sesión con `/admin` y SSE.
- Un conjunto de herramientas pequeño para el teléfono.
- Snapshot congelado y compartido.
- Benchmark de tool calling.
- Todo el pipeline de voz.

## Decisiones

1. **Base de código:** se fusiona `Latorre` en `main`, sin conflictos. Se conservan los scripts de MN5 porque el plan los usa para servir modelos y, si hace falta, para el LoRA.
2. **Dos servidores MCP del mismo paquete:**
   - `gencat.mcp_server`: el de Àlex, tal cual, para la web y para las preguntas abiertas.
   - `gencat.telefon_mcp`: nuevo, con estado. Es el que usan el agente telefónico y el benchmark.
3. **El agente telefónico usa tool calling nativo.** `mcp_chat.py` no entra en el producto. El motor de una llamada (`engine.py`) entra en el benchmark como línea base («reglas más recuperación»).
4. **Salamandra se vuelve a probar con su variante de function calling:** `salamandra-7b-fc-2607` y `ALIA-40b-fc-2606` en vLLM con su parser, contexto completo y ≤10 herramientas. No damos a Salamandra por descartado hasta medirlo así.
5. **Si el mejor modelo Aina sigue lejos el 3/12,** el producto usa el mejor abierto (Qwen3.5-9B o Gemma 4 E4B). Aina queda en ASR, TTS, guard y traducción, lo que cumple §8.8, y Salamandra pasa al LoRA como mejora medida.

## Frentes y responsables

### F1 · MCP del teléfono (Àlex)

`gencat/telefon_mcp.py` reutiliza las funciones de `mcp_server.py`. El contrato se reescribe en [mcp.md](mcp.md) para Python.

- **Herramientas (≤10, menos de 4k tokens de esquema en total):**
  - `buscar_tramit`.
  - `ver_tramit` compacto: una modalidad y solo los campos pedidos (`requisits`, `documents`, `terminis`, `canals`).
  - `oficines_properes`.
  - `disponibilitat_cita` y `reservar_cita`.
  - `validar_formulari`.
  - `presentar_sollicitud`, que exige `confirmat`.
  - `estat_expedient`.
  - `derivar_a_huma`.
- **Estado:** `POST /mcp/:session`, `/admin/:session/reset|state|log` con token, SSE `/events/:session` y fixtures.
- **Respuestas:** cada una lleva `simulat:true` y `canal_real`.
- **Contrato:** `schemas.json` congelado. El benchmark y el agente dependen de él.
- **Arreglos en su código:**
  - Elegir `cuda`/`mps`/`cpu` de forma automática y dar error si no carga el modelo de embeddings.
  - Precalcular y guardar la caché de embeddings.
  - Fijar un snapshot único (`2026-11-25`) en git LFS o en un dataset privado de HF.
  - Subir sus resultados de Salamandra a `eval/baseline-salamandra/`.

### F2 · Benchmark (Claude con Nico)

Los mismos 3 niveles de [plan.md](plan.md#benchmark). Lo nuevo es el orden:

1. **Tareas:** ≥100 tareas parametrizadas (40 de desarrollo y 60 de test congelado y cifrado), generadas por subagentes T3 con un modelo barato y revisadas 30 a mano. Mientras no exista F1, se usan las tareas de solo lectura (encontrar el trámite, la modalidad, los documentos, la derivación correcta). Las de estado (presentar, cita, expediente) entran cuando esté F1.
2. **Ciudadano simulado:** un subagente T3 con un modelo barato y un perfil por tarea.
3. **Modelos frontera:** como subagentes T3 dentro de su harness, solo con el MCP y con el system prompt del agente, siguiendo el patrón de `eval/claude_mcp`. Son `gpt-6.2-sol` medium y `claude-haiku-5-5` high. Nunca por API.
4. **Modelos abiertos en vLLM:**
   - `salamandra-7b-fc-2607`, en Colab o en MN5. En bf16 no cabe en los 8 GB de la 2080.
   - `ALIA-40b-fc-2606`, en MN5 por lotes.
   - `Qwen3.5-9B`.
   - `Gemma 4 E4B`.
   - Línea base: `engine.py` con `salamandra-7b-instruct-2606`.
5. **Métricas:**
   - pass^k sobre el estado final.
   - Herramienta y argumentos correctos.
   - Confirmación antes de escribir.
   - Afirmaciones sin respaldo.
   - Latencia del primer token.
   - IC por bootstrap.

### F3 · Voz y telefonía (Nico)

Twilio → Pipecat → ASR Aina → LLM con MCP → Matxa (ca) o Phonon (es). Más:
- Detector de crisis por reglas.
- Verificador por frase antes del TTS.
- Normalizador de números.
- Política de silencios.

La capa B (WER a 16 kHz frente a G.711 a 8 kHz con audio sintético) y la capa C (extremo a extremo, latencia p50/p95) se miden aquí.

### F4 · Consola del operador (en el hack)

Parte del inspector de Àlex y se conecta al SSE de F1: transcripción en vivo, llamadas a herramientas, estado del expediente y botón de traspaso a humano. Antes del hack solo hace falta que lea el SSE.

### F5 · Post-training (condicional)

Compuerta el 3/12. Solo se hace SFT LoRA sobre `salamandra-7b-fc-2607` si su resultado en la capa A está a ≥15 puntos del mejor abierto y por debajo del 70 % de pass^1. Se entrena con 300–600 trayectorias de los modelos frontera que pasen el verificador, usando solo tareas de desarrollo. Sin RL.

### F6 · Pitch y business case (Nico, desde el 5/12)

Las cifras del 012, el benchmark (la tabla de modelos y la ablación), la arquitectura y la demo en directo.

## Calendario

| Fecha | F1 MCP (Àlex) | F2 Benchmark | F3 Voz (Nico) |
|---|---|---|---|
| **27/11 (vie)** | Fusión en `main`. Arreglos de CUDA, caché y snapshot. Sube los resultados de Salamandra | Esquema de tareas y generador. Harness T3 para frontera sobre `mcp_server` de lectura | Twilio con KYC. Llamada de eco |
| **28/11 (sáb)** | `telefon_mcp` con lectura, ≤10 herramientas y `schemas.json` | 40 tareas de desarrollo de lectura. Primera tanda frontera | Twilio → Pipecat → Whisper-ca → Matxa |
| **30/11 (lun)** | Escrituras simuladas, estado, `/admin`, SSE y smoke | Salamandra-fc y Qwen en vLLM en Colab (L4 o A100). Línea base `engine.py` | ASR y TTS en streaming, con medida de latencia |
| **01/12 (mar) 12:00** | Inscripción del equipo | Tareas de estado. Test congelado y cifrado | Inscripción |
| **03/12 (jue)** | Congelar el contrato | **Capa A completa y compuerta del SFT** | Voz de extremo a extremo con el MCP del teléfono |
| **05/12 (sáb)** | Discapacidad y un trámite AOC (opcional) | ALIA-40b en MN5. Capa B | Verificador, crisis, silencios. Capa C |
| **08/12 (mar)** | — | LoRA y nueva medición (si pasa la compuerta). Ablación | Respaldo en L4 o en local |
| **10/12 (jue)** | Ensayo | Gráficas del deck | Deck, vídeo de respaldo y ensayo cronometrado |
| **11–12/12** | Adaptación al reto | Consola del operador | Demo y pitch |

El 6 y el 8/12 son festivos.

## Riesgos

- **Salamandra-fc también sale mal:** se aplica la decisión 5. Es un resultado del benchmark, no un fracaso del proyecto.
- **El contrato de F1 cambia después del 3/12:** rompe el benchmark. Se congela y cualquier cambio pasa por PR.
- **Los retos reales salen distintos:** el núcleo (voz, MCP, benchmark) se reutiliza y en el hack solo se adaptan los trámites y el pitch.
- **Horas de MN5:** solo ALIA-40b y el LoRA van a MN5. Salamandra 7B, Qwen y Gemma van en Colab. La 2080 solo sirve para embeddings y para modelos cuantizados pequeños.

## Qué recortar si vamos tarde

En este orden:
1. Gemma.
2. LoRA.
3. ALIA-40b.
4. Capa B reducida a 2 ASR.
5. El trámite AOC y discapacidad.

## Pendiente

- **Àlex:** los resultados de Salamandra y los arreglos del 27/11.
- **Nico:**
  - Twilio.
  - Inscripción antes del 1/12 a las 12:00.
  - Tope de H100-h en MN5.
