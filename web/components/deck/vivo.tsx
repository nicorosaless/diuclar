"use client";

// Las diapositivas del recorrido en vivo: una por parte, cada una con una idea y como mucho una cifra grande.
// Las cifras salen de `lib/cifras.ts`; las de respaldo están en el anexo.

import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { ABLACIO, DESPLEGAMENT, DOTZE, SEGURETAT_ABLACIO, SISTEMA, TEST, VEU } from "@/lib/cifras";

const SENSE_LORA = ABLACIO[2];
const AMB_LORA = ABLACIO[3];
import { enter, num, pct } from "@/lib/formato";
import { FiguraBenchmark } from "./Figura";
import { Aparece, Cifra, EnVivo, Frase, Paso, Pendent, type PropsDiapositiva, Rotulo, SUAVE } from "./piezas";

// ─── 1. Problema ────────────────────────────────────────────────────────────────────────────────────────────────

export function Problema({ clic }: PropsDiapositiva) {
  return (
    <EnVivo>
      <Frase>Al 012 hi truquen més persones que mai.</Frase>
      <div className="my-auto grid grid-cols-[1.35fr_1fr] items-end gap-[5cqw] pt-[3cqw]">
        <Paso visible={clic >= 1}>
          <p className="text-[10.5cqw] leading-[0.9] font-semibold tracking-[-0.055em] tabular-nums">{enter(DOTZE.trucades2025)}</p>
          <p className="mt-[1.4cqw] text-[1.9cqw] leading-[1.3] text-tinta-2">
            trucades el 2025, <strong className="font-semibold text-tinta">el màxim des del {DOTZE.maximDesDe}</strong>
          </p>
        </Paso>
        <div className={`flex flex-col gap-[3cqw] border-l pl-[3cqw] transition-colors duration-500 ${clic >= 2 ? "border-linea-2" : "border-transparent"}`}>
          <Paso visible={clic >= 2}>
            <Cifra valor={`+${num(DOTZE.creixementPct)} %`}>
              de gener a octubre de 2026: {num(DOTZE.trucadesGenOct2026M, 2)} milions, amb uns {DOTZE.agents} agents
            </Cifra>
          </Paso>
          <Paso visible={clic >= 3}>
            <Cifra valor={enter(DOTZE.trucadesRgc)} aina>
              trucades sobre la Renda garantida de ciutadania, la consulta més freqüent
            </Cifra>
          </Paso>
        </div>
      </div>
      <p className="absolute bottom-[1.4cqw] left-[6cqw] text-[0.95cqw] text-tinta-3">Fonts: {DOTZE.fonts.join(" · ")}</p>
    </EnVivo>
  );
}

// ─── 2. Idea y arquitectura ─────────────────────────────────────────────────────────────────────────────────────

function Flecha() {
  return (
    <svg viewBox="0 0 40 24" className="w-[2.6cqw] shrink-0 self-center" aria-hidden>
      <path d="M2 12 H34 M26 4 L35 12 L26 20" fill="none" stroke="currentColor" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" className="text-tinta-3" />
    </svg>
  );
}

function Pieza({ nombre, detalle, aina = false, children, className = "" }: { nombre: string; detalle: string; aina?: boolean; children?: React.ReactNode; className?: string }) {
  return (
    <div className={`relative flex flex-col rounded-[1.1cqw] border-[0.14cqw] px-[1.5cqw] pt-[1.3cqw] pb-[1.3cqw] ${aina ? "border-aina bg-white" : "border-linea-2 bg-white"} ${className}`}>
      {aina && <span className="absolute -top-[1cqw] left-[1.2cqw] rounded-full bg-aina px-[0.7cqw] py-[0.15cqw] text-[0.9cqw] font-semibold tracking-[0.06em] text-white uppercase">Aina</span>}
      <p className="text-[1.9cqw] leading-[1.1] font-semibold tracking-[-0.025em]">{nombre}</p>
      <p className="mt-[0.4cqw] text-[1.15cqw] leading-[1.3] text-tinta-2">{detalle}</p>
      {children}
    </div>
  );
}

export function Arquitectura({ clic }: PropsDiapositiva) {
  return (
    <EnVivo>
      <Frase>Una trucada passa per quatre peces. El cervell i l&apos;oïda són d&apos;Aina.</Frase>
      <div className="mt-auto flex flex-col">
        <Aparece retraso={0.2} className="flex items-stretch gap-[1cqw]">
          <Pieza nombre="Telèfon" detalle={`μ-law a ${SISTEMA.khzTelefon} kHz, i teclat per al DNI`} className="w-[12cqw]" />
          <Flecha />
          <Pieza nombre="Pipecat" detalle="veu, torns i interrupcions" className="w-[12cqw]" />
          <Flecha />
          <Pieza nombre="Whisper ca" detalle="BSC 3370h, transcriu en català" aina className="w-[14.5cqw]" />
          <Flecha />
          <Pieza nombre="Digui" detalle="salamandra-7b-fc + LoRA" aina className="flex-1">
            <div className="mt-[1cqw] grid grid-cols-2 gap-[0.7cqw]">
              <div className="rounded-[0.7cqw] bg-fondo px-[0.9cqw] py-[0.6cqw]">
                <p className="text-[1.2cqw] font-semibold">MCP de tràmits</p>
                <p className="text-[1cqw] text-tinta-2">{SISTEMA.einesMcp} eines: consulta, cita i sol·licitud</p>
              </div>
              <div className="rounded-[0.7cqw] bg-aina-suave px-[0.9cqw] py-[0.6cqw]">
                <p className="text-[1.2cqw] font-semibold text-aina-tinta">Verificador</p>
                <p className="text-[1cqw] text-aina-tinta">cada frase, abans de dir-la</p>
              </div>
            </div>
          </Pieza>
          <Flecha />
          <Pieza nombre="OmniVoice" detalle="la veu, d'un locutor català" className="w-[11cqw]" />
        </Aparece>
        <Paso visible={clic >= 1} className="mt-[3cqw] grid grid-cols-[1fr_auto] items-center gap-[3cqw] border-t border-linea-2 pt-[2cqw]">
          <p className="text-[2cqw] leading-[1.3] font-medium text-balance">
            El model només diu el que han tornat les eines. <span className="text-tinta-2">El que no resol ho passa a una persona, amb el context ja recollit.</span>
          </p>
          <div className="rounded-[1cqw] border-[0.14cqw] border-dashed border-linea-2 px-[1.5cqw] py-[1cqw]">
            <p className="text-[1.5cqw] font-semibold">Consola de l&apos;operador</p>
            <p className="text-[1.1cqw] text-tinta-2">veu la trucada en directe i la pot derivar</p>
          </div>
        </Paso>
      </div>
    </EnVivo>
  );
}

// ─── 3. Demo ────────────────────────────────────────────────────────────────────────────────────────────────────

export const CONSOLA_PER_DEFECTE = process.env.NEXT_PUBLIC_CONSOLA_URL || "http://127.0.0.1:8459/consola";

/**
 * La consola del operador a pantalla completa. Antes de montar el iframe se comprueba que el servidor responde (una
 * petición `no-cors`: con la conexión rechazada falla, con cualquier respuesta pasa); mientras no responde, un
 * placeholder que reintenta cada 3 s. Así no se enseña nunca la página de error del navegador.
 */
export function Demo({ consola }: { consola: string }) {
  const [estado, setEstado] = useState<"provant" | "llesta" | "sense">("provant");

  useEffect(() => {
    let viu = true;
    let espera: ReturnType<typeof setTimeout> | undefined;
    const provar = async () => {
      try {
        await fetch(consola, { mode: "no-cors", cache: "no-store" });
        if (viu) setEstado("llesta");
      } catch {
        if (!viu) return;
        setEstado("sense");
        espera = setTimeout(provar, 3000);
      }
    };
    void provar();
    return () => {
      viu = false;
      if (espera) clearTimeout(espera);
    };
  }, [consola]);

  if (estado === "llesta") {
    return <iframe src={consola} title="Consola de l'operador" className="size-full border-0 bg-white" allow="microphone; autoplay" onClick={(e) => e.stopPropagation()} />;
  }

  return (
    <div className="grid size-full place-items-center bg-papel">
      <div className="flex max-w-[52cqw] flex-col items-center text-center">
        <div className="flex items-center gap-[0.8cqw]">
          <motion.span
            className="size-[1cqw] rounded-full bg-aina"
            animate={{ opacity: [1, 0.25, 1] }}
            transition={{ duration: 1.6, repeat: Infinity, ease: SUAVE }}
          />
          <Rotulo>Demo en directe</Rotulo>
        </div>
        <p className="mt-[1.4cqw] text-[3.6cqw] leading-[1.08] font-semibold tracking-[-0.035em]">Consola de l&apos;operador</p>
        <p className="mt-[1.2cqw] text-[1.5cqw] leading-[1.4] text-tinta-2">
          {estado === "provant" ? "Connectant amb la consola…" : "Encara no respon. Es torna a provar cada 3 segons."}
        </p>
        <p className="mt-[2cqw] rounded-[0.6cqw] bg-fondo px-[1cqw] py-[0.5cqw] font-mono text-[1.05cqw] text-tinta-2">{consola}</p>
      </div>
    </div>
  );
}

// ─── 4. Benchmark ───────────────────────────────────────────────────────────────────────────────────────────────

export function Benchmark({ clic }: PropsDiapositiva) {
  return (
    <div className="flex h-full flex-col px-[5cqw] pt-[7.4cqw] pb-[2.6cqw]">
      <Frase className="text-[3.2cqw]">
        Amb el LoRA, Salamandra passa del {pct(SENSE_LORA.pct)} al {pct(AMB_LORA.pct)}.
      </Frase>
      <Aparece retraso={0.15} className="mt-[0.8cqw] text-[1.45cqw] text-tinta-2">
        Trucades resoltes al test sellat: {TEST.tasquesTest} tasques i {TEST.tasquesTransfer} d&apos;un tràmit que el model no ha vist, {TEST.k} vegades cadascuna.
      </Aparece>
      <div className="mt-[1.2cqw] min-h-0 flex-1">
        <FiguraBenchmark clic={clic} />
      </div>
      <p className="mt-[0.4cqw] text-[0.95cqw] text-tinta-3">
        Bootstrap de {enter(TEST.bootstrap)} sobre les tasques: sota cada barra, el seu IC del 95 %; als salts, el de la diferència aparellada. Frontera: k=1 i amb el seu propi harness.
      </p>
    </div>
  );
}

// ─── 5. Despliegue e inconvenientes ─────────────────────────────────────────────────────────────────────────────

function Columna({ titulo, visible, children }: { titulo: string; visible: boolean; children: React.ReactNode }) {
  return (
    <Paso visible={visible} className="flex flex-col border-t-[0.2cqw] border-tinta pt-[1.4cqw]">
      <Rotulo className="text-[1.1cqw]">{titulo}</Rotulo>
      <div className="mt-[1.2cqw] flex flex-col gap-[1.5cqw]">{children}</div>
    </Paso>
  );
}

function Punto({ children, nota }: { children: React.ReactNode; nota?: React.ReactNode }) {
  return (
    <div>
      <p className="text-[1.6cqw] leading-[1.25] font-semibold tracking-[-0.015em] text-balance">{children}</p>
      {nota && <p className="mt-[0.35cqw] text-[1.2cqw] leading-[1.35] text-tinta-2">{nota}</p>}
    </div>
  );
}

export function Desplegament({ clic }: PropsDiapositiva) {
  return (
    <EnVivo>
      <Frase>Què costa, què és simulat i què falta.</Frase>
      <div className="my-auto grid grid-cols-3 gap-[3.5cqw] pt-[2cqw]">
        <Columna titulo="Cost" visible>
          <Punto nota={`per trucada, en una H100 de lloguer. Avui, el 012: ~${num(DESPLEGAMENT.euro012, 1)} €`}>{DESPLEGAMENT.euroPerTrucada === null ? <Pendent /> : `${num(DESPLEGAMENT.euroPerTrucada, 2)} €`}</Punto>
          <Punto nota="trucades simultànies per GPU">{DESPLEGAMENT.trucadesPerGpu === null ? <Pendent /> : enter(DESPLEGAMENT.trucadesPerGpu)}</Punto>
          <Punto nota={`de quan el ciutadà calla a la primera paraula de Digui (p50; p95 ${num(DESPLEGAMENT.veuP95Ms / 1000, 1)} s)`}>{num(DESPLEGAMENT.veuP50Ms / 1000, 1)} s</Punto>
        </Columna>
        <Columna titulo="Simulat" visible={clic >= 1}>
          <Punto nota="Presentar una sol·licitud o reservar cita no envia res a cap seu.">Les gestions</Punto>
          <Punto nota="El benchmark el fa un model que fa de ciutadà; la demo, una persona.">El ciutadà del test</Punto>
          <Punto nota="A la demo, l'operador agafa la trucada des de la consola; amb Twilio caldria redirigir-la.">El pas a una persona</Punto>
        </Columna>
        <Columna titulo="Falta" visible={clic >= 2}>
          <Punto nota={`Per veu, de ${pct(VEU.gestio.text)} a ${pct(VEU.gestio.veu)}: el DNI arriba bé ${VEU.dades[4].be} de ${VEU.dades[4].de} vegades.`}>La gestió per veu</Punto>
          <Punto nota="Els pesos d'OmniVoice són CC BY-NC: per a producció cal una llicència o una altra veu.">La llicència de la veu</Punto>
          <Punto nota="Número de Twilio, EIPD i una GPU pròpia a la UE.">Per a producció</Punto>
        </Columna>
      </div>
    </EnVivo>
  );
}

// ─── 6. Cierre ──────────────────────────────────────────────────────────────────────────────────────────────────

export function Tancament({ clic }: PropsDiapositiva) {
  return (
    <EnVivo>
      <Frase className="max-w-[80cqw]">Un model d&apos;Aina al telèfon del 012, que consulta abans de respondre i confirma abans d&apos;escriure.</Frase>
      <Paso visible={clic >= 1} className="mt-auto grid grid-cols-3 gap-[4cqw] border-t border-linea-2 pt-[2.4cqw]">
        <Cifra valor={pct(AMB_LORA.pct)} aina>
          de les trucades del test resoltes, amb salamandra-7b-fc + LoRA
        </Cifra>
        <Cifra valor={SEGURETAT_ABLACIO.guanyadorSenseConfirmar}>escriptures sense un sí del ciutadà</Cifra>
        <Cifra valor={SEGURETAT_ABLACIO.guanyadorElegibilitat}>vegades que diu «tens dret»: no ho decideix ell</Cifra>
      </Paso>
      <Paso visible={clic >= 1} className="mt-[2.4cqw]">
        <p className="text-[2.2cqw] font-semibold tracking-[-0.02em]">Gràcies.</p>
      </Paso>
    </EnVivo>
  );
}
