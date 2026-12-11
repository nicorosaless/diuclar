# Text assistant and Gencat MCP

> Technical reference for the text engine and the two MCP servers. It was the repository README until 11/12/2026; the project overview is now the [README](../README.md). Run every command from the repository root.

This is the conversation engine for the "America.gov for Gencat" assistant, and later for the 012-style phone agent. A citizen writes a question in Catalan or Spanish. The web app routes it to public data and tools, or uses Salamandra to plan a search, select official evidence and compose an answer. It returns:

- **the next step:** the right tràmit, modalitat and step, such as applying, checking the status, the documents needed, an appeal, or when they'll get an answer;
- **or one clarifying question**;
- **or a handoff**, when the matter belongs to another administration (DNI, SEPE, Seguretat Social, the ajuntament…), is out of scope, or is a crisis.

The spoken answer is one or two short sentences that can be read aloud. Source links come from official records and public pages. The catalogue engine checks numbers against the retrieved evidence.

See the [current architecture](architecture.md) and [Salamandra evaluation results](results.md).

## Quick start (laptop)

```sh
uv sync                                   # Python 3.12 env
./setup.sh                                # Salamandra 7B Instruct (GGUF Q5) into Ollama
python -m gencat.snapshot                 # frozen copy of the open-data catalogue (mpt8-vn6c)
python -m gencat.catalog                  # → data/build/catalog.json (tràmit → modalitat → pas)
python -m gencat.cli --debug              # talk to it
uvicorn gencat.server:app --port 8080     # HTTP API for the phone agent / web UI
python eval/run.py --name my-run          # score the 40 hand-labelled conversations
```

Choose the model with `GENCAT_LLM`. Use `ollama:<model>`, or `openai:<base_url>|<model>` for any vLLM server, for example a fine-tuned model on MN5. The planner uses `GENCAT_PLANNER_LLM` if set, then `GENCAT_MCP_LLM`, then the answer model. Choose the retriever with `GENCAT_EMBEDDER`; the default is `bge-m3`.

## Municipal discovery

The conversational engine checks a local index when the question names a municipality and matches a published local service. It can also search for official public pages when it needs broader coverage. The snapshot combines visible records in the [AOC e-TRAM catalogue](https://dadesobertes.seu-e.cat/api/aoc/action/package_show?id=cataleg-tramits-plataforma-etram2) with service pages from the municipal sitemaps configured in `gencat/municipal_index.py`. It links to the official record and shows multiple options when the best matches are tied.

Refresh the snapshot with `uv run python -m gencat.municipal_index` and restart the assistant. The snapshot records a source URL for each entry.

## Gencat MCP

Run `uv run python -m gencat.cli --mcp` to ask Salamandra questions using the MCP. Add `--debug` to see the actual tool calls. The client starts its own local stdio server and uses the model configured by `GENCAT_LLM`. For example, ask “Segons Optimot, com es diu «escoba» en català?” or “Per al tràmit 11090, quina és la pàgina concreta per fer-lo a Abella de la Conca?”. Use a blank line to leave the chat.

The read-only MCP server searches the official procedures catalogue and public Generalitat sites. It can also point to the responsible administration when a service belongs elsewhere.

| Tool | Returns |
|---|---|
| `cercar_gencat(q, web?, tramit_id?)` | The entry point for public questions. Returns procedure candidates, an official service, relevant webpages, a handoff, or an explicit request for more context. Supply `tramit_id` for a follow-up about a selected procedure. |
| `buscar_tramit(q)` | Up to five procedure candidates from the local catalogue. Accepts an exact ID or published title as well as a natural-language query. The score describes ranking within that query. |
| `ver_tramit(id, modalitat?)` | Official record, link and available variants. Pass a variant number from `modalitats[].n` for documents, requirements and detailed step channels. A record with one variant includes that detail by default. When a catalogue channel URL is missing, `canals_revisats` gives its audit outcome and any links recovered from the publisher. |
| `cercar_dades_obertes(q?, inici?, limit?)` | Search or enumerate published open datasets, with field names, last data update and API links. |
| `consultar_dades_obertes(dataset, camps?, filtres?, inici?, limit?, q?, ordenar_per?, descendent?, camp_data?, data_des_de?, data_fins?)` | Search published rows by text, combine exact filters and inclusive date ranges, select columns and page through results sorted by a chosen field. |
| `consultar_tramit_municipal(id, municipi)` | Resolve the official municipal selector to the town-specific procedure or council website. |
| `consultar_oac_mobil(q, dia?)` | Look up published mobile-office visits by town and date, including hours and street address. |
| `consultar_cultura(mode?, municipi?, q?, tipus?, detall?, des_de?, fins_a?, inici?, limit?)` | Find cultural facilities, archives, heritage libraries and Visitmuseum opening hours and tariffs. |
| `consultar_centres_salut(mode?, municipi?, q?, tipus?, inici?, limit?)` | Find public health facility records, authorised pharmacies and dental clinics. Open the official channels for CAP assignment, appointments, CUAP listings and pharmacy duty schedules. |
| `consultar_normativa(mode?, q?, referencia?, numero_dogc?, dia?, eli?, data_versio?, article?, inici?, limit?)` | Search indexed norms, retrieve DOGC issue contents by number or date, or read a dated consolidated provision from the Portal Jurídic. |
| `cercar_dogc(q?, mode?, filtres?, cataleg?, numero_suplement?, idioma?, text_integre?, ordre?, inici?, limit?)` | Search DOGC publications across issues, look up filter codes, or find the public notification supplement. |
| `consultar_biblioteques(mode?, municipi?, q?, grup?, id_atena?, operacio?, detall?, pagina?, inici?, limit?)` | Find libraries and published hours, search Atena, check copy status, or open borrowing and account services. |
| `consultar_transit_viari(mode?, carretera?, municipi?, tipus?, pk?, dia?, vehicle?, inici?, limit?)` | Find SCT road incidents, camera image links and published freight restriction documents. |
| `consultar_habitatge(mode?, municipi?, q?, tipus_oficina?, pagina?, id_anunci?, incloure_tancats?, inici?, limit?)` | Find housing offices, HPO proceedings and notices, municipal register routes and published rent-zone lists. |
| `consultar_consum(mode?, municipi?, q?, sector?, tipus?, pagina?, inici?, limit?, any?, setmana?, pais_notificador?, risc?, idioma?, referencia?, des_de?, fins_a?, categoria_id?, organ_id?)` | Find consumer offices, arbitration memberships and dispute-resolution bodies, and search food, pharmaceutical and product safety notices. |
| `consultar_drets_passatgers(mode?, incidencia?, operador?, q?, dia?, inici?, limit?)` | Find passenger complaint channels, Rodalies delay certificates and published Transport Arbitration Board awards. |
| `consultar_tmobilitat(mode?, titol?, zones?, perfil?, any?, municipi?, desti?, servei?, parell?, ambit?, inici?, limit?)` | Read ATM fares, official zone calculators, recharge points and tariff notices for Barcelona, Girona, Lleida and Camp de Tarragona. |
| `consultar_universitats(mode?, q?, universitat?, municipi?, codi?, any?, convocatoria?, assignacio?, inici?, limit?)` | Read published university cutoffs, initial offer sizes, assignment documents and application calendars. |
| `consultar_educacio(mode?, municipi?, centre?, q?, nivell?, fase?, curs?, inici?, limit?)` | Read the school directory, initial seat offers and the published pre-enrolment calendar. |
| `consultar_aire(municipi?, estacio?, contaminant?, mode?, dia?, inici?, limit?)` | Read the Generalitat air-quality index and dated automatic or manual station measurements. |
| `consultar_ajuts(mode?, q?, codi?, ens?, obertes?, detall?, inici?, limit?)` | Locate grant calls and application links in CIDO, read RAISC call records, or aggregate published awards for an exact code. |
| `consultar_contractacio(mode?, q?, codi?, organ?, cpv?, en_termini?, detall?, fase?, inici?, limit?)` | Search tender notices, deadlines, linked specifications, contract execution, registry and procurement plans. |
| `consultar_fgc_temps_real(mode, estacio?, ruta?, llengua?, inici?, limit?)` | Read published FGC service notices, predicted departures, and vehicle positions or occupancy. |
| `consultar_fgc(estacio, dia?, des_de?, limit?)` | Read scheduled FGC times by station, line and direction from the publisher’s daily feed. |
| `consultar_moute(mode, …)` | Plan journeys and open shareable Mou-te searches. Read stops, lines, departures, operator alerts, passenger reports, notices, park-and-ride capacity and live occupancy status. |
| `consultar_mapa_moute(mode, …)` | List published Mou-te map layers, read features by layer and area, check a point against the Mou-te ZBE layer, or find transport customer offices and their services. |
| `consultar_cartografia(mode, …)` | Query public WFS layers for protected areas, habitats, fauna, flora, ecological connectivity and other themes. Check the dated availability audit for every advertised layer in the supported services. |
| `consultar_fauna(mode, …)` | Search protected and threatened species, wildlife centres and authorised collection clinics, or get official guidance for an injured animal. |
| `consultar_caca(mode, …)` | Find mapped hunting areas, published batuda notices, season resolutions, permit deadlines and draw or auction announcements. |
| `consultar_activitat_ambiental(mode, …)` | Find industrial inspection reports and environmental decisions, mapped PRTR establishments, and historical emissions and waste transfer data. |
| `consultar_avaluacio_ambiental(mode, …)` | Search the public environmental assessment bank, find consultation deadlines and case documents, and explore the historical and pending-DOGC indexes. |
| `consultar_entitats_ambientals(mode, …)` | Search environmental nonprofits by place and topic, or find RECMA records, filter by published scope and check technical annexes. |
| `consultar_certificacions_ambientals(mode, …)` | Find EMAS organisations and declarations, search Ecolabel and Distintiu catalogues, and open published criteria and application guidance. |
| `consultar_acords_climatics(mode, …)` | Find climate agreement reports, guidance and downloads, or calculate transport emissions and electricity use from the official annex. |
| `consultar_compensacio_emissions(mode, …)` | Check voluntary carbon credit pools, search project and purchase records, and find official calls and purchase guidance. |
| `consultar_seus_judicials(mode, …)` | Find judicial units, municipal justice offices and published civil-registry or apud acta appointment channels. |
| `consultar_serveis_mediacio(mode, …)` | Find legal and mediation orientation offices, search published mediation registers, and reach victim support and the MASC map. |
| `consultar_planejament(mode, …)` | Look up zoning, search the planning register, or retrieve official document, printable-map and GIS download links. |
| `consultar_accio_comunitaria(mode, …)` | Find community programmes and facilities, including Òmnia, civic centres, social-affairs offices and volunteer points. Inspect alternatives for unavailable map layers. |
| `consultar_activitats_civiques(mode, …)` | Search civic-centre activities and venues, read schedules, and find official pre-enrolment links when the published window is open. |
| `consultar_voluntariat(mode, …)` | Search public volunteering proposals, campaigns, entities, the official entity census, the civil-protection register, training, the VxL collaborator directories, and the environmental activity agenda and archive. |
| `consultar_proteccio_civil(mode, …)` | Read published CECAT phases, municipal planning obligations and plan records, historical totals, and Pla Alfa municipal levels and access-closure layers. |
| `consultar_inundacions(mode, …)` | Locate INUNCAT priority points, check published flood cartography and return-period layers, and read ACA river sensor observations and historical records. |
| `consultar_pesca_continental(mode, …)` | Find controlled fishing stretches, catch-and-release stretches and refuges by published code, name or proximity. Read seasonal regulations and find official licence and permit routes. |
| `consultar_meteocat(mode, …)` | Read weather warnings, territorial, mountain, beach and offshore forecasts, UV index, the latest XRAD timestamp and sample image, recent lightning detections, XEMA observations and the municipal climate atlas. |
| `consultar_platges(mode, municipi?, q?, dia?, inici?, limit?)` | Read today’s or archived beach flags, published services and lifeguard schedules, and annual ACA bathing-water classifications. Open PlatgesCat for current sampling results and advisories. |
| `consultar_energia(mode, …)` | Search energy certificates, charging infrastructure and recent connector status, municipal electricity and gas statistics, and self-consumption installations. |
| `consultar_residus(mode, …)` | Look up disposal guidance, recycling centres, waste plants, LER codes, NIMA records, accredited laboratories and control entities, professional registers, SRAP schemes, excavated-material destinations, municipal statistics and the SDR transport-document calculator. |
| `consultar_aigua(mode, lloc?, dia?)` | Read published drought status changes by municipality or dated reservoir levels in the internal basins. |
| `consultar_ocupacio_publica(mode?, q?, fase?, vigents?, llengua?, inici?, limit?)` | Find public employment calls, their published application periods and phase links, temporary offers, past exams, syllabuses and mobility processes. |
| `consultar_esport(q, inici?, limit?)` | Find census facilities by municipality and primary sport, or list all facilities in a town. |
| `consultar_registres_esportius(mode?, q?, registre?, municipi?, comarca?, tipus?, modalitat?, codi_postal?, professio?, codi?, estat_ropec?, inici?, limit?)` | Search REE entities and ROPEC qualifications, count published ROPEC registrations, or find the official verification and outdoor-census routes. |
| `consultar_tribunal_esport(mode?, any?, expedient?, esport?, materia?, q?, inici?, limit?)` | Discover the published sports tribunal archives and search one year of index entries by case reference, sport, subject, or keywords. |
| `consultar_registres_alimentaris(mode?, q?, rsipac?, rgseaa?, riaac?, municipi?, comarca?, provincia?, clau?, activitat?, sector?, pagina?, ordenar_per?)` | Search public sanitary registrations and activity codes, or look up published RIAAC industry and activity records. |
| `consultar_agricultura(mode, …)` | Check SIGPAC parcels, declared crops, farm, nitrate and irrigation maps, livestock and vineyard registers, and the Agriculture map-layer audit. |
| `consultar_maquinaria_agricola(mode, …)` | Find published ROMA reports, monthly new-tractor counts, county equipment inspection totals and ITEAF stations. |
| `consultar_sanitat_vegetal(mode, …)` | Find monthly and local plant-health notices, regional station contacts, ROPVEG operators and registered plant-defence associations. |
| `consultar_roesp(mode, …)` | Search the public pesticide establishments register by company, registration number or the publisher’s categories. |
| `consultar_boscos(mode, …)` | Look up public forests, forestry plans, ADF areas, timber lots, drove-road maps and classifications, and historical wildfires. |
| `consultar_equipaments(municipi, cerca?, inici?, limit?)` | Search the Generalitat’s municipal directory for addresses, public contact details and publisher notes. |
| `consultar_butlletins(q?, inici?, limit?)` | List or search selectable newsletters and open the matching choice in the official subscription form. |
| `consultar_optimot(q, mode?, pagina?)` | Search the official language service, including verb forms and Spanish–Catalan lookup. Each match identifies its dictionary or source. |
| `consultar_serveis_digitals(q?, operacio?, acces?, inici?, limit?)` | Find official electronic-government operations with the documented access requirement and execution verification status. |
| `explorar_directori(font?, inici?, limit?, amb_formulari?, estat_lectura?, requereix_identificacio?)` | Browse the saved public directories. Pass a returned source URL to enumerate its destinations. Use `seguent` as the next offset. Set `amb_formulari=true` for destinations where the audit found HTML form controls. |
| `llegir_pagina(url, q?, pagina_pdf?, inici_text?)` | Ranked onward links, embedded services, visible form fields and public excerpts from official HTML and text PDFs, with retrieval time. Select any numbered PDF page and follow its text offsets. Reads the Rodalies notices feed and Meteocat's dated municipal forecast tables at their service URLs. |

Catalogue results include the dataset URL, snapshot date and licence. Source text is in its published language. The first natural-language procedure search loads the configured embedding model and builds its cache if needed. All the tools run independently of Salamandra.

Use public search terms and keep personal identifiers out of tool calls. Set `web=false` for local search. For a personal status, signature, submission or payment, open the official channel returned by the tool and complete the authenticated steps there. See the [coverage design and audit](mcp-coverage.md) for the tested cases and source limits.

Prepare the catalogue with `uv run --locked python -m gencat.snapshot` and `uv run --locked python -m gencat.catalog` if you do not already have a local snapshot. Repeat those commands and restart the server to refresh its data.

For a local MCP client that launches a subprocess, use this stdio configuration. Replace the path with your checkout directory. If the client cannot find `uv` on its PATH, use the absolute path printed by `command -v uv`.

```json
{
  "mcpServers": {
    "gencat": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/ainahack26", "run", "--locked", "python", "-m", "gencat.mcp_server"]
    }
  }
}
```

For Streamable HTTP, run `uv run --locked python -m gencat.mcp_server --transport streamable-http --port 8000` and connect to `http://127.0.0.1:8000/mcp`.

Run the real-client integration checks with `uv run --locked python -m unittest discover -s tests -p test_mcp_integration.py -v`. Run the public-source benchmark and exhaustive catalogue audit with `uv run --locked python eval/run_mcp.py --full`.

## Phone MCP (`gencat.telefon_mcp`)

The phone agent and the benchmark use a separate, smaller server: 9 tools, state per session and simulated submissions and appointments. The contract is [docs/mcp.md](mcp.md); the exact schemas are in `gencat/telefon_schemas.json`.

```sh
uv run --locked python -m gencat.telefon_mcp --port 8010   # serve
uv run --locked python -m gencat.telefon_mcp --smoke       # start, tools/list, one call per tool
uv run --locked python -m gencat.telefon_mcp --bench 16    # 16 parallel sessions, p50/p95 per tool
uv run --locked python -m gencat.telefon_mcp --schemas     # rewrite telefon_schemas.json after a tool change
```

Connect each conversation to its own session: `http://HOST:PORT/mcp/<session>`. The session lives in the URL, so the model never sees it. Before a benchmark run, reset the session with a fixture and read the result afterwards:

```sh
curl -X POST localhost:8010/admin/conv-01/reset -d '{"fixture": "expedients", "seed": 4}'
curl localhost:8010/admin/conv-01/state
curl localhost:8010/admin/conv-01/log            # DNI and IBAN masked; add ?sense_mascara=1 for full values
curl -N localhost:8010/events/conv-01            # SSE: tool_call, tool_result, tool_error, reset
```

| Variable | Default | Effect |
|---|---|---|
| `PORT`, `HOST` | `8010`, `127.0.0.1` | Where it listens. Bind outside loopback only on a private network (Tailscale, the MN5 node). |
| `MCP_ADMIN_TOKEN` | unset | If set, `/admin` and `/events` need `Authorization: Bearer <token>` (`/events` also accepts `?token=`). If unset, they only answer requests from localhost. Keep it in `.env`. |
| `MCP_SNAPSHOT` | the catalogue's snapshot | Snapshot folder, `snapshot-YYYY-MM-DD` or a date. `/health` reports its date and sha256. |
| `MCP_RETRIEVER` | `hybrid` | `hybrid` uses BM25 and bge-m3 and falls back to BM25 with a warning if the embedder cannot load; `bm25` never loads it. |
| `GENCAT_EMBED_DEVICE` | cuda → mps → cpu | Device for bge-m3. Unless set, a full GPU makes it load on the CPU. |
| `GENCAT_EMBED_PATH` | `BAAI/bge-m3` | Local model folder for offline nodes. |
| `GENCAT_EMBED_BACKEND` | `auto` | `auto` uses sentence-transformers if installed, plain transformers otherwise (same vectors). |

The server needs `data/build/catalog.json`, `data/snapshot-2026-11-26/` with `manifest.json`, `8gmd-gz7i.json` and `9p3b-4s2k.json`, `data/curat/` and `data/fixtures/telefon/`. Add the two extra datasets to a snapshot with `uv run --locked python -m gencat.snapshot --date 2026-11-26 --dataset 8gmd-gz7i --dataset 9p3b-4s2k`. The first start writes `data/build/catalog-es.json` (Spanish fichas) from `mpt8-vn6c.json`; copy that file to machines without the full snapshot.

On MN5, run it inside the vLLM container next to the model: `run python3 -m gencat.telefon_mcp --port 8010 &`. `mn5/sync.sh push` copies the files above. Run `run python3 mn5/telefon_deps.py` once to list the pure-Python packages that the container lacks, and install only those into `$WORK/pylib` with `--no-deps`.

## Modules

| Path | What |
|---|---|
| `gencat/snapshot.py` | Downloads a frozen snapshot of the catalogue, with a manifest (date, rows, sha256), following Nico's `docs/mcp.md` convention |
| `gencat/catalog.py` | Repairs the flattened open-data text and rebuilds the tràmit → modalitat → step hierarchy. Each step is tagged `sollicitar`, `estat`, `aportar`, `recurs`… |
| `data/cards.json` | Hand-written cards: cross-cutting Gencat services (status, appointment, idCAT, 012) and other administrations' tasks, used for clean handoffs |
| `gencat/retrieve.py` | BM25 + dense embeddings combined with RRF (ranks merged by reciprocal position), plus synthetic citizen questions per tràmit when available |
| `gencat/tramits.py` | Catalogue search and ficha lookup shared by `mcp_server` and `telefon_mcp` |
| `gencat/telefon_mcp.py`, `telefon_dades.py`, `telefon_estat.py` | Phone MCP: tools and HTTP app; snapshot, validation, offices and slots; per-session state and log |
| `data/curat/`, `data/fixtures/telefon/` | Hand-curated procedures (requirements, documents, form fields with `font_camp`) and benchmark fixtures |
| `gencat/server.py`, `gencat/inspector.py` | Web chat API and architecture trace using the shared automatic router |
| `gencat/engine.py` | Plans searches, tracks conversation context, selects from official evidence and validates the final answer before emitting text |
| `gencat/synth.py`, `gencat/build_sft.py`, `gencat/train_lora.py` | Synthetic training data with labels set by our code, then LoRA fine-tuning of Salamandra (see `mn5/README.md`) |
| `eval/` | Hand-labelled conversations and scoring for the direct engine and the web API (`eval/run.py --server`) |
| `mn5/` | MareNostrum 5 jobs: training-data generation, training, H100 serving |

Data: [Tràmits de la Generalitat de Catalunya](https://analisi.transparenciacatalunya.cat/resource/mpt8-vn6c.json), llicència oberta d'ús d'informació – Catalunya.
