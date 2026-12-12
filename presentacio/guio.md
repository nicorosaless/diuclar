# Guió del pitch · 1:45

Va després del vídeo (1:16) i abans de la demo. Parla una sola persona. La presentació és
[diuclar.html](diuclar.html).

## Com es fa servir

- **Fletxes o espai:** canvien de pàgina.
- **N:** mostra el guió de la pàgina i quan ha d'acabar.
- **T:** mostra el cronòmetre. Comença a comptar en sortir de la portada i es posa vermell en passar d'1:45.
- **F:** pantalla completa. **Inici:** torna a la portada i posa el cronòmetre a zero.
- **Demo gravada:** obre `diuclar.html?demo=video`. L'última pàgina anuncia el vídeo de la demo en lloc de la trucada en directe.

La portada es queda a la pantalla abans del vídeo. La pàgina de gràcies es queda després de la demo. Cap de les dues compta dins l'1:45.

## El guió

| Pàgina | Temps | Acaba a |
|---|---:|---:|
| 1 · El problema | 12 s | 0:12 |
| 2 · Repte 4 i disseny funcional | 18 s | 0:30 |
| 3 · Disseny tècnic | 18 s | 0:48 |
| 4 · Per què funciona | 25 s | 1:13 |
| 5 · Benchmark | 22 s | 1:35 |
| 6 · Demo | 10 s | 1:45 |

**1 · El problema**

> Avui, sis mil persones trucaran al 012. Les atenen 350 agents, a sis euros la trucada. I a les deu de la nit, o en festiu, no contesta ningú.

**2 · Repte 4 i disseny funcional**

> És el repte 4: preguntar dades públiques en català. Nosaltres ho fem per telèfon. Truques, parles, i Diuclar respon en un segon. Si el talles, calla. I si vols una persona, li passa la trucada amb tot el context.

**3 · Disseny tècnic**

> Per dins, tot passa a la mateixa trucada. Whisper escolta i Salamandra decideix: dos models del Projecte Aina. Abans de parlar, un verificador revisa la resposta: Diuclar orienta, no tramita. I la veu, Vermut, està entrenada amb dades d'Aina.

**4 · Per què funciona**

> Per què funciona? Primer, un MCP sobre l'API de la Generalitat: l'agent no recorda, consulta. Després, un sistema d'avaluació: trucades senceres amb un ciutadà simulat. Les converses que aproven es converteixen en dataset: 380. I amb elles entrenem un LoRA, un ajust petit sobre Salamandra, en vint minuts.

**5 · Benchmark**

> El resultat: Salamandra passa del 33 al 67 per cent en un test segellat, obert una sola vegada. Amb set mil milions de paràmetres iguala o supera models fins a cinc vegades més grans, i queda a quatre punts del millor model tancat. Zero enviaments sense confirmar. I costa dos cèntims per trucada.

**6 · Demo**

> Prou diapositives. Truquem.

Amb la demo gravada: «Prou diapositives. Mireu la trucada: és la demo, gravada.»

## D'on surt cada xifra

| Xifra | Font |
|---|---|
| 6.363 trucades al dia | 2.322.402 trucades el 2025, entre 365 dies ([plan.md](../docs/plan.md)) |
| 350 agents | Nota del Govern, novembre del 2026 ([plan.md](../docs/plan.md)) |
| 22:00 i festius | Feiners de 8 a 22 h; dissabtes i diumenges de 9 a 20 h; festius tancat ([gencat](https://web.gencat.cat/ca/inici/actualitat/noticies/2026/11/el-012-allarga-l-horari-i-ara-tambe-aten-els-caps-de-setmana)) |
| 6,2 € per trucada | Contracte del 2026, 16,78 M€, per uns 2,7 M de trucades ([carga.md](../docs/carga.md)) |
| 674 ms i p95 d'1,43 s | Primera frase del model al test; primer àudio amb OmniVoice a la mateixa H100 ([cifras.md](../docs/cifras.md)) |
| 9 eines | MCP telefònic ([mcp.md](../docs/mcp.md)) |
| 76 trucades de test | 66 tasques de test i 10 d'un tràmit que el LoRA no va veure ([cifras.md](../docs/cifras.md)) |
| 380 converses | Mestres Qwen 3.5 4B i Mistral Small 3.2, només les aprovades ([cifras.md](../docs/cifras.md)) |
| 22 minuts | Job 49463313 a MareNostrum 5, una H100 ([cifras.md](../docs/cifras.md)) |
| 32,6 % → 67,4 % | Salamandra 7B FC amb verificador, sense i amb el LoRA v2 ([cifras.md](../docs/cifras.md)) |
| 0 enviaments sense confirmar | Columna «Sin confirmar» del guanyador ([cifras.md](../docs/cifras.md)) |
| 0,02 € per trucada | H100 llogada, 8 trucades alhora, sense veu sintètica ni telefonia ([carga.md](../docs/carga.md)) |

## El que cal saber si pregunten

- **Vermut no és un model d'Aina.** És un ajust de Fun-CosyVoice3 fet per Fabrício Carraro amb dades d'Aina (ParlamentParla v3 i LaFresCat) i Glissando-ca. La llicència és CC BY-NC-SA.
- **La mida de Claude Haiku 5.5 no és pública.** Els 150 mil milions són una estimació nostra. Les externes van de 50 a 500 mil milions.
- **Haiku per API surt més barat per trucada** (uns 0,004 €, estimat) que la nostra GPU. La comparació de cost de la pàgina 5 és amb el 012, no amb Haiku.
- **El 0,09 € amb veu** es va mesurar amb OmniVoice. Per a Vermut assumim el mateix cost; no l'hem mesurat.
- **La diferència amb Mistral Small no és concloent** (+4,9 punts, IC del 95 % de −3,3 a 12,8). Per això el guió diu «iguala o supera».
- **«Respon en un segon»** surt de les mesures amb OmniVoice. La latència amb Vermut no està mesurada.
