# Digui: l'agent telefònic del 012

Projecte de l'[Aina Hack 2026](docs/ainahack.md) (Barcelona, 11 i 12 de desembre de 2026).

Digui és un agent de veu que atén les trucades del 012. Entén català i castellà, acompanya el ciutadà pas a pas en un tràmit de la Generalitat consultant un MCP de tràmits i, quan no ho pot resoldre, passa la trucada a una persona amb el context ja recollit. El model és **salamandra-7b-fc**, del Projecte Aina, amb un LoRA entrenat per nosaltres.

- **Per què:** el 012 va atendre 2.322.402 trucades el 2025, el màxim des del 2017. Cada trucada costa uns 6,2 €. Amb Digui, el cost de GPU és d'uns 0,05 € per trucada.
- **Què mesurem:** un benchmark propi amb un ciutadà simulat i un conjunt de test segellat, per decidir amb dades quin model fem servir.

## Com funciona

```
telèfon (μ-law 8 kHz)
  → VAD i detecció de torn → Whisper ca 3370h → regles de crisi
  → agent: salamandra-7b-fc + LoRA v2, amb orquestrador i verificador ⇄ MCP de tràmits
  → normalitzador (xifres, DNI, IBAN…) → OmniVoice (Matxa de reserva) → telèfon

consola de l'operador: transcripció en directe, eines, avisos i botó «Passa a una persona»
```

- **Orquestrador:** dona a l'agent només les eines de cada fase i no deixa enviar res sense la confirmació del ciutadà.
- **Verificador:** revisa cada frase abans de dir-la: ni xifres sense font ni promeses d'elegibilitat.
- **Teclat:** el DNI/NIE, el codi postal i l'IBAN es poden teclejar (DTMF), i la lletra del DNI es comprova.
- **Crisi:** si detecta risc (suïcidi, violència, emergència), dona el telèfon que toca (112, 024, 016) i deriva.

Detall a [docs/voz.md](docs/voz.md) i [docs/plan.md](docs/plan.md).

## Components del Projecte Aina

| Peça | Model |
|---|---|
| LLM de l'agent | `salamandra-7b-fc` (BSC) amb el nostre LoRA v2 |
| Reconeixement de veu | `BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h` |
| Veu de reserva | Matxa-TTS v2 (BSC) |
| També avaluats | `ALIA-40b-fc`, `salamandra-7b-instruct` i `salamandra-2b-instruct` |

## Resultats

Test segellat: 66 tasques de lectura i gestió més 10 de transferència a un tràmit que el LoRA no ha vist, 4 execucions per tasca. La regla de decisió es va fixar abans d'obrir el test.

| Model | Encert al test | Primera frase (p50) |
|---|---:|---:|
| **salamandra-7b-fc + LoRA v2 + verificador (Digui)** | **67,4 %** | **674 ms** |
| mistral-small-3.2 + orquestrador (el millor model obert) | 62,1 % | 3.722 ms |
| qwen3.5-4b + orquestrador | 53,0 % | 809 ms |
| salamandra-7b-fc sense LoRA, amb verificador | 32,6 % | 892 ms |
| claude-haiku-5-5 (model frontera, 1 execució) | 71,2 % | — |
| gpt-6.2-sol (model frontera, 1 execució) | 62,1 % | — |

- El LoRA suma **+35,5 punts** a salamandra-7b-fc (IC 95 %: 25,3 a 46,1). En el tràmit que no havia vist, passa del 20 % al 60 %.
- Davant de mistral-small-3.2, la diferència és de +4,9 punts (IC 95 %: −3,3 a 12,8). Segons la regla, guanya Salamandra, i a més respon 5 vegades més de pressa.
- **Càrrega:** 2 trucades simultànies per A100 durant 10 minuts, amb p95 de 1.055 ms fins al primer àudio i cap error. Això surt a **0,047 € per trucada** (només GPU, sense TTS ni telefonia).

Totes les xifres, amb el job i el fitxer d'on surten, són a [docs/cifras.md](docs/cifras.md).

## Estructura del repositori

| Ruta | Què hi ha |
|---|---|
| `gencat/voz/` | L'agent telefònic: pipeline de Pipecat, agent, veus, normalitzador, crisi, teclat, interrupcions, consola i les pàgines `/telefon`, `/consola` i `/prova` |
| `gencat/telefon_mcp.py`, `telefon_dades.py`, `telefon_estat.py` | MCP del telèfon: 9 eines, estat per sessió i tràmits simulats ([contracte](docs/mcp.md)) |
| `gencat/mcp_server.py` i la resta de `gencat/` | MCP de Gencat (68 eines de només lectura sobre fonts públiques) i motor de text (`engine.py`, `retrieve.py`, `server.py`) |
| `gencat/synth.py`, `build_sft.py`, `train_lora.py`, `merge_lora.py` | Dades sintètiques i entrenament del LoRA |
| `eval/bench/` | Benchmark: tasques (el test va xifrat), ciutadà simulat, puntuació i estadística |
| `eval/voz/`, `eval/carga/`, `eval/tts/`, `eval/asr/` | Proves de punta a punta de la trucada, càrrega per GPU, comparativa de veus i ASR en canal telefònic |
| `eval/check_*.py`, `eval/audit_*.py` | Comprovacions de cada font del MCP de Gencat |
| `mn5/` | Jobs de MareNostrum 5: servir models, benchmark, LoRA i càrrega ([guia](mn5/README.md)) |
| `web/` | Deck del pitch (Next.js) amb la consola en directe ([guia](web/README.md)) |
| `data/` | Catàleg, tràmits curats, fixtures del benchmark i manifestos dels snapshots |
| `tests/` | Tests unitaris i d'integració |
| `docs/` | Documentació ([índex](docs/README.md)) |

## Posada en marxa

Cal Python 3.12 amb [uv](https://docs.astral.sh/uv/). Per al deck, Node amb pnpm. Per al model real, una GPU (nosaltres fem servir MareNostrum 5).

```sh
uv sync --extra voz                                      # dependències, amb les de veu
uv run python -m gencat.snapshot                         # còpia del catàleg de dades obertes
uv run python -m gencat.catalog                          # → data/build/catalog.json
uv run python -m unittest discover -s tests              # tests
uv run --extra voz python -m eval.voz.e2e_local --out out/e2e   # una trucada de prova en CPU (~2 min)
```

`test_mcp_integration` i `test_telefon_mcp` necessiten el snapshot complet del 26/11 amb dos conjunts de dades més: vegeu [docs/mcp-gencat.md](docs/mcp-gencat.md#phone-mcp-gencattelefon_mcp).

- **API i xat de la plataforma de l'Aina Hack** (la clau no és al repo; copieu `aina.env.example` a `aina.env`): `aina.env` i `gencat/aina_api.py`, detall a [docs/aina-api.md](docs/aina-api.md).
- **Trucada amb el model real** (`/prova`, `/telefon` i `/consola`): [docs/voz.md](docs/voz.md).
- **Deck:** `cd web && pnpm install && pnpm dev`.
- **Presentació final:** `presentacio/diuclar.html`. Els vídeos (`presentacio/media/*.mp4`) no són al repo per mida; la presentació amb vídeos és a https://nicorosaless.github.io/diuclar/slides/.
- **MCP de Gencat i motor de text:** [docs/mcp-gencat.md](docs/mcp-gencat.md).

## Dades i llicències

- Dades: [Tràmits de la Generalitat de Catalunya](https://analisi.transparenciacatalunya.cat/resource/mpt8-vn6c.json) i altres conjunts de dades obertes de la Generalitat, amb la llicència oberta d'ús d'informació – Catalunya.
- Veus de referència d'OmniVoice: OpenSLR 69, CC BY-SA 4.0 (crèdits a `gencat/voz/veus/`).
