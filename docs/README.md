# Documentació

Índex dels documents del projecte. Els documents de treball són en castellà. Les referències tècniques del motor de text i de MN5 són en anglès.

## Context

| Document | Què hi ha |
|---|---|
| [ainahack.md](ainahack.md) | Bases, dates i reptes de l'Aina Hack 2026 |
| [ainakit.md](ainakit.md) | Guia pràctica de l'Aina Kit: models i recursos del Projecte Aina |
| [aina-api.md](aina-api.md) | **Credencials** de l'API i del xat de la plataforma de l'Aina Hack (equipo10), models i com cridar-los |
| [aina-hack-guia-models.html](aina-hack-guia-models.html) | Guia oficial dels models de la plataforma (s'obre al navegador) |

## Plans

| Document | Què hi ha |
|---|---|
| [plan.md](plan.md) | Pla de l'agent telefònic: idea, prioritats, arquitectura, salvaguardes i business case |
| [plan-trabajo.md](plan-trabajo.md) | Pla de treball del 26/11 al 12/12, per fronts i per persones |
| [plan-inicial.md](plan-inicial.md) | Primer pla de l'assistent de text (25/11). Només és històric |

## Agent telefònic i veu

| Document | Què hi ha |
|---|---|
| [voz.md](voz.md) | La trucada amb Pipecat: peces, com provar-la, demo (`/telefon` i `/consola`), interrupcions i configuració |
| [design.md](design.md) | **Sistema de disseny**: Eixam (gencat) aplicat a la consola de l'operador; colors, tipus, components i redacció |
| [tts.md](tts.md) | Comparativa de veus en català i per què OmniVoice |
| [mcp.md](mcp.md) | Contracte del MCP del telèfon (`gencat.telefon_mcp`) |

## Benchmark, models i cost

| Document | Què hi ha |
|---|---|
| [cifras.md](cifras.md) | **Totes les xifres del pitch**, cadascuna amb el job i el fitxer d'on surt |
| [benchmark.md](benchmark.md) | Disseny del benchmark: tasques, ciutadà simulat, puntuació, estadística, models i regles de decisió |
| [carga.md](carga.md) | Trucades simultànies per GPU i cost per trucada |
| [results.md](results.md) | Avaluació del motor de text amb Salamandra (25 i 26/11) |

## MCP de Gencat i motor de text

| Document | Què hi ha |
|---|---|
| [mcp-gencat.md](mcp-gencat.md) | Referència: posada en marxa, les eines del MCP de Gencat, configuració del MCP del telèfon i mòduls |
| [architecture.md](architecture.md) | Flux d'una petició al xat web, fonts i observabilitat |
| [mcp-coverage.md](mcp-coverage.md) | Cobertura del MCP de Gencat: inventari de fonts i auditoria |

## Fora de `docs/`

- [mn5/README.md](../mn5/README.md): com fem servir MareNostrum 5 (accés, jobs i benchmark).
- [web/README.md](../web/README.md): el deck del pitch.
- [gencat/voz/veus/README.md](../gencat/voz/veus/README.md): origen i llicència de les veus.
