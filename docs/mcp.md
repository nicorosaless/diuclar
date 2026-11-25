# MCP de trámites: especificación para implementarlo

Este documento cuenta lo que hace falta para construir `mcp/` sin depender de nadie más. El contexto completo está en [plan.md](plan.md). Lo usan tres clientes:

- **El agente de voz** (Pipecat `MCPClient`, streamable HTTP).
- **El benchmark**, que reinicia el estado, lo lee y compara el estado final con el esperado.
- **Los modelos comerciales**, que corren como subagentes de T3 con el MCP conectado.

Todos ven **el mismo contrato**. Si el contrato cambia, avisa: el benchmark y el agente dependen de él.

## Qué tiene que hacer

1. **Consultas reales.** Busca trámites de la Generalitat y da su ficha, los documentos que pide y las oficinas, a partir de los datos abiertos de la Generalitat.
2. **Acciones simuladas.** Validar y presentar una solicitud, pedir cita y consultar el estado de un expediente. Para eso guarda un **estado por sesión** que el benchmark puede reiniciar y leer.
3. **Registro de todo.** Cada llamada a herramienta queda anotada y se emite como evento, para la consola del operador y para el benchmark.

No envía nada a ninguna sede real ni hace scraping de tramits.gencat.cat (su `robots.txt` lo prohíbe).

## Stack

- **TypeScript**, Node ≥ 22, `pnpm`.
- **`@modelcontextprotocol/server`**, el mismo SDK que [reforma-digital](https://github.com/samuelcorsan/reforma-digital) (MIT). Copia su patrón:
  - `createMcpHandler(() => new McpServer(...), { responseMode: 'json' })`;
  - las herramientas se registran con `server.registerTool(name, {title, description, inputSchema: zod, annotations}, handler)`;
  - `instructions` en el servidor, para que el modelo sepa cuándo usar cada herramienta.
- Las utilidades salen de su `packages/mcp/src/comun.ts`:
  - `get()` con 20 s de timeout;
  - `run()`, que devuelve JSON más una línea con la fuente y la licencia;
  - `SourceError`;
  - `fold()`, `words()` y `matches()`, que hacen búsquedas sin tildes ni mayúsculas.

  Se pueden copiar respetando la licencia MIT: hay que mantener el aviso de copyright y dar el crédito.
- Es un **servidor Node independiente**, por ejemplo con Hono. Así no depende de Next.js y arranca solo en la caja, en la VM de la demo o en un portátil.
- Los tests van con `vitest`.

## Endpoints

| Ruta | Quién la usa | Qué hace |
|---|---|---|
| `POST /mcp/:session` | agente y modelos | Endpoint MCP (streamable HTTP, JSON). `:session` aísla el estado: cada llamada o cada ejecución del benchmark lleva su propio id |
| `POST /admin/:session/reset` | benchmark y demo | Body `{fixture?: string, seed?: number}`. Vacía el estado y carga un fixture, por ejemplo con expedientes ya existentes |
| `GET /admin/:session/state` | benchmark | El estado completo: solicitudes, citas, expedientes y validaciones |
| `GET /admin/:session/log` | benchmark | Todas las llamadas, con sus argumentos, el resultado, el error y la latencia en ms |
| `GET /events/:session` | consola | SSE con un evento por llamada a herramienta: `tool_call`, `tool_result` y `tool_error` |
| `GET /health` | todos | 200 |

- **Autenticación de `/admin` y `/events`:** cabecera `Authorization: Bearer $MCP_ADMIN_TOKEN`. **Nunca** se exponen como herramientas MCP: el agente no puede leer el estado esperado.
- **La sesión va en la URL**, no en un argumento de herramienta. Así el modelo no la ve ni la puede cambiar, y basta con configurar a cada cliente su URL.

## Datos

### Fuentes

Todas usan la API SODA de `analisi.transparenciacatalunya.cat`, sin clave.

| Dataset | Para qué |
|---|---|
| [`mpt8-vn6c`](https://analisi.transparenciacatalunya.cat/resource/mpt8-vn6c.json) Tràmits Generalitat | Catálogo de 2.413 trámites. Una fila por trámite, modalidad y paso: `que_es`, `a_qui_va_dirigit`, `modalitat_requisits`, `modalitat_documentacio`, `modalitat_terminis`, `modalitat_taxes`, `pas_*`, canales y organismo |
| [`9p3b-4s2k`](https://analisi.transparenciacatalunya.cat/resource/9p3b-4s2k.json) Catàleg de procediments | Silencio, recursos y tramitación electrónica. Se cruza con mpt8 por `codi_ovt` = `id` |
| [`8gmd-gz7i`](https://analisi.transparenciacatalunya.cat/resource/8gmd-gz7i.json) Equipaments | Oficinas de treball, de registro y OAC, con dirección, teléfono y coordenadas |
| [`2e8u-gndn`](https://analisi.transparenciacatalunya.cat/resource/2e8u-gndn.json) Tràmits en línia | Si el trámite pide identificación o firma, y la URL del formulario |

### Snapshot congelado

El benchmark tiene que ser reproducible, así que **el servidor lee siempre de un snapshot local**, nunca en vivo.

- `pnpm snapshot` descarga los cuatro datasets y los guarda en `mcp/data/snapshot-YYYY-MM-DD/`, cada uno como JSON y con `manifest.json` (fecha, número de filas y sha256 de cada fichero).
- El servidor carga el snapshot que diga `MCP_SNAPSHOT`, o el más reciente si no se indica.
- Cada respuesta indica la fecha del snapshot en la línea de fuente.
- Si el snapshot ocupa demasiado para git, se commitea solo la lista de ids y los trámites de la demo, y el resto se regenera con `pnpm snapshot`.

### Curación de los trámites de la demo

Los textos de `modalitat_documentacio` y `modalitat_requisits` llegan aplanados. Por ejemplo, «sol·licitantDNI» sale todo junto.

Para los trámites de la demo, escribe a mano en `mcp/data/curat/<id>.json` las listas limpias:
- requisitos;
- documentos, con `obligatori` y `condicio`;
- los campos del formulario.

Cada elemento lleva `font_camp`, el campo del dataset del que sale. Así se puede comprobar que no hemos inventado nada.

| Cuándo | Trámite | id |
|---|---|---|
| Antes del hack | Renda garantida de ciutadania | 21222 (persones activables) y 21221 (no activables) |
| Antes del hack | Títol de família nombrosa | 8624 |
| Antes del hack | Cita previa | Genérica, en una oficina de treball o en una OAC |
| Durante el hack | Grau de discapacitat | 8726 |
| Durante el hack | Un trámite municipal del AOC | Del catálogo [e-TRAM 2.0](https://dadesobertes.seu-e.cat/api/aoc/action/package_show?id=cataleg-tramits-plataforma-etram2), CC0 |

**Pendiente de aclarar:** el silencio de la RGC es positivo según la ficha y negativo según el catálogo de procedimientos. Devuelve las dos versiones, cada una con su fuente, y no elijas una.

## Herramientas

Reglas comunes a todas:

- **Descripciones de una línea, en catalán.** El modelo pequeño elige peor cuando las descripciones son largas.
- **Argumento `idioma`** (`'ca' | 'es'`, por defecto `'ca'`) en todas las herramientas que devuelven texto.
- **Respuesta:** un JSON con campos recortados (nunca la ficha entera) más una segunda línea `font: <dataset> · <url> · actualitzat <fecha> · llicència oberta Catalunya`.
- **Herramientas simuladas:** siempre devuelven `simulat: true` y `canal_real`, por ejemplo `"idCAT a ciutada.esocial.gencat.cat"`, `"012"` o `"gen.cat/citaprevia"`.
- **Errores tipados:** `{error: {codi, missatge}}`, con un mensaje corto que el agente pueda leer en voz alta. Nunca se devuelve una traza.

| Código | Cuándo |
|---|---|
| `NO_TROBAT` | El trámite, la oficina o el expediente no existe |
| `DADES_INVALIDES` | Falla la validación; se acompaña de `camps: [{camp, motiu}]` |
| `CONFIRMACIO_REQUERIDA` | Una escritura sin `confirmat: true` |
| `FORA_ABAST` | El trámite no está entre los curados (para escrituras) |

### Consultas reales

**`buscar_tramit({q, perfil?, idioma?})`**: busca en el catálogo completo de mpt8 con `fold()` y `matches()`.
- Devuelve `[{id, titol, que_es (≤200 caràcters), organisme, per_internet: bool, puntuacio}]`, con un máximo de 5 resultados.
- La `puntuacio` va de 0 a 1. El agente deriva a una persona si el primer resultado baja de un umbral; documenta cuál es.

**`ver_tramit({id, idioma?})`**: devuelve la ficha recortada.
- `{id, titol, que_es, a_qui_va_dirigit, modalitats: [{codi, titol, terminis, taxes, canals: {internet_url?, presencial?, telefon?}}], silenci: [{valor, font}], url_fitxa, actualitzat}`.
- Los requisitos y los documentos **no** van aquí: tienen su propia herramienta.

**`checklist_documents({id, modalitat?, situacio?})`**:
- Para los trámites curados devuelve `[{document, obligatori, condicio?, font_camp}]`.
- Para los no curados devuelve el texto en bruto recortado, con `curat: false`.

**`oficines_properes({tipus: 'treball'|'registre'|'oac', municipi? , lat?, lon?, max?=3})`**:
- Devuelve `[{id, nom, adreca, municipi, telefon?, horari?, distancia_km?}]`.
- Para la distancia usa la fórmula de haversine con las coordenadas de 8gmd.

### Formulario: semirreal y simulado

**`esquema_formulari({id})`**:
- Devuelve los campos curados: `[{camp, etiqueta, tipus: 'text'|'dni_nie'|'data'|'telefon'|'codi_postal'|'import'|'opcio', obligatori, opcions?}]`.
- Si el trámite no está curado, devuelve `FORA_ABAST`.

**`validar_formulari({id, dades})`**: simulada y determinista. Devuelve `{ok, falten: [camp], errors: [{camp, motiu}]}`.
- **DNI:** 8 dígitos más letra, donde la letra es la posición `n mod 23` de `TRWAGMYFPDXBNJZSQVHLCKE`.
- **NIE:** la inicial X, Y o Z vale 0, 1 o 2, y se sigue la misma regla.
- **Fechas:** tienen que ser válidas y no futuras si son de nacimiento.
- **Teléfono español:** 9 dígitos.
- **Código postal:** de 08000 a 08999, de 17000 a 17999, de 25000 a 25999 o de 43000 a 43999. Si no, aviso: no es de Cataluña.

**`presentar_sollicitud({id, dades, confirmat})`**:
- Si `confirmat !== true`, devuelve `CONFIRMACIO_REQUERIDA`.
- Si no pasa la validación, devuelve `DADES_INVALIDES`.
- Si todo va bien, guarda una solicitud en el estado y devuelve `{numero_registre, data, estat: 'presentada', simulat: true, canal_real, propers_passos: [...]}`.
- `numero_registre` es determinista a partir de la semilla y un contador, por ejemplo `RGC-2026-000123`.

### Cita y seguimiento, simulados

**`disponibilitat_cita({oficina_id, des_de?})`**:
- Devuelve hasta 5 franjas `[{franja_id, data, hora}]` en días laborables, de 9:00 a 14:00.
- Las genera de forma determinista a partir de la semilla de la sesión.

**`reservar_cita({oficina_id, franja_id, nom, telefon, motiu, confirmat})`**:
- Exige `confirmat` y valida el teléfono.
- Devuelve `{codi_cita, oficina, data, hora, simulat: true, canal_real: 'gen.cat/citaprevia'}`.
- La franja reservada deja de estar disponible.

**`estat_expedient({numero_registre})`**:
- Busca en el estado de la sesión y en los fixtures.
- Devuelve `{estat, data_estat, propera_accio, termini_resolucio}`.
- Los estados pasan por una máquina fija: `presentada → en_tramit → requeriment_esmena → en_tramit → resolta_favorable | resolta_desfavorable`. El fixture define en qué estado está cada expediente.

### Derivar a una persona

**`derivar_a_huma({motiu: 'peticio_usuari'|'fora_abast'|'crisi'|'errors_reconeixement'|'dades_invalides'|'verificador'|'altre', resum})`**:
- Devuelve `{derivat: true, cua, temps_espera_estimat, simulat: true}`.
- En el estado queda anotado el motivo y el resumen.

## Estado por sesión

```ts
type Estat = {
  sollicituds: Sollicitud[];        // {numero_registre, tramit_id, dades, data}
  cites: Cita[];                    // {codi_cita, oficina_id, franja_id, nom, telefon, motiu}
  expedients: Expedient[];          // {numero_registre, estat, historial[]}
  validacions: Validacio[];         // última validación por trámite
  derivacions: Derivacio[];         // {motiu, resum, ts}
};
```

- **Dónde vive.** El estado se guarda en memoria, en un `Map<session, Estat>`, y caduca a las 2 h sin actividad. No hace falta base de datos.
- **Fixtures.** Están en `mcp/fixtures/*.json` y llevan expedientes, citas ocupadas y semilla. Son necesarios para tareas como «vull saber com va la meva sol·licitud de la RGC».
- **Datos personales.** Los DNI se enmascaran en el log y en los eventos SSE, por ejemplo `4*****21X`. En `/admin/:session/state` van completos, porque el benchmark los necesita.

## Fases

El MCP **lista todas las herramientas**. Filtrar por fase lo hace el orquestador del agente, no el MCP, porque forma parte de la ablación del benchmark.

Cada herramienta lleva su fase en `annotations`, como `_meta.fase: 'descobrir'|'formulari'|'cita'|'seguiment'|'sempre'`, para que el orquestador filtre sin listas duplicadas.

## Calidad y entrega

- **Tests con `vitest`:**
  - **Por herramienta:** un caso feliz, un `NO_TROBAT` y un `DADES_INVALIDES`.
  - **DNI/NIE:** que la letra sea correcta y que una incorrecta se rechace.
  - **`CONFIRMACIO_REQUERIDA`:** que salte cuando falta la confirmación.
  - **Estado:** reset, presentar, leer el estado y comprobar que la cita reservada desaparece.
  - **Sesiones:** que dos sesiones no se mezclan.
- **`pnpm smoke`:** arranca el servidor y llama por MCP real (`tools/list` más una llamada a cada herramienta) contra el snapshot.
- **`mcp/README.md`** explica cómo arrancarlo, cómo conectar un cliente a `http://host:PORT/mcp/<session>` y qué variables usa: `PORT`, `MCP_SNAPSHOT` y `MCP_ADMIN_TOKEN`.
- **`mcp/schemas.json`** se genera desde los esquemas zod y contiene los esquemas de entrada y salida de cada herramienta. El benchmark y el agente lo importan, así que es el contrato.

## Hitos

| Fecha | Entrega |
|---|---|
| 27/11 | `pnpm snapshot`, el servidor con las 4 consultas reales y tests sobre el snapshot |
| 28/11 | Formulario, cita, seguimiento y derivación simulados; estado por sesión, `/admin`, `/events`, fixtures, `schemas.json` y `pnpm smoke` |
| Durante el hack | Discapacidad (8726) y el adaptador municipal del AOC |

## Reglas de trabajo

- Trabaja en una rama propia, como `mcp/base`, y abre un PR contra `main`. No hagas commits directamente en `main`.
- Si tienes que cambiar el contrato (nombres de herramientas, argumentos o forma de la salida), cambia `schemas.json` en el mismo PR y avisa: dependen de él el benchmark y el agente.
- Nada de credenciales en el repo. `MCP_ADMIN_TOKEN` va en `.env`, que está en `.gitignore`.
