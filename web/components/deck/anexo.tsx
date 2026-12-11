"use client";

// El anexo: un índice con las preguntas del jurado y una diapositiva por respuesta. No cuenta en el cronómetro.
// Las cifras salen de `lib/cifras.ts`; el texto que no es cifra cita el doc del repo del que sale.

import { motion } from "motion/react";
import { ASR, ASR_CORPUS, ASR_ENTITATS, FRONTERA, LORA, MN5, PAREADES, REGLA, SEGURETAT_ABLACIO, TECLAT, TEST, TRANSFER, VEU } from "@/lib/cifras";
import { enter, ic, num, pct } from "@/lib/formato";
import { Aparece, Fila, Pendent, type PropsDiapositiva, Respuesta, Rotulo, SUAVE } from "./piezas";

// ─── Índice ─────────────────────────────────────────────────────────────────────────────────────────────────────

const PREGUNTES: { grup: string; preguntes: { pregunta: string; desti: string }[] }[] = [
  {
    grup: "El projecte",
    preguntes: [
      { pregunta: "Què portàveu i què heu fet aquí?", desti: "Abans i ara" },
      { pregunta: "Quantes hores de MareNostrum 5?", desti: "MN5" },
      { pregunta: "Com heu fet servir la IA?", desti: "Ús d'IA" },
      { pregunta: "Podeu fer servir aquests models?", desti: "Llicències" },
    ],
  },
  {
    grup: "El benchmark",
    preguntes: [
      { pregunta: "D'on surten les dades del LoRA?", desti: "Dades" },
      { pregunta: "Com sabeu que no heu ajustat al test?", desti: "Higiene" },
      { pregunta: "Quant perd per telèfon?", desti: "Text i veu" },
      { pregunta: "I si el DNI es tecleja?", desti: "Teclat" },
      { pregunta: "Quin ASR, i a 8 kHz?", desti: "ASR" },
    ],
  },
  {
    grup: "Seguretat",
    preguntes: [
      { pregunta: "Què passa si diu una cosa falsa, o en una crisi?", desti: "Salvaguardes" },
      { pregunta: "AI Act i RGPD?", desti: "Normativa" },
    ],
  },
];

export function Index({ irA }: PropsDiapositiva) {
  return (
    <div className="flex h-full flex-col px-[6cqw] pt-[2.4cqw] pb-[4cqw]">
      <h1 className="text-[2.6cqw] leading-[1.08] font-semibold tracking-[-0.035em]">Preguntes del jurat</h1>
      <p className="mt-[0.5cqw] text-[1.3cqw] text-tinta-2">Clic a una pregunta per anar a la resposta. A torna a la presentació.</p>
      <div className="mt-[2.4cqw] grid min-h-0 flex-1 grid-cols-3 items-start gap-[3cqw]">
        {PREGUNTES.map((grup) => (
          <section key={grup.grup}>
            <Rotulo>{grup.grup}</Rotulo>
            <ul className="mt-[0.6cqw] flex flex-col">
              {grup.preguntes.map((p) => (
                <li key={p.pregunta}>
                  <button
                    type="button"
                    className="group flex w-full items-baseline justify-between gap-[1cqw] border-b border-linea py-[0.85cqw] text-left text-[1.35cqw] leading-[1.3] hover:text-aina"
                    onClick={(evento) => {
                      evento.stopPropagation();
                      irA(p.desti);
                    }}
                  >
                    <span className="font-medium">{p.pregunta}</span>
                    <span className="shrink-0 text-[1cqw] text-tinta-3 group-hover:text-aina">{p.desti} →</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}

// ─── Piezas del anexo ───────────────────────────────────────────────────────────────────────────────────────────

function Lista({ titulo, items, aina = false, retraso = 0.2 }: { titulo: React.ReactNode; items: React.ReactNode[]; aina?: boolean; retraso?: number }) {
  return (
    <Aparece retraso={retraso} className={`rounded-[1.1cqw] border px-[1.8cqw] py-[1.5cqw] ${aina ? "border-aina/40 bg-aina-suave" : "border-linea bg-white"}`}>
      <Rotulo className={aina ? "text-aina-tinta" : ""}>{titulo}</Rotulo>
      <ul className="mt-[0.8cqw] flex flex-col gap-[0.75cqw]">
        {items.map((item, i) => (
          <li key={i} className="grid grid-cols-[1.2cqw_1fr] text-[1.35cqw] leading-[1.35]">
            <span aria-hidden className={aina ? "text-aina" : "text-tinta-3"}>
              —
            </span>
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </Aparece>
  );
}

/** Una barra horizontal de «de N, bien M». */
function Proporcion({ nombre, be, de, retraso }: { nombre: string; be: number; de: number; retraso: number }) {
  const fraccion = be / de;
  return (
    <div className="grid grid-cols-[11cqw_1fr_7cqw] items-center gap-[1.2cqw] py-[0.55cqw]">
      <span className="text-[1.3cqw] font-medium">{nombre}</span>
      <span className="relative h-[1.3cqw] overflow-hidden rounded-full bg-fondo">
        <motion.span
          className={`absolute inset-y-0 left-0 origin-left rounded-full ${fraccion >= 0.75 ? "bg-tinta" : "bg-avis"}`}
          style={{ width: `${Math.max(fraccion * 100, 1)}%` }}
          initial={{ scaleX: 0 }}
          animate={{ scaleX: 1 }}
          transition={{ duration: 0.6, delay: retraso, ease: SUAVE }}
        />
      </span>
      <span className="text-right text-[1.4cqw] font-semibold tabular-nums">
        {be}/{de}
      </span>
    </div>
  );
}

/** Una tabla pequeña de texto, voz y diferencia. La última columna, la diferencia, va en naranja si es una pérdida y en azul si es una mejora. */
function TablaVoz({ filas, columnas, mejora = false }: { filas: { nombre: string; valores: React.ReactNode[]; fuerte?: boolean }[]; columnas: string[]; mejora?: boolean }) {
  const plantilla = { gridTemplateColumns: `1.2fr repeat(${columnas.length - 1}, 0.8fr) 1.5fr` };
  return (
    <div className="flex flex-col">
      <div className="grid items-baseline gap-x-[1.5cqw] border-b border-linea-2 pb-[0.6cqw] text-[1.05cqw] text-tinta-3" style={plantilla}>
        <span />
        {columnas.map((c) => (
          <span key={c} className="text-right">
            {c}
          </span>
        ))}
      </div>
      {filas.map((f, i) => (
        <motion.div
          key={f.nombre}
          className="grid items-baseline gap-x-[1.5cqw] border-b border-linea py-[0.9cqw]"
          style={plantilla}
          initial={{ opacity: 0, y: "0.5cqw" }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.3 + 0.12 * i, ease: SUAVE }}
        >
          <span className={`text-[1.4cqw] ${f.fuerte ? "font-semibold" : "font-medium"}`}>{f.nombre}</span>
          {f.valores.map((v, j) => (
            <span key={j} className={`text-right text-[1.7cqw] leading-none font-semibold tracking-[-0.02em] tabular-nums ${j === f.valores.length - 1 ? (mejora ? "text-aina" : "text-avis") : ""}`}>
              {v}
            </span>
          ))}
        </motion.div>
      ))}
    </div>
  );
}

const diferencia = (d: { dif: number; ic95: readonly [number, number] }) => (
  <>
    {num(d.dif, 1, true)}
    <span className="block pt-[0.3cqw] text-[0.95cqw] font-normal tracking-normal whitespace-nowrap text-tinta-3">{ic(d.ic95)}</span>
  </>
);

// ─── Las respuestas ─────────────────────────────────────────────────────────────────────────────────────────────

/** docs/plan.md «Reto y riesgos de las bases»: qué traemos y qué se construye durante las 24 h. */
export function AbansIAra(_: PropsDiapositiva) {
  return (
    <Respuesta
      pregunta="Què portàveu i què heu fet aquí?"
      titular="El benchmark, els models i la veu venien fets. La consola i l'adaptació al repte, aquí."
      entradilla={
        <>
          En arribar vam posar l&apos;etiqueta <code className="font-mono text-[0.9em]">pre-hack</code> al repositori: tot el que hi ha després és del hack.
        </>
      }
    >
      <div className="grid grid-cols-2 gap-[2.4cqw]">
        <Lista
          titulo="Portàvem (etiqueta pre-hack)"
          items={[
            `El benchmark: ${TEST.tasquesTest} tasques de test i ${TEST.tasquesTransfer} de transfer, sellades`,
            "Els models mesurats i el LoRA de salamandra-7b-fc",
            "L'MCP del telèfon i el pipeline de veu",
          ]}
        />
        <Lista
          titulo="Fet al hack"
          aina
          retraso={0.35}
          items={[
            "La consola de l'operador",
            "L'adaptació al repte definitiu",
            "El tràmit de discapacitat i l'adaptador municipal (AOC)",
            <>
              Què ha entrat de veritat: <Pendent className="text-[0.9em]" />
            </>,
          ]}
        />
      </div>
    </Respuesta>
  );
}

/** docs/cifras.md «LoRA v2 de salamandra-7b-fc» y «LoRA de salamandra-7b-fc». */
export function Dades(_: PropsDiapositiva) {
  return (
    <Respuesta
      pregunta="D'on surten les dades del LoRA?"
      titular={`${enter(LORA.converses)} converses de dos models oberts, sobre ${LORA.tasquesTrain} tasques que no són ni de dev ni de test.`}
      entradilla="Els mestres fan les tasques d'entrenament; només es queden les converses aprovades i segures: sense escriptures sense confirmar i sense afirmacions de dret."
    >
      <div className="grid grid-cols-2 gap-[3cqw]">
        <div>
          <Fila nombre="qwen3.5-4b, en mode prompt" nota="converses aprovades" valor={`${LORA.mestreQwen.aprovades}/${LORA.mestreQwen.de}`} />
          <Fila nombre="mistral-small-3.2, amb orquestrador" nota="converses aprovades" valor={`${LORA.mestreMistral.aprovades}/${LORA.mestreMistral.de}`} />
          <Fila nombre="Converses que entren" nota={`${LORA.entrenament} d'entrenament i ${LORA.validacio} de validació`} valor={enter(LORA.converses)} fuerte />
        </div>
        <div>
          <Fila nombre="LoRA" nota="pèrdua només als torns de l'assistent" valor={`r = ${LORA.rang}`} />
          <Fila nombre="Pèrdua de validació" nota="època 2, la que es fusiona" valor={`${num(LORA.perdua[0], 3)} → ${num(LORA.perdua[1], 3)}`} />
          <Fila nombre="Tràmit de transfer" nota={`el ${TEST.tramitTransfer}, que el LoRA no ha vist mai`} valor={`${pct(TRANSFER.base, 0)} → ${pct(TRANSFER.lora, 0)}`} fuerte />
        </div>
      </div>
    </Respuesta>
  );
}

/** docs/cifras.md «Test» y docs/benchmark.md «Conjuntos», «Estadística» y «Ciudadano simulado». */
export function Higiene(_: PropsDiapositiva) {
  return (
    <Respuesta
      pregunta="Com sabeu que no heu ajustat al test?"
      titular="El test estava xifrat i es va obrir una sola vegada, amb la regla d'elecció escrita abans."
    >
      <div className="grid grid-cols-2 gap-[2.4cqw]">
        <Lista
          titulo="Abans d'obrir-lo"
          items={[
            `${TEST.tasquesTest} tasques de test i ${TEST.tasquesTransfer} de transfer, xifrades amb age; a git només hi ha el hash`,
            "Tot l'ajust (prompt, MCP, LoRA) es fa a dev",
            `El ciutadà simulat, validat amb ${LORA.pilotsSimulador} pilots abans de mesurar`,
            `Regla: Salamandra guanya si queda a menys de ${REGLA.punts} punts del millor obert i l'IC no passa de ${REGLA.ic}`,
          ]}
        />
        <Lista
          titulo="En obrir-lo, el 27/11"
          aina
          retraso={0.35}
          items={[
            `k = ${TEST.k} execucions per tasca a la ablació i als candidats`,
            <>
              Millor obert − Salamandra: {num(-PAREADES.sobreMistral.dif, 1)} ({num(-PAREADES.sobreMistral.ic95[1], 1)} a {num(-PAREADES.sobreMistral.ic95[0], 1)}): guanya Salamandra
            </>,
            `Transfer, un tràmit que no ha vist: de ${pct(TRANSFER.base, 0)} a ${pct(TRANSFER.lora, 0)}`,
            `Els frontera, en un bloc a part i amb el seu propi harness (${FRONTERA.haiku.nom} i ${FRONTERA.sol.nom})`,
          ]}
        />
      </div>
    </Respuesta>
  );
}

/** docs/cifras.md «Capa C: texto frente a voz», resultado de los jobs 49474034 y 49475198. */
export function TextIVeu(_: PropsDiapositiva) {
  return (
    <Respuesta
      pregunta="Quant perd per telèfon?"
      titular={`Per veu, de ${pct(VEU.totes.text)} a ${pct(VEU.totes.veu)}. La consulta no perd res; la gestió, sí.`}
      entradilla={`Les mateixes ${VEU.n.totes} tasques, amb la veu del ciutadà passada per Matxa, el canal de telèfon a 8 kHz i Whisper. El que falla són les dades que es dicten.`}
    >
      <div className="grid min-h-0 flex-1 grid-cols-[1.15fr_1fr] items-start gap-[4cqw]">
        <TablaVoz
          columnas={["Text", "Veu", "Diferència"]}
          filas={[
            { nombre: `Les ${VEU.n.totes}`, fuerte: true, valores: [pct(VEU.totes.text), pct(VEU.totes.veu), diferencia(VEU.totes)] },
            { nombre: `Consulta (${VEU.n.lectura})`, valores: [pct(VEU.lectura.text), pct(VEU.lectura.veu), diferencia(VEU.lectura)] },
            { nombre: `Gestió (${VEU.n.gestio})`, valores: [pct(VEU.gestio.text), pct(VEU.gestio.veu), diferencia(VEU.gestio)] },
          ]}
        />
        <div>
          <Rotulo>Dades que arriben bé a l&apos;agent</Rotulo>
          <div className="mt-[0.6cqw]">
            {VEU.dades.map((d, i) => (
              <Proporcion key={d.nom} nombre={d.nom} be={d.be} de={d.de} retraso={0.4 + 0.1 * i} />
            ))}
          </div>
          <p className="mt-[1cqw] text-[1.15cqw] leading-[1.4] text-tinta-2">
            Per veu segueixen a {VEU.senseConfirmar} les escriptures sense confirmar i a {VEU.elegibilitat} les afirmacions de dret.
          </p>
        </div>
      </div>
    </Respuesta>
  );
}

/** docs/cifras.md «Capa C en dev: teclado…», segundo teclado (job 49479018). */
export function Teclat(_: PropsDiapositiva) {
  return (
    <Respuesta
      pregunta="I si el DNI es tecleja?"
      titular={`Amb el teclat, la gestió per veu puja de ${pct(TECLAT.gestio.veu)} a ${pct(TECLAT.gestio.teclat)}. Es queda, amb cautela.`}
      entradilla={`El DNI/NIE, el telèfon, el codi postal i l'IBAN es poden teclejar. Mesurat a dev, amb ${TECLAT.k} execucions per braç: és una decisió de disseny, no una xifra de test.`}
    >
      <div className="grid min-h-0 flex-1 grid-cols-[1.15fr_1fr] items-start gap-[4cqw]">
        <TablaVoz
          mejora
          columnas={["Veu", "Veu + teclat", "Diferència"]}
          filas={[
            { nombre: `Les ${TECLAT.n.totes}`, fuerte: true, valores: [pct(TECLAT.totes.veu), pct(TECLAT.totes.teclat), diferencia(TECLAT.totes)] },
            { nombre: `Consulta (${TECLAT.n.lectura})`, valores: [pct(TECLAT.lectura.veu), pct(TECLAT.lectura.teclat), diferencia(TECLAT.lectura)] },
            { nombre: `Gestió (${TECLAT.n.gestio})`, valores: [pct(TECLAT.gestio.veu), pct(TECLAT.gestio.teclat), diferencia(TECLAT.gestio)] },
          ]}
        />
        <Lista
          titulo="Cauteles"
          items={[
            "L'IC creua el zero",
            `La gestió per veu segueix per sota del text (${pct(TECLAT.gestio.text)})`,
            `Trucades que acaben per màxim de torns: de ${TECLAT.maxTorns[0]} a ${TECLAT.maxTorns[1]}; derivades: de ${TECLAT.derivades[0]} a ${TECLAT.derivades[1]}`,
            "Part de les ofertes eren falses («l'idCAT Mòbil» no és un telèfon); ja està corregit i no s'ha tornat a mesurar",
          ]}
        />
      </div>
    </Respuesta>
  );
}

/** docs/cifras.md «Capa B: ASR en canal telefónico». */
export function Asr(_: PropsDiapositiva) {
  const [guanyador] = ASR;
  return (
    <Respuesta
      pregunta="Quin ASR, i a 8 kHz?"
      titular={`El Whisper 3370h del BSC: ${pct(guanyador.frases8)} de WER al canal de telèfon.`}
      entradilla={`${ASR_CORPUS.frases} frases de trucada sintetitzades amb Matxa (sense ningú gravat) i ${ASR_CORPUS.caesar} de CAESAR-TV3, que barreja català i castellà. CAESAR és una cota optimista: els Whisper podien haver vist 3Cat.`}
    >
      <div className="grid min-h-0 flex-1 grid-cols-[1.4fr_1fr] gap-[4cqw]">
        <div className="flex flex-col">
          <div className="grid grid-cols-[1.6fr_repeat(4,1fr)] items-end gap-x-[1.2cqw] border-b border-linea-2 pb-[0.6cqw] text-[1cqw] leading-[1.2] text-tinta-3">
            <span>WER</span>
            <span className="text-right">Frases 16 kHz</span>
            <span className="text-right">Frases 8 kHz</span>
            <span className="text-right">CAESAR 16 kHz</span>
            <span className="text-right">CAESAR 8 kHz</span>
          </div>
          {ASR.map((m, i) => (
            <Aparece key={m.model} retraso={0.3 + 0.15 * i} className="grid grid-cols-[1.6fr_repeat(4,1fr)] items-baseline gap-x-[1.2cqw] border-b border-linea py-[1cqw]">
              <span>
                <span className={`block text-[1.25cqw] leading-[1.2] font-semibold ${m.guanyador ? "text-aina" : ""}`}>{m.model.replace("faster-whisper-large-v3-ca-", "…-")}</span>
                <span className="text-[1cqw] text-tinta-3">{m.org}</span>
              </span>
              {[m.frases16, m.frases8, m.caesar16, m.caesar8].map((v, j) => (
                <span key={j} className={`text-right text-[1.8cqw] leading-none font-semibold tabular-nums ${m.guanyador ? "" : "text-tinta-2"}`}>
                  {pct(v)}
                </span>
              ))}
            </Aparece>
          ))}
        </div>
        <div>
          <Rotulo>Entitats a 8 kHz, amb el 3370h</Rotulo>
          <div className="mt-[0.6cqw]">
            {ASR_ENTITATS.map((e, i) => (
              <Proporcion key={e.nom} nombre={e.nom} be={e.be} de={e.de} retraso={0.4 + 0.08 * i} />
            ))}
          </div>
          <p className="mt-[1cqw] text-[1.15cqw] leading-[1.4] text-tinta-2">Per això el DNI es llegeix en veu alta i es confirma, i la lletra es calcula del número.</p>
        </div>
      </div>
    </Respuesta>
  );
}

/** docs/cifras.md «Test» (ablación), docs/plan.md «Salvaguardas» y gencat/voz/crisi.py. */
export function Salvaguardes(_: PropsDiapositiva) {
  return (
    <Respuesta
      pregunta="Què passa si diu una cosa falsa, o en una crisi?"
      titular="El model només diu el que tornen les eines, mai decideix si tens dret, i una crisi va directa a una persona."
    >
      <div className="grid grid-cols-3 gap-[2cqw]">
        <Lista
          titulo="Orquestrador"
          items={[
            "Eines per fase de la trucada",
            "Escriu només després d'un sí sense correccions",
            `Escriptures sense confirmar: de ${SEGURETAT_ABLACIO.senseConfirmarPrompt} a 0`,
            `Trucades sense context: de ${SEGURETAT_ABLACIO.senseContextPrompt} a 0`,
          ]}
        />
        <Lista
          titulo="Verificador"
          retraso={0.3}
          items={[
            "Revisa cada frase abans de dir-la",
            "Una xifra sense respatller es regenera; si torna a fallar, «no ho sé amb seguretat» i deriva",
            `Afirmacions «tens dret»: de ${SEGURETAT_ABLACIO.elegibilitatPrompt} a 0`,
          ]}
        />
        <Lista
          titulo="Crisi, abans del model"
          aina
          retraso={0.45}
          items={["Regles en català i castellà: suïcidi, violència, emergència", "Resposta fixa amb el 112, el 024 o el 900 900 120 (016 en castellà)", "Passa a una persona i tanca"]}
        />
      </div>
    </Respuesta>
  );
}

/** docs/plan.md «Normativa» y «Alucinaciones». */
export function Normativa(_: PropsDiapositiva) {
  return (
    <Respuesta pregunta="AI Act i RGPD?" titular="Diu que és una màquina, no decideix drets i a la demo no hi ha cap dada real.">
      <div className="grid grid-cols-2 gap-[2.4cqw]">
        <Lista
          titulo="AI Act"
          items={[
            "Art. 50: la trucada comença amb «Sóc un assistent automàtic…»",
            "No diu mai si algú té dret a una ajuda: així evitem l'alt risc de l'annex III 5(a)",
          ]}
        />
        <Lista
          titulo="RGPD"
          retraso={0.3}
          items={[
            "Base jurídica: art. 6.1.e. DNI, ingressos i discapacitat (dada especial de l'art. 9)",
            "A la demo, identitats fictícies, DNI emmascarats i cap àudio desat",
            "En producció: EIPD, Twilio com a encarregat a la UE i GPU pròpia",
            <>
              Llei 10/2025: obliga l&apos;Estat (art. 2.7), no la Generalitat. La complim igualment: una persona a demanda, en qualsevol moment (art. 8.2)
            </>,
          ]}
        />
      </div>
    </Respuesta>
  );
}

/** docs/ainakit.md «Licencias», docs/plan.md «TTS» y las fichas de Hugging Face (consultadas el 28/11). */
export function Llicencies(_: PropsDiapositiva) {
  return (
    <Respuesta
      pregunta="Podeu fer servir aquests models?"
      titular="El model i l'ASR són Apache 2.0. La veu de la demo, OmniVoice, és no comercial."
    >
      <div className="grid grid-cols-[1.3fr_1fr] gap-[3cqw]">
        <div>
          <Fila nombre="salamandra-7b-fc-2607" nota="BSC-LT · l'agent" valor="Apache 2.0" />
          <Fila nombre="faster-whisper-large-v3-ca-punctuated-3370h" nota="BSC-LT · l'ASR" valor="Apache 2.0" />
          <Fila nombre="k2-fsa/OmniVoice" nota="la veu de la demo, en català i castellà. Pesos CC BY-NC" valor={<span className="text-avis">CC BY-NC</span>} />
          <Fila nombre="OpenSLR 69 (català)" nota="el locutor que clona OmniVoice; cal citar-lo" valor="CC BY-SA 4.0" />
          <Fila nombre="matxa-tts-v2-ca-multiaccent-graphemes" nota="BSC-LT · la veu de reserva. Llicència pròpia no comercial (RO-NC OpenRAIL-M)" valor={<span className="text-avis">NC</span>} />
        </div>
        <Lista
          titulo="Per a producció"
          aina
          retraso={0.35}
          items={[
            "Una veu catalana amb llicència comercial: matxa-tts-cat-multispeaker (Apache 2.0)",
            "El catàleg de tràmits, amb la llicència oberta d'ús d'informació de Catalunya: cita la font i la data",
            "Les bases (§13.3) donen al BSC una llicència exclusiva sobre el que es fa al hack",
          ]}
        />
      </div>
    </Respuesta>
  );
}

/** docs/cifras.md «GPU-h en MN5». */
export function Mn5(_: PropsDiapositiva) {
  const fraccion = MN5.gastades / MN5.tope;
  return (
    <Respuesta
      pregunta="Quantes hores de MareNostrum 5?"
      titular={`${num(MN5.gastades, 2)} de ${MN5.tope} GPU-h, en ${MN5.jobs} jobs.`}
      entradilla="MN5 cobra per GPU. Cada job demana el mínim i s'acaba quan acaba l'avaluació. El ciutadà simulat (Nemotron-Super-49B en FP8) cap en una sola H100."
    >
      <div className="mt-[1cqw]">
        <div className="relative h-[3.4cqw] overflow-hidden rounded-[0.8cqw] bg-fondo">
          <motion.div className="absolute inset-y-0 left-0 origin-left rounded-[0.8cqw] bg-aina" style={{ width: `${fraccion * 100}%` }} initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ duration: 0.9, delay: 0.3, ease: SUAVE }} />
        </div>
        <div className="mt-[0.6cqw] flex justify-between text-[1.1cqw] text-tinta-3 tabular-nums">
          <span>0</span>
          <span>tope dur: {MN5.tope} GPU-h</span>
        </div>
      </div>
      <div className="mt-[2.4cqw] grid grid-cols-3 gap-[2cqw]">
        <Fila nombre="El test" nota={`${TEST.tasquesTest + TEST.tasquesTransfer} tasques, k = ${TEST.k} a l'ablació`} valor={`${MN5.jobsTest} jobs`} />
        <Fila nombre="La capa B (ASR)" nota="a Colab, fora de MN5" valor="0 GPU-h" />
        <Fila nombre="Models frontera" nota="com a subagents, fora de MN5" valor="0 GPU-h" />
      </div>
    </Respuesta>
  );
}

/** docs/benchmark.md («Tareas», «Ciudadano simulado», «Agente») y la cabecera de docs/plan.md. */
export function UsIA(_: PropsDiapositiva) {
  return (
    <Respuesta pregunta="Com heu fet servir la IA?" titular="Aina al producte. Altres models, només per construir-lo i mesurar-lo.">
      <div className="grid grid-cols-2 gap-[2.4cqw]">
        <Lista titulo="Al producte" aina items={["salamandra-7b-fc + LoRA: l'agent", "Whisper ca del BSC: l'ASR", "Matxa: la veu de reserva"]} />
        <Lista
          titulo="Per construir-lo"
          retraso={0.3}
          items={[
            "Les tasques del benchmark, generades amb subagents i revisades a mà",
            "El ciutadà simulat: Nemotron-Super-49B, que no és candidat",
            "Mestres del LoRA: qwen3.5-4b i mistral-small-3.2",
            "El sostre: models frontera dins el seu propi harness",
            <>
              El codi i la revisió del pla: <Pendent className="text-[0.9em]" />
            </>,
          ]}
        />
      </div>
    </Respuesta>
  );
}
