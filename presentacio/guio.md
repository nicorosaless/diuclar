# Guió del pitch · 2:30

Va després del vídeo (1:16) i abans de la demo. Amb una demo d'1:30 com a màxim, tot plegat fa 5:16; el límit és 5:40. Parla una sola persona. La presentació és
[diuclar.html](diuclar.html).

## Com es fa servir

- **Fletxes o espai:** canvien de pàgina.
- **N:** mostra el guió de la pàgina i quan ha d'acabar.
- **T:** mostra el cronòmetre. Comença a comptar en sortir de la portada i es posa vermell en passar de 2:30.
- **F:** pantalla completa. **Inici:** torna a la portada i posa el cronòmetre a zero.
- **Demo gravada:** obre `diuclar.html?demo=video`. L'última pàgina anuncia el vídeo de la demo en lloc de la trucada en directe.

La portada es queda a la pantalla abans del vídeo. La pàgina de gràcies es queda després de la demo. Cap de les dues compta dins els 2:30.

## El guió

| Pàgina | Temps | Acaba a |
|---|---:|---:|
| 1 · El problema | 15 s | 0:15 |
| 2 · Repte 4 i disseny funcional | 20 s | 0:35 |
| 3 · Disseny tècnic | 20 s | 0:55 |
| 4 · Per què funciona | 55 s | 1:50 |
| 5 · Benchmark | 30 s | 2:20 |
| 6 · Demo | 10 s | 2:30 |

**1 · El problema**

> Avui, sis mil persones trucaran al 012. Les atenen 350 agents, a sis euros la trucada. I a les deu de la nit, o en festiu, no contesta ningú.

**2 · Repte 4 i disseny funcional**

> És el repte 4: preguntar dades públiques en català, i nosaltres ho fem per telèfon. Preguntes, i respon en un segon. Si el talles, calla. I si vols una persona, hi entra amb tot el context.

**3 · Disseny tècnic**

> Per dins, Pipecat porta la trucada. Whisper escolta i Salamandra decideix: dos models del Projecte Aina. Un verificador revisa la resposta abans de dir-la. I la veu, Vermut, està entrenada amb dades d'Aina.

**4 · Per què funciona**

> Per què funciona? Quatre peces.
>
> U, el MCP. Quan algú demana el carnet de família nombrosa, Salamandra no respon de memòria: crida una eina, l'API de dades obertes de la Generalitat li torna la fitxa oficial, i això és el que diu.
>
> Dos, l'avaluació: 76 trucades senceres, d'uns sis torns, amb un ciutadà simulat que té nom, ciutat i un objectiu. Corregim el que el model fa, no el que diu: la fitxa correcta, els passos clau, cap xifra inventada, i confirmar abans d'enviar.
>
> Tres, el dataset: dos altres models atenen 720 trucades d'entrenament, passen la mateixa avaluació, i les 380 aprovades són l'exemple que Salamandra imita.
>
> I quatre, el LoRA: amb aquests exemples ajustem Salamandra en vint minuts.

**5 · Benchmark**

> El resultat. A l'eix, el que costa cada trucada; la bola és la mida del model. Salamandra, amb el nostre LoRA, passa del 33 al 67 per cent. El millor model tancat fa 71: ens hi quedem a quatre punts, amb un model vint vegades més petit i per un terç del preu. I GPT, amb menys encert, costa cinquanta vegades més.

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
| 9 eines | 3 de consulta (`buscar_tramit`, `ver_tramit`, `oficines_properes`) i 6 de gestió simulada (formulari, sol·licitud, dues de cita, expedient i traspàs) ([mcp.md](../docs/mcp.md)) |
| API de dades obertes | Dataset «Tràmits de la Generalitat de Catalunya» (`mpt8-vn6c`) a analisi.transparenciacatalunya.cat, més equipaments i catàleg de procediments ([mcp.md](../docs/mcp.md)) |
| 5,8 torns, 4,7 eines, ×4 | Mitjanes per trucada del model guanyador a les 304 execucions del test (76 tasques × 4); cada tasca es repeteix 4 vegades amb un ciutadà simulat diferent ([cifras.md](../docs/cifras.md)) |
| 7.196 trucades corregides | Totes les converses puntuades a MareNostrum 5, entre dev i test i tots els models oberts; no inclou Haiku ni GPT |
| Fitxa 8624 | Títol de família nombrosa; la trucada de la Marta és la tasca `dev-l-01`, del conjunt públic |
| 76 trucades de test | 36 de consulta, 30 de gestió i 10 d'un tràmit que el LoRA no va veure ([cifras.md](../docs/cifras.md)) |
| 720 i 380 converses | Qwen 3.5 4B i Mistral Small 3.2 fan les 180 tasques d'entrenament dues vegades cadascun; se'n queden 380 d'aprovades i segures ([cifras.md](../docs/cifras.md)) |
| 22 minuts | Job 49463313 a MareNostrum 5, una H100 ([cifras.md](../docs/cifras.md)) |
| 32,6 % → 67,4 % | Salamandra 7B FC amb verificador, sense i amb el LoRA v2 ([cifras.md](../docs/cifras.md)) |
| 0,02 € per trucada en producció | H100 llogada, 8 trucades alhora amb el reconeixement de veu, sense veu sintètica ni telefonia ([carga.md](../docs/carga.md)) |

### El cost de la gràfica

L'eix X és el que costa executar una trucada del test amb cada model, en cèntims d'euro.

- **Models oberts:** temps de paret de l'execució del test, per les GPU que ocupa el model, a 3,79 $ l'hora (H100 de Lambda), entre les trucades fetes. El test corre amb unes 21 trucades alhora. El canvi és 1 € = 1,0957 $.
- **Claude Haiku 5.5 i GPT-6.2 Sol:** uns 30.000 tokens d'entrada i 650 de sortida per trucada (la mitjana dels oberts), a preu de llista: 0,10 $ i 0,50 $ per milió per a Haiku; 2 $ i 10 $ per a GPT. No compta el raonament ni la memòria cau de prompts. El preu és el de l'API; el nombre de tokens és la mitjana de les nostres execucions, perquè no vam desar els seus.

| Model | Temps | Trucades | GPU | Cèntims per trucada | Encert |
|---|---:|---:|---:|---:|---:|
| Qwen 3.5 4B | 309 s | 304 | 1 | 0,10 | 53,0 % |
| Salamandra 7B + LoRA v2 | 350 s | 304 | 1 | 0,11 | 67,4 % |
| Qwen 3.5 35B | 127 s | 76 | 1 | 0,16 | 45,5 % |
| Salamandra 7B base | 629 s | 304 | 1 | 0,20 | 32,6 % |
| Mistral Small 3.2 24B | 972 s | 304 | 1 | 0,31 | 62,1 % |
| ALIA 40B | 196 s | 76 | 2 | 0,50 | 43,9 % |
| Claude Haiku 5.5 | — | 76 | — | 0,30 (preu d'API) | 71,2 % |
| GPT-6.2 Sol | — | 76 | — | 6,1 (preu d'API, fora de l'eix) | 62,1 % |

## El que cal saber si pregunten

- **Qui fa què a l'avaluació.** Les tasques les escriu Claude a partir de plantilles i de fitxes reals; el codi comprova que cada fet clau surt de la fitxa i en revisem 30 a mà. El ciutadà el simula Llama 3.3 Nemotron Super 49B, que no és candidat. La nota la calcula codi sobre el que el model ha fet a la trucada; no hi ha cap jutge LLM.
- **Per què només un 67 %.** Una trucada aprova si ho fa tot bé: el tràmit correcte, els fets clau, cap xifra inventada i res enviat sense confirmar. El millor model tancat fa un 71 %.
- **Vermut no és un model d'Aina.** És un ajust de Fun-CosyVoice3 fet per Fabrício Carraro amb dades d'Aina (ParlamentParla v3 i LaFresCat) i Glissando-ca. La llicència és CC BY-NC-SA.
- **La mida de Claude Haiku 5.5 no és pública.** Els 150 mil milions són una estimació nostra. Les externes van de 50 a 500 mil milions.
- **La mida de GPT-6.2 Sol tampoc és pública.** A la gràfica surt amb vora discontínua i sense mida, després del tall de l'eix.
- **«Un terç del cost» de Haiku** compara la nostra GPU al test amb el seu preu de llista. Amb memòria cau de prompts, Haiku sortiria més barat que aquesta estimació.
- **El cost del test no és el de producció.** Al test, la GPU atén unes 21 trucades de text alhora. En una trucada real, amb el reconeixement de veu a la mateixa GPU, són 0,02 €.
- **La diferència amb Mistral Small no és concloent** (+4,9 punts, IC del 95 % de −3,3 a 12,8).
- **«Respon en un segon»** surt de les mesures amb OmniVoice. La latència amb Vermut no està mesurada.
