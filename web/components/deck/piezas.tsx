"use client";

// Las piezas que comparten las diapositivas. Dentro del lienzo todo se mide en cqw, para que la diapositiva sea la
// misma a cualquier tamaño de pantalla.

import { motion } from "motion/react";

export interface PropsDiapositiva {
  /** El paso dentro de la diapositiva: 0 al entrar, y uno más por cada avance. */
  clic: number;
  /** Salta a una diapositiva del anexo por su título. Lo usa el índice. */
  irA: (titulo: string) => void;
}

export const SUAVE = [0.4, 0, 0.2, 1] as const;

// Los mismos colores que `app/globals.css`, para el SVG.
export const COLOR = {
  papel: "#fbfaf7",
  tinta: "#15161a",
  tinta2: "#52535b",
  tinta3: "#8a8b93",
  linea: "#e6e3dc",
  linea2: "#d4d0c7",
  gris: "#c9c6be",
  aina: "#2447d6",
  ainaTinta: "#1a36a8",
  ainaSuave: "#e9edfc",
  pendent: "#a85d06",
} as const;

export function Marca({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-[0.55em] font-semibold tracking-tight whitespace-nowrap ${className}`}>
      <span aria-hidden className="inline-grid h-[1.2em] place-items-center rounded-[0.3em] bg-tinta px-[0.4em] font-mono text-[0.6em] leading-none font-semibold text-white">
        012
      </span>
      Digui
    </span>
  );
}

/** La frase de una diapositiva en vivo: grande, arriba a la izquierda. */
export function Frase({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <motion.h1
      className={`max-w-[84cqw] text-[3.9cqw] leading-[1.08] font-semibold tracking-[-0.035em] text-balance ${className}`}
      initial={{ opacity: 0, y: "0.8cqw" }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: SUAVE }}
    >
      {children}
    </motion.h1>
  );
}

export function Aparece({ children, retraso = 0, className = "" }: { children: React.ReactNode; retraso?: number; className?: string }) {
  return (
    <motion.div className={className} initial={{ opacity: 0, y: "0.5cqw" }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45, delay: retraso, ease: SUAVE }}>
      {children}
    </motion.div>
  );
}

/** Un paso de una diapositiva en vivo: aparece con su clic y se queda. Antes de su clic ocupa su sitio, invisible. */
export function Paso({ visible, children, className = "" }: { visible: boolean; children: React.ReactNode; className?: string }) {
  return (
    <motion.div className={className} initial={false} animate={{ opacity: visible ? 1 : 0, y: visible ? 0 : "0.6cqw" }} transition={{ duration: 0.45, ease: SUAVE }}>
      {children}
    </motion.div>
  );
}

/** El marco de las diapositivas en vivo: debajo de la barra, con márgenes generosos. */
export function EnVivo({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`flex h-full flex-col px-[6cqw] pt-[8.2cqw] pb-[4.6cqw] ${className}`}>{children}</div>;
}

/**
 * El marco de las diapositivas del anexo: la pregunta tal como la haría el jurado, la respuesta corta como titular,
 * una frase debajo si hace falta y la evidencia en lo que queda.
 */
export function Respuesta({ pregunta, titular, entradilla, children }: { pregunta: string; titular: React.ReactNode; entradilla?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="flex h-full flex-col px-[6cqw] pt-[2.4cqw] pb-[4cqw]">
      <p className="mb-[0.6cqw] text-[1.45cqw] leading-[1.25] font-medium text-tinta-3">«{pregunta}»</p>
      <motion.h1
        className="max-w-[86cqw] text-[2.6cqw] leading-[1.1] font-semibold tracking-[-0.03em] text-balance"
        initial={{ opacity: 0, y: "0.6cqw" }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, ease: SUAVE }}
      >
        {titular}
      </motion.h1>
      {entradilla && (
        <Aparece retraso={0.15} className="mt-[1cqw] max-w-[80cqw] text-[1.5cqw] leading-[1.38] text-tinta-2">
          {entradilla}
        </Aparece>
      )}
      <div className="mt-[2cqw] flex min-h-0 flex-1 flex-col">{children}</div>
    </div>
  );
}

/** Una cifra que aún no existe. Se ve a distancia: así no se presenta sin darse cuenta. */
export function Pendent({ que, className = "" }: { que?: string; className?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-[0.4em] rounded-[0.4em] border-[0.12em] border-dashed border-pendent bg-pendent-suave px-[0.45em] py-[0.08em] align-baseline font-semibold tracking-normal text-pendent ${className}`}
      title={que ? `Pendent: ${que}` : "Pendent"}
    >
      pendent
    </span>
  );
}

/** Una cifra grande con la frase que dice qué es. Con `valor` nulo, el marcador de pendiente. */
export function Cifra({ valor, children, aina = false, className = "", tamano = "text-[5.2cqw]" }: { valor: React.ReactNode | null; children: React.ReactNode; aina?: boolean; className?: string; tamano?: string }) {
  return (
    <div className={className}>
      <p className={`${tamano} leading-none font-semibold tracking-[-0.045em] whitespace-nowrap tabular-nums ${aina ? "text-aina" : ""}`}>
        {valor === null ? <Pendent className="text-[0.5em]" /> : valor}
      </p>
      <p className="mt-[0.9cqw] max-w-[26cqw] text-[1.35cqw] leading-[1.35] text-pretty text-tinta-2">{children}</p>
    </div>
  );
}

export function Rotulo({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <p className={`text-[0.95cqw] font-semibold tracking-[0.08em] text-tinta-3 uppercase ${className}`}>{children}</p>;
}

/** Un dato de lista con la cifra a la derecha, para el anexo. */
export function Fila({ nombre, valor, nota, fuerte = false }: { nombre: React.ReactNode; valor: React.ReactNode; nota?: React.ReactNode; fuerte?: boolean }) {
  return (
    <div className="grid grid-cols-[1fr_auto] items-baseline gap-x-[2cqw] border-b border-linea py-[0.85cqw]">
      <div>
        <p className={`text-[1.35cqw] leading-[1.25] ${fuerte ? "font-semibold" : "font-medium"}`}>{nombre}</p>
        {nota && <p className="mt-[0.2cqw] text-[1.05cqw] leading-[1.3] text-tinta-3">{nota}</p>}
      </div>
      <p className={`text-right text-[2cqw] leading-none font-semibold tracking-[-0.03em] tabular-nums ${fuerte ? "text-aina" : ""}`}>{valor}</p>
    </div>
  );
}
