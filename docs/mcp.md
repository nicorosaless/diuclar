# MCP del teléfono (`gencat.telefon_mcp`): contrato

Es el MCP que usan el agente telefónico y el benchmark. Vive en el paquete `gencat` junto al `mcp_server` de Àlex y reutiliza sus funciones, pero es otro servidor: pocas herramientas, estado por sesión y escrituras simuladas. El plan completo está en [plan-trabajo.md](plan-trabajo.md).

Lo usan tres clientes:
- **El agente de voz** (Pipecat `MCPClient`, streamable HTTP).
- **El benchmark**, que reinicia el estado, lo lee y compara el estado final con el esperado.
- **Los modelos frontera**, que corren como subagentes de T3 con el MCP conectado.

Todos ven el mismo contrato, `gencat/telefon_schemas.json`. Si cambia, va en el mismo PR y hay que avisar.

## Por qué no sirve `mcp_server` tal cual

- **Tiene 68 herramientas y ~34k tokens de esquema.** Un 7B no puede elegir entre tantas y el prefill penaliza la latencia de cada turno. Este servidor tiene como mucho 10 herramientas y menos de 4k tokens de esquema en total, medidos con `tools/list`.
- **No tiene estado ni escrituras.** El benchmark necesita comprobar el estado final (solicitud presentada, cita reservada) y la demo necesita ese momento.
- **Algunas herramientas leen webs en vivo.** Aquí todo sale del snapshot.

## Stack

- Python 3.12, `uv`, `mcp` (FastMCP), el mismo `pyproject.toml`.
- **Arranque:** `uv run --locked python -m gencat.telefon_mcp --port 8010`.
- **HTTP:** una app de Starlette que monta el `streamable_http_app()` de FastMCP con `json_response=True`. Un middleware lee `:session` de la ruta `/mcp/{session}` y lo guarda en un `contextvars.ContextVar` que leen las herramientas.
- **Tests:** `unittest`, como el resto del repo, con un cliente MCP real (el patrón de `tests/test_mcp_integration.py`).

## Endpoints

| Ruta | Quién la usa | Qué hace |
|---|---|---|
| `POST /mcp/{session}` | agente y modelos | MCP. `session` aísla el estado |
| `POST /admin/{session}/reset` | benchmark y demo | Body `{fixture?, seed?}`. Vacía el estado y carga un fixture |
| `GET /admin/{session}/state` | benchmark | Estado completo |
| `GET /admin/{session}/log` | benchmark | Todas las llamadas: herramienta, argumentos, resultado o error, ms |
| `GET /events/{session}` | consola | SSE: `tool_call`, `tool_result` y `tool_error` |
| `GET /health` | todos | 200, con la fecha y el sha256 del snapshot |

- `/admin` y `/events` piden `Authorization: Bearer $MCP_ADMIN_TOKEN`. **Nunca** se exponen como herramientas.
- La sesión va en la URL, nunca en un argumento: el modelo no la ve.

## Datos

- **Snapshot único para todos:** `data/snapshot-2026-11-25/`. Se comparte por git LFS o por un dataset privado de HF, no se regenera cada uno. `MCP_SNAPSHOT` elige otro. `/health` y cada respuesta dicen la fecha.
- **Datasets que se añaden a `gencat/snapshot.py`:** `8gmd-gz7i` (equipaments, para las oficinas) y `9p3b-4s2k` (catàleg de procediments, para el silencio). Hoy `consultar_equipaments` lee 8gmd en vivo.
- **Catálogo:** `data/build/catalog.json` de `gencat.catalog`, con la caché de embeddings precalculada.
- **Curados a mano**, en `data/curat/<id>.json`: requisitos, documentos (`obligatori`, `condicio`) y campos del formulario. Cada elemento lleva `font_camp`, el campo de la ficha del que sale.

| Cuándo | Trámite | id |
|---|---|---|
| Antes del hack | Renda garantida de ciutadania | 21222 y 21221 |
| Antes del hack | Títol de família nombrosa | 8624 |
| Antes del hack | Cita previa | Oficina de treball u OAC |
| Durante el hack | Grau de discapacitat | 8726 |
| Durante el hack | Un trámite municipal del AOC | De `municipal_index` |

El silencio de la RGC es positivo en la ficha y negativo en 9p3b. Se devuelven las dos versiones, cada una con su fuente.

## Herramientas

**Reglas comunes:**
- Descripción de una línea en catalán y argumentos mínimos.
- `idioma: 'ca'|'es'` en las que devuelven texto.
- Salida recortada, nunca la ficha entera, con `font: {dataset, data_snapshot, llicencia}`.
- **Las simuladas devuelven siempre `simulat: true` y `canal_real`**: el canal real que el ciudadano usaría, como `"idCAT a ciutada.esocial.gencat.cat"`, `"012"` o `"gen.cat/citaprevia"`.
- **Errores:** `ToolError` con un código delante (`NO_TROBAT: …`), como ya hace `mcp_server`, y un mensaje que se pueda leer en voz alta.

| Código | Cuándo |
|---|---|
| `NO_TROBAT` | No existe el trámite, la oficina, la franja o el expediente |
| `DADES_INVALIDES` | Falla la validación. Lleva `camps: [{camp, motiu}]` |
| `CONFIRMACIO_REQUERIDA` | Una escritura sin `confirmat: true` |
| `FORA_ABAST` | Una escritura sobre un trámite no curado |

Cada herramienta lleva `_meta.fase` en sus `annotations`: `descobrir`, `formulari`, `cita`, `seguiment` o `sempre`. El MCP las lista todas; filtrar por fase es cosa del orquestador, porque entra en la ablación.

### Lectura (reutiliza `mcp_server`)

| Herramienta | Fase | Devuelve | Reutiliza |
|---|---|---|---|
| `buscar_tramit({q})` | descobrir | ≤5 `{id, titol, que_es ≤200, organisme, per_internet, puntuacio}`, más `altra_administracio?` si es del Estado o del ayuntamiento | `_search` y `route` |
| `ver_tramit({id, modalitat?, camps?})` | descobrir | Una modalidad: `{titol, terminis, taxes, canals, silenci[]}` más solo los `camps` pedidos (`requisits`, `documents`, `passos`). Sin `modalitat`, la lista `{n, titol}` | `_procedures` y `ver_tramit` |
| `oficines_properes({tipus: 'treball'|'oac'|'registre', municipi?, lat?, lon?})` | cita | ≤3 `{id, nom, adreca, municipi, telefon?, horari?, distancia_km?}` | `equipaments` sobre el snapshot de 8gmd |

### Simuladas (nuevas)

- **`validar_formulari({id, dades})`** (formulari): devuelve `{ok, falten[], errors[{camp, motiu}]}`.
  - DNI: 8 dígitos y la letra en la posición `n mod 23` de `TRWAGMYFPDXBNJZSQVHLCKE`. NIE: X/Y/Z valen 0/1/2.
  - Fechas válidas, y la de nacimiento no puede ser futura.
  - Teléfono de 9 dígitos.
  - Código postal 08xxx, 17xxx, 25xxx o 43xxx. Si es otro, aviso: no es de Cataluña.
  - El esquema de campos sale de `data/curat/<id>.json`.
- **`presentar_sollicitud({id, dades, confirmat})`** (formulari):
  - Sin `confirmat` → `CONFIRMACIO_REQUERIDA`. Si no valida → `DADES_INVALIDES`.
  - Si va bien, guarda la solicitud y devuelve `{numero_registre, data, estat: 'presentada', propers_passos[], simulat, canal_real}`.
  - El `numero_registre` es determinista a partir de la semilla y un contador, por ejemplo `RGC-2026-000123`.
- **`disponibilitat_cita({oficina_id, des_de?})`** (cita): ≤5 franjas `{franja_id, data, hora}` en días laborables de 9:00 a 14:00, deterministas por semilla.
- **`reservar_cita({oficina_id, franja_id, nom, telefon, motiu, confirmat})`** (cita):
  - Exige `confirmat` y valida el teléfono.
  - Devuelve `{codi_cita, oficina, data, hora, simulat, canal_real}`. La franja deja de estar disponible.
- **`estat_expedient({numero_registre})`** (seguiment):
  - Busca en el estado y en el fixture. Devuelve `{estat, data_estat, propera_accio, termini_resolucio}`.
  - Estados: `presentada → en_tramit → requeriment_esmena → en_tramit → resolta_favorable | resolta_desfavorable`.
- **`derivar_a_huma({motiu, resum})`** (sempre):
  - `motiu` es `peticio_usuari`, `fora_abast`, `crisi`, `errors_reconeixement`, `dades_invalides`, `verificador` o `altre`.
  - Devuelve `{derivat: true, cua, temps_espera_estimat, simulat}` y lo anota en el estado.

Total: 9 herramientas.

## Estado por sesión

```python
@dataclass
class Estat:
    sollicituds: list[dict]   # {numero_registre, tramit_id, dades, data}
    cites: list[dict]         # {codi_cita, oficina_id, franja_id, nom, telefon, motiu}
    expedients: list[dict]    # {numero_registre, estat, historial}
    validacions: list[dict]   # última validación por trámite
    derivacions: list[dict]   # {motiu, resum, ts}
    seed: int
```

- En memoria: `dict[session, Estat]` con un lock, que caduca a las 2 h sin actividad.
- Fixtures en `data/fixtures/telefon/*.json`, con expedientes, citas ocupadas y semilla.
- Los DNI se enmascaran en el log y en el SSE (`4*****21X`). En `/admin/.../state` van completos.

## Entrega

- **Tests:**
  - Por herramienta: un caso feliz y un error.
  - Letra del DNI y del NIE.
  - Que salte `CONFIRMACIO_REQUERIDA`.
  - Reset → presentar → state, y que la franja reservada desaparece.
  - Que dos sesiones no se mezclan.
  - Que el esquema total de `tools/list` queda por debajo de 4k tokens (≈12.800 caracteres de JSON).
- **`python -m gencat.telefon_mcp --smoke`:** arranca el servidor, hace `tools/list` y una llamada por herramienta.
- **`gencat/telefon_schemas.json`:** generado desde `tools/list` (entrada y salida). Es el contrato.
- **README:** una sección con `PORT`, `MCP_SNAPSHOT`, `MCP_ADMIN_TOKEN` y la URL `http://host:PORT/mcp/<session>`.

## Hitos

| Fecha | Entrega |
|---|---|
| 27/11 | Arreglos previos (CUDA, snapshot único, evaluador, regresión de la web). Esqueleto con sesión y `/admin` |
| 28/11 | Las 3 de lectura con los curados de RGC y família nombrosa. `telefon_schemas.json` |
| 30/11 | Las 6 simuladas, fixtures, SSE y smoke |
| 03/12 | Contrato congelado |

## Reglas de trabajo

- Rama propia (por ejemplo `telefon-mcp`) y PR a `main`.
- Si cambia el contrato, `telefon_schemas.json` va en el mismo PR.
- `MCP_ADMIN_TOKEN` va en `.env`, nunca en el repo.
