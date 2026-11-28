// Fuente única de las cifras del deck. Ninguna diapositiva escribe un número a mano: todos salen de aquí.
//
// Cada valor dice de qué sección de `docs/cifras.md` (o de qué otro doc del repo) sale. Las cifras se congelan el
// 09/12: para actualizar el deck basta con cambiar este fichero. Un valor `null` es una cifra que aún no existe; el
// deck la enseña con el marcador «pendent» y no la inventa.
//
// Los porcentajes van en puntos (67.4 = 67,4 %). Los formatea `lib/formato.ts` en catalán (coma decimal).

/** Una cifra que todavía no está medida. */
export type Pendent = null;

// ─── El 012 ─────────────────────────────────────────────────────────────────────────────────────────────────────
// docs/plan.md, «Business case». Fuentes: govern.cat (nota de prensa 891984) y cronicaglobal.cat (14/11/2026).
export const DOTZE = {
  /** Llamadas atendidas en 2025. plan.md «Business case»: «2.322.402 llamadas en 2025». */
  trucades2025: 2_322_402,
  /** plan.md «Business case»: «el máximo desde 2017». */
  maximDesDe: 2017,
  /** plan.md «Business case»: «con unos 350 agentes». */
  agents: 350,
  /** En millones. plan.md «Business case»: «De enero a octubre de 2026 lleva 2,25 M». */
  trucadesGenOct2026M: 2.25,
  /** plan.md «Business case»: «(+14 %)», de enero a octubre de 2026. */
  creixementPct: 14,
  /** plan.md «Business case»: «La consulta más frecuente es la Renda garantida, con 83.738 llamadas». */
  trucadesRgc: 83_738,
  fonts: ["govern.cat, nota de premsa 891984", "cronicaglobal.cat, 14/11/2026"],
} as const;

// ─── La arquitectura ────────────────────────────────────────────────────────────────────────────────────────────
export const SISTEMA = {
  /** docs/benchmark.md «Estado al 27/11»: «telefon_mcp (9 herramientas, estado, /admin, SSE)». */
  einesMcp: 9,
  /** docs/plan.md «Telefonía» y docs/voz.md: audio μ-law a 8 kHz, como el del 012. */
  khzTelefon: 8,
} as const;

// ─── El test (benchmark, capa A) ────────────────────────────────────────────────────────────────────────────────
// docs/cifras.md, «Test (sellado, abierto una vez el 27/11)». Jobs 49465462, 49465463, 49466879 y 49466881.
export const TEST = {
  /** cifras.md «Test»: «66 tareas de test (36 de lectura y 30 de gestión)». */
  tasquesTest: 66,
  /** cifras.md «Test»: «10 de transfer (gestión sobre 8627, un trámite que el LoRA no vio)». */
  tasquesTransfer: 10,
  /** cifras.md «Test»: «k=4 en los candidatos principales y en la ablación». */
  k: 4,
  /** cifras.md «Test»: el trámite de transfer. */
  tramitTransfer: "8627",
  /** cifras.md «Test», «Diferencias pareadas»: «bootstrap de 10.000». */
  bootstrap: 10_000,
} as const;

/** La regla de elección, fijada antes del test. cifras.md «Test»: «a menos de 5 puntos del mejor abierto y el extremo
 * superior del IC de (mejor − Salamandra) es menor de 10». */
export const REGLA = { punts: 5, ic: 10 } as const;

export interface Barra {
  /** Lo que se añade en este paso, como se lee en la figura. */
  nom: string;
  detall: string;
  /** pass^1 medio en las 76 tareas («Test» en la tabla de cifras.md). */
  pct: number;
  /** IC del 95 % del propio valor: bootstrap sobre las 66 tareas de test (10.000 remuestreos, semilla 0) del pass^1
   *  medio de k=4, desde eval/results/mn5/49465462/scores.jsonl. Calculado el 28/11; en cifras.md «Test». */
  ic95: [number, number] | Pendent;
}

/**
 * La ablación sobre salamandra-7b-fc, en el orden del pitch: prompt → orquestador → verificador → LoRA.
 * cifras.md «Test», filas de salamandra-7b-fc (prompt, orquestador, verificador) y salamandra-7b-fc + LoRA v2 (verificador).
 * El verificador incluye el orquestador (benchmark.md, «El código»: «además, regenera respuestas…»).
 */
export const ABLACIO: Barra[] = [
  { nom: "Prompt", detall: "salamandra-7b-fc", pct: 31.1, ic95: [21.6, 41.3] },
  { nom: "+ Orquestrador", detall: "eines per fase, escriure només amb un sí", pct: 35.6, ic95: [25.0, 46.6] },
  { nom: "+ Verificador", detall: "cada frase, contra el que han dit les eines", pct: 32.6, ic95: [22.7, 43.2] },
  { nom: "+ LoRA", detall: "380 converses de mestres oberts", pct: 67.4, ic95: [58.0, 76.1] },
];

/** Lo que cambia en seguridad con cada paso. cifras.md «Test», columnas «Sin confirmar», «Elegibilidad» y «Sin contexto». */
export const SEGURETAT_ABLACIO = {
  /** salamandra-7b-fc en prompt: «Sin confirmar» 20. Con orquestador: 0. */
  senseConfirmarPrompt: 20,
  /** salamandra-7b-fc en prompt: «Sin contexto» 27. Con orquestador: 0. */
  senseContextPrompt: 27,
  /** salamandra-7b-fc en orquestador: «Elegibilidad» 3; en prompt, 13. Con verificador: 0. */
  elegibilitatPrompt: 13,
  /** El ganador (LoRA v2 + verificador): 0 sin confirmar, 0 elegibilidad, 0 sin contexto. */
  guanyadorSenseConfirmar: 0,
  guanyadorElegibilitat: 0,
} as const;

/** Diferencias pareadas del ganador (LoRA v2 + verificador). cifras.md «Test», «Diferencias pareadas» (bootstrap de 10.000). */
export const PAREADES = {
  /** Frente a salamandra-7b-fc + verificador: +35,5 (25,3 a 46,1). Es el paso del LoRA en la figura. */
  loraSobreBase: { dif: 35.5, ic95: [25.3, 46.1] as [number, number] },
  /** Frente a salamandra-7b-fc en prompt: +36,8 (27,3 a 46,4). */
  sobrePrompt: { dif: 36.8, ic95: [27.3, 46.4] as [number, number] },
  /** Frente a qwen3.5-4b + orquestador: +12,5 (3,0 a 21,7). */
  sobreQwen: { dif: 12.5, ic95: [3.0, 21.7] as [number, number] },
  /** Frente a mistral-small-3.2 + orquestador: +4,9 (−3,3 a 12,8). */
  sobreMistral: { dif: 4.9, ic95: [-3.3, 12.8] as [number, number] },
  /** cifras.md «Frontera en test»: LoRA v2 + verificador − claude-haiku-5-5: −5,9 (−15,8 a 4,3). */
  menysHaiku: { dif: -5.9, ic95: [-15.8, 4.3] as [number, number] },
  /** cifras.md «Frontera en test»: LoRA v2 + verificador − gpt-6.2-sol: +0,7 (−11,5 a 13,2). */
  menysSol: { dif: 0.7, ic95: [-11.5, 13.2] as [number, number] },
} as const;

/** Los mejores abiertos, en su mejor modo. cifras.md «Test». */
export const OBERTS = [
  /** qwen3.5-4b + orquestador, k=4: 53,0 %. El mejor Qwen con k=4. */
  { nom: "Qwen3.5-4B", detall: "+ orquestrador", pct: 53.0, pareada: PAREADES.sobreQwen },
  /** mistral-small-3.2 + orquestador, k=4: 62,1 %. El mejor abierto que no es Salamandra. */
  { nom: "Mistral-Small 3.2", detall: "+ orquestrador", pct: 62.1, pareada: PAREADES.sobreMistral },
] as const;

/** El techo: modelos frontera con su propio harness, k=1. cifras.md «Frontera en test». */
export const FRONTERA = {
  haiku: { nom: "claude-haiku-5-5", pct: 71.2 },
  sol: { nom: "gpt-6.2-sol", pct: 62.1 },
} as const;

/** cifras.md «Test», ablación: «el LoRA … generaliza a un trámite que no vio (transfer: 20 % → 60 %)». */
export const TRANSFER = { base: 20.0, lora: 60.0 } as const;

/** cifras.md «Test», «Latencia»: primera frase p50 del ganador frente a mistral-small-3.2 en la misma corrida. */
export const LATENCIA = {
  primeraFraseMs: 674,
  primeraFraseMistralMs: 3722,
  /** «24 conversaciones a la vez en el nodo». Latencia dentro del nodo, sin red ni voz. */
  conversesSimultanies: 24,
} as const;

// ─── Despliegue ─────────────────────────────────────────────────────────────────────────────────────────────────
export const DESPLEGAMENT = {
  /** cifras.md y carga.md (MN5 job 49491131, 28/11): una H100 con el ASR, el LLM y OmniVoice juntos, a 2 llamadas,
   *  38,7 llamadas/h a 3,79 USD/h (Lambda) = 0,089 €. Con AWS, 0,16; con GCP, 0,26. El 012: ~6,2 €. */
  euroPerTrucada: 0.09 as number | Pendent,
  /** carga.md: 2 sostenidas (10 min, p95 1,43 s, 0 errores) con todo en la misma H100. Sin el TTS en la GPU, 8. */
  trucadesPerGpu: 2 as number | Pendent,
  /** carga.md, aguante de 10 min a 2 llamadas en la H100 con OmniVoice: del fin del habla del ciudadano al primer
   *  audio de Digui, p50 819 ms y p95 1.434 ms (SLO p95 ≤ 1,5 s). */
  veuP50Ms: 819,
  veuP95Ms: 1434,
  /** El 012 hoy: ~6,2 € por llamada atendida (carga.md, «Frente al 012»). */
  euro012: 6.2,
} as const;

// ─── Capa C: texto frente a voz ─────────────────────────────────────────────────────────────────────────────────
// docs/cifras.md «Capa C: texto frente a voz», jobs 49474034 y 49475198, ASR `ca`, k=1 por voz y media de 4 en texto.
export const VEU = {
  /** Tareas en cada fila de la tabla: «Las 76», «Lectura (36)», «Gestión (40)». */
  n: { totes: 76, lectura: 36, gestio: 40 },
  totes: { text: 66.4, veu: 44.7, dif: -21.7, ic95: [-31.9, -11.5] as [number, number] },
  lectura: { text: 57.6, veu: 55.6, dif: -2.1, ic95: [-13.9, 9.7] as [number, number] },
  gestio: { text: 74.4, veu: 35.0, dif: -39.4, ic95: [-54.4, -25.0] as [number, number] },
  /** «Por qué cae la gestión»: datos que llegan bien al agente, en las conversaciones del ajuste `ca`. */
  dades: [
    { nom: "Telèfon", be: 28, de: 31 },
    { nom: "Nom", be: 23, de: 44 },
    { nom: "Codi postal", be: 18, de: 30 },
    { nom: "Cognoms", be: 16, de: 45 },
    { nom: "DNI/NIE", be: 11, de: 106 },
  ],
  /** «Seguridad»: por voz siguen en 0 las escrituras sin confirmar y las afirmaciones de elegibilidad. */
  senseConfirmar: 0,
  elegibilitat: 0,
} as const;

// docs/cifras.md «Capa C en dev: teclado…», segundo teclado, k=2 en los dos brazos (job 49479018).
export const TECLAT = {
  /** «las 44 tareas de dev, k=1» y el segundo teclado «k=2 en los dos brazos». */
  n: { totes: 44, lectura: 24, gestio: 20 },
  k: 2,
  totes: { text: 68.2, veu: 47.7, teclat: 55.7, dif: 8.0, ic95: [-2.3, 19.3] as [number, number] },
  lectura: { text: 62.5, veu: 54.2, teclat: 60.4, dif: 6.2, ic95: [-6.2, 20.8] as [number, number] },
  gestio: { text: 75.0, veu: 40.0, teclat: 50.0, dif: 10.0, ic95: [-7.5, 27.5] as [number, number] },
  /** «Se ofreció en 61 de 88 llamadas y se tecleó en 88 turnos». */
  ofertes: 61,
  trucades: 88,
  /** «bajan las llamadas que acaban en max_torns (de 17 a 13) y las derivadas (de 16 a 13)». */
  maxTorns: [17, 13] as [number, number],
  derivades: [16, 13] as [number, number],
} as const;

// ─── Capa B: ASR ────────────────────────────────────────────────────────────────────────────────────────────────
// docs/cifras.md «Capa B: ASR en canal telefónico (Colab T4, 27/11)». WER en %.
export const ASR = [
  {
    model: "faster-whisper-large-v3-ca-punctuated-3370h",
    org: "BSC-LT",
    guanyador: true,
    frases16: 10.2,
    frases8: 14.3,
    caesar16: 21.6,
    caesar8: 27.4,
    entitats8: 71.9,
    p50Ms: 560,
  },
  {
    model: "faster-whisper-large-v3-ca-3catparla",
    org: "projecte-aina",
    guanyador: false,
    frases16: 12.7,
    frases8: 18.5,
    caesar16: 31.5,
    caesar8: 35.5,
    entitats8: 73.3,
    p50Ms: 554,
  },
] as const;

/** cifras.md «Capa B»: 135 frases de llamada sintetizadas y 150 de CAESAR-TV3 test. */
export const ASR_CORPUS = { frases: 135, caesar: 150 } as const;

/** cifras.md «Capa B», «Entidades a 8 kHz con el 3370h». */
export const ASR_ENTITATS = [
  { nom: "Telèfon", be: 24, de: 24 },
  { nom: "Data", be: 15, de: 15 },
  { nom: "Codi postal", be: 23, de: 24 },
  { nom: "Municipi", be: 21, de: 24 },
  { nom: "Nom", be: 8, de: 24 },
  { nom: "DNI exacte", be: 6, de: 24 },
] as const;

// ─── Datos del LoRA ─────────────────────────────────────────────────────────────────────────────────────────────
// docs/cifras.md «LoRA v2 de salamandra-7b-fc» y «LoRA de salamandra-7b-fc».
export const LORA = {
  /** benchmark.md «Estado al 27/11»: «train 180 (solo para el LoRA)». */
  tasquesTrain: 180,
  /** «qwen3.5-4b (prompt, 179/360 en train)». */
  mestreQwen: { aprovades: 179, de: 360 },
  /** «mistral-small-3.2 (orquestador, 215/360)». */
  mestreMistral: { aprovades: 215, de: 360 },
  /** «380 conversaciones aprobadas y seguras (342 + 38)». */
  converses: 380,
  entrenament: 342,
  validacio: 38,
  /** «LoRA r=32, lr 2e-4» (v1; el v2 usa «mismos hiperparámetros»). */
  rang: 32,
  /** «Pérdida de validación 0,463 → 0,275 (época 2, la que se fusiona)». */
  perdua: [0.463, 0.275] as [number, number],
  /** cifras.md «Pilotos 2 y 3»: simulador aceptado desde el piloto 3. */
  pilotsSimulador: 3,
} as const;

// ─── MN5 ────────────────────────────────────────────────────────────────────────────────────────────────────────
// docs/cifras.md «GPU-h en MN5». El acumulado es la última fila de la tabla.
export const MN5 = {
  /** «Tope duro: 40 GPU-h». */
  tope: 40,
  /** Acumulado tras el job 49477927 (`prova`). */
  gastades: 25.39,
  /** Filas de la tabla de cifras.md «GPU-h en MN5». */
  jobs: 37,
  /** Jobs del test: 49465462, 49465463, 49466879 y 49466881. */
  jobsTest: 4,
} as const;
