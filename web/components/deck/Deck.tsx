"use client";

import { AnimatePresence, motion } from "motion/react";
import { useCallback, useEffect, useState } from "react";
import { minutos } from "@/lib/formato";
import { leerReloj, moverReloj, type Reloj, RELOJ_PARADO, segundosDeParte, segundosTotales } from "@/lib/sesion";
import { AbansIAra, Asr, Dades, Higiene, Index, Llicencies, Mn5, Normativa, Salvaguardes, Teclat, TextIVeu, UsIA } from "./anexo";
import { Marca, type PropsDiapositiva } from "./piezas";
import { Arquitectura, Benchmark, CONSOLA_PER_DEFECTE, Demo, Desplegament, Problema, Tancament } from "./vivo";

interface Entrada {
  titulo: string;
  /** Cuántos pasos tiene dentro, además del primero, antes de pasar a la siguiente. */
  clics: number;
  Contenido: (props: PropsDiapositiva) => React.ReactNode;
  /** La demo: la consola del operador a pantalla completa, debajo de la barra. */
  demo?: boolean;
}

interface Parte {
  nombre: string;
  /** Lo que dura en el guion. La barra de arriba reparte el ancho según esto. */
  segundos: number;
  diapositivas: number[];
}

// El recorrido en vivo: una diapositiva por parte. La demo, en el centro, es la consola en un iframe.
const EN_VIVO: Entrada[] = [
  { titulo: "Problema", clics: 3, Contenido: Problema },
  { titulo: "Arquitectura", clics: 1, Contenido: Arquitectura },
  { titulo: "Demo", clics: 0, Contenido: () => null, demo: true },
  { titulo: "Benchmark", clics: 2, Contenido: Benchmark },
  { titulo: "Desplegament", clics: 2, Contenido: Desplegament },
  { titulo: "Tancament", clics: 1, Contenido: Tancament },
];
// El guion de 5:00. Cambiar un tiempo aquí cambia la barra y el cronómetro.
const PARTES: Parte[] = [
  { nombre: "Problema", segundos: 30, diapositivas: [0] },
  { nombre: "Idea", segundos: 20, diapositivas: [1] },
  { nombre: "Demo", segundos: 150, diapositivas: [2] },
  { nombre: "Benchmark", segundos: 50, diapositivas: [3] },
  { nombre: "Desplegament", segundos: 30, diapositivas: [4] },
  { nombre: "Tancament", segundos: 20, diapositivas: [5] },
];
const SEGUNDOS_DEL_PITCH = PARTES.reduce((total, parte) => total + parte.segundos, 0);

// El anexo: un banco de respuestas a las preguntas del jurado, con un índice delante. No cuenta en el cronómetro.
const ANEXO: Entrada[] = [
  { titulo: "Índex", clics: 0, Contenido: Index },
  { titulo: "Abans i ara", clics: 0, Contenido: AbansIAra },
  { titulo: "Dades", clics: 0, Contenido: Dades },
  { titulo: "Higiene", clics: 0, Contenido: Higiene },
  { titulo: "Text i veu", clics: 0, Contenido: TextIVeu },
  { titulo: "Teclat", clics: 0, Contenido: Teclat },
  { titulo: "ASR", clics: 0, Contenido: Asr },
  { titulo: "Salvaguardes", clics: 0, Contenido: Salvaguardes },
  { titulo: "Normativa", clics: 0, Contenido: Normativa },
  { titulo: "Llicències", clics: 0, Contenido: Llicencies },
  { titulo: "MN5", clics: 0, Contenido: Mn5 },
  { titulo: "Ús d'IA", clics: 0, Contenido: UsIA },
];
const TODAS = [...EN_VIVO, ...ANEXO];
const PRIMERA_DEL_ANEXO = EN_VIVO.length;
const INDICE = PRIMERA_DEL_ANEXO;

const parteDe = (diapositiva: number) => PARTES.findIndex((p) => p.diapositivas.includes(diapositiva));

/** El número de una diapositiva en vivo, por su parte (1, 2… o 2.1, 2.2… si una parte tiene varias). En el anexo, A1, A2… */
function numeroDe(diapositiva: number): string {
  if (diapositiva >= PRIMERA_DEL_ANEXO) return diapositiva === INDICE ? "A" : `A${diapositiva - PRIMERA_DEL_ANEXO}`;
  const parte = parteDe(diapositiva);
  const { diapositivas } = PARTES[parte];
  return diapositivas.length > 1 ? `${parte + 1}.${diapositivas.indexOf(diapositiva) + 1}` : `${parte + 1}`;
}

interface Posicion {
  diapositiva: number;
  clic: number;
}

function leerPosicion(): Posicion {
  const parametros = new URLSearchParams(window.location.search);
  const diapositiva = Math.min(Math.max(Number(parametros.get("d") ?? 1) - 1 || 0, 0), TODAS.length - 1);
  const clic = Math.min(Math.max(Number(parametros.get("clicks") ?? 0) || 0, 0), TODAS[diapositiva].clics);
  return { diapositiva, clic };
}

/** La URL de una posición. `?consola=` se conserva: permite cambiar la consola sin recompilar. */
function consulta({ diapositiva, clic }: Posicion): string {
  const anterior = new URLSearchParams(window.location.search);
  const parametros = new URLSearchParams();
  if (diapositiva > 0) parametros.set("d", String(diapositiva + 1));
  if (clic > 0) parametros.set("clicks", String(clic));
  const consola = anterior.get("consola");
  if (consola) parametros.set("consola", consola);
  const texto = parametros.toString();
  return texto ? `?${texto}` : "";
}

/** Hace que el componente se vuelva a pintar cada `ms` mientras `activo`. */
function useAhora(activo: boolean, ms = 250): number {
  const [ahora, setAhora] = useState(() => Date.now());
  useEffect(() => {
    if (!activo) return;
    const intervalo = setInterval(() => setAhora(Date.now()), ms);
    return () => clearInterval(intervalo);
  }, [activo, ms]);
  return ahora;
}

function Cronometro({ reloj, parte, ahora }: { reloj: Reloj; parte: number; ahora: number }) {
  const total = segundosTotales(reloj, ahora);
  const enParte = parte >= 0 ? segundosDeParte(reloj, parte, ahora) : 0;
  const presupuesto = parte >= 0 ? PARTES[parte].segundos : 0;
  return (
    <span className="flex items-baseline gap-[0.8cqw] font-mono tabular-nums">
      {parte >= 0 && (
        <span className={enParte > presupuesto ? "font-semibold text-avis" : "text-tinta"}>
          {PARTES[parte].nombre} {minutos(enParte)}/{minutos(presupuesto)}
        </span>
      )}
      <span className={total > SEGUNDOS_DEL_PITCH ? "text-avis" : "text-tinta-3"}>
        {minutos(total)}/{minutos(SEGUNDOS_DEL_PITCH)}
        {reloj.fin !== null && " · parat"}
      </span>
    </span>
  );
}

export function Deck() {
  const [posicion, setPosicion] = useState<Posicion>({ diapositiva: 0, clic: 0 });
  const [verCronometro, setVerCronometro] = useState(false);
  const [reloj, setReloj] = useState<Reloj>(RELOJ_PARADO);
  const [consola, setConsola] = useState(CONSOLA_PER_DEFECTE);
  // Desde dónde se saltó al anexo con la tecla A, para volver al mismo sitio.
  const [antesDelAnexo, setAntesDelAnexo] = useState<Posicion | null>(null);
  // La URL manda al abrir (`?d=3&clicks=1`); después la posición manda sobre la URL.
  const [leida, setLeida] = useState(false);

  useEffect(() => {
    setPosicion(leerPosicion());
    setReloj(leerReloj());
    const pedida = new URLSearchParams(window.location.search).get("consola");
    if (pedida) setConsola(pedida);
    setLeida(true);
  }, []);

  useEffect(() => {
    if (!leida) return;
    window.history.replaceState(null, "", consulta(posicion) || window.location.pathname);
  }, [posicion, leida]);

  const enAnexo = posicion.diapositiva >= PRIMERA_DEL_ANEXO;
  const parteActual = enAnexo ? -1 : parteDe(posicion.diapositiva);

  // El cronómetro mide el recorrido en vivo: apunta cuándo se entra en cada parte y se para al entrar en el anexo.
  useEffect(() => {
    if (!leida) return;
    if (enAnexo) setReloj(moverReloj({ tipo: "parar" }));
    else setReloj(moverReloj({ tipo: "entrar", parte: parteActual }));
  }, [leida, enAnexo, parteActual]);

  // La barra de la demo se llena con el tiempo, no con clics: se repinta mientras corre.
  const ahora = useAhora(verCronometro || EN_VIVO[posicion.diapositiva]?.demo === true || (reloj.inicio !== null && reloj.fin === null));

  const avanzar = useCallback(() => {
    const { diapositiva, clic } = posicion;
    if (diapositiva < PRIMERA_DEL_ANEXO) setReloj(moverReloj({ tipo: "arrancar", parte: parteDe(diapositiva) }));
    if (clic < TODAS[diapositiva].clics) setPosicion({ diapositiva, clic: clic + 1 });
    else if (diapositiva < TODAS.length - 1) setPosicion({ diapositiva: diapositiva + 1, clic: 0 });
    // Tras la última respuesta se vuelve al índice.
    else setPosicion({ diapositiva: INDICE, clic: 0 });
  }, [posicion]);

  const retroceder = useCallback(() => {
    const { diapositiva, clic } = posicion;
    if (clic > 0) setPosicion({ diapositiva, clic: clic - 1 });
    else if (diapositiva > 0) setPosicion({ diapositiva: diapositiva - 1, clic: TODAS[diapositiva - 1].clics });
  }, [posicion]);

  // A abre el índice del anexo desde cualquier sitio. En el índice, A vuelve a donde se estaba en el recorrido.
  const alAnexo = useCallback(() => {
    if (posicion.diapositiva === INDICE) {
      setPosicion(antesDelAnexo ?? { diapositiva: PRIMERA_DEL_ANEXO - 1, clic: TODAS[PRIMERA_DEL_ANEXO - 1].clics });
      setAntesDelAnexo(null);
    } else {
      if (!enAnexo) setAntesDelAnexo(posicion);
      setPosicion({ diapositiva: INDICE, clic: 0 });
    }
  }, [enAnexo, antesDelAnexo, posicion]);

  const volverDelAnexo = useCallback(() => {
    if (!enAnexo) return;
    setPosicion(antesDelAnexo ?? { diapositiva: PRIMERA_DEL_ANEXO - 1, clic: TODAS[PRIMERA_DEL_ANEXO - 1].clics });
    setAntesDelAnexo(null);
  }, [enAnexo, antesDelAnexo]);

  const irA = useCallback(
    (titulo: string) => {
      const indice = ANEXO.findIndex((entrada) => entrada.titulo === titulo);
      if (indice < 0) return;
      if (!enAnexo) setAntesDelAnexo(posicion);
      setPosicion({ diapositiva: PRIMERA_DEL_ANEXO + indice, clic: 0 });
    },
    [enAnexo, posicion],
  );

  useEffect(() => {
    const alPulsar = (evento: KeyboardEvent) => {
      if (evento.metaKey || evento.ctrlKey || evento.altKey) return;
      const tecla = evento.key.length === 1 ? evento.key.toLowerCase() : evento.key;
      if (["ArrowRight", " ", "PageDown", "Enter"].includes(tecla)) {
        evento.preventDefault();
        avanzar();
      } else if (["ArrowLeft", "PageUp", "Backspace"].includes(tecla)) {
        evento.preventDefault();
        retroceder();
      } else if (tecla === "Home") {
        setPosicion({ diapositiva: 0, clic: 0 });
        setAntesDelAnexo(null);
        setReloj(moverReloj({ tipo: "borrar" }));
      } else if (tecla === "a") alAnexo();
      else if (tecla === "Escape") volverDelAnexo();
      else if (tecla === "t") setVerCronometro((visible) => !visible);
      else if (tecla === "f") {
        if (document.fullscreenElement) void document.exitFullscreen();
        else void document.documentElement.requestFullscreen();
      }
    };
    window.addEventListener("keydown", alPulsar);
    return () => window.removeEventListener("keydown", alPulsar);
  }, [avanzar, retroceder, alAnexo, volverDelAnexo]);

  const actual = TODAS[posicion.diapositiva];
  const { Contenido } = actual;

  /** Cuánto está hecha una parte: por clics en las diapositivas, por tiempo en la demo. */
  const lleno = (parte: Parte, indice: number) => {
    const [primera] = parte.diapositivas;
    if (enAnexo) return 1;
    if (posicion.diapositiva > parte.diapositivas[parte.diapositivas.length - 1]) return 1;
    if (posicion.diapositiva < primera) return 0;
    if (EN_VIVO[primera].demo) return reloj.inicio === null ? 0 : Math.min(segundosDeParte(reloj, indice, ahora) / parte.segundos, 1);
    const dentro = parte.diapositivas.indexOf(posicion.diapositiva);
    return (dentro + (posicion.clic + 1) / (actual.clics + 1)) / parte.diapositivas.length;
  };

  return (
    <main className="fixed inset-0 grid place-items-center overflow-hidden bg-fondo">
      <div className="lienzo relative cursor-default overflow-hidden bg-papel select-none" onClick={avanzar}>
        <header className="absolute inset-x-0 top-0 z-20 flex h-[5.6cqw] items-center gap-[2.2cqw] px-[4cqw]">
          <Marca className="text-[1.5cqw]" />
          {enAnexo ? (
            <>
              <span className="rounded-full bg-tinta px-[0.9cqw] py-[0.25cqw] text-[0.9cqw] font-medium text-white">Annex</span>
              {/* El índice, siempre a la vista: un clic salta a la respuesta. */}
              <nav className="flex flex-1 flex-wrap items-center gap-x-[1cqw] gap-y-[0.2cqw]" aria-label="Índex de l'annex">
                {ANEXO.map((diapositiva, indice) => {
                  const activa = PRIMERA_DEL_ANEXO + indice === posicion.diapositiva;
                  return (
                    <button
                      key={diapositiva.titulo}
                      type="button"
                      aria-current={activa ? "page" : undefined}
                      className={`border-b-[0.16cqw] pb-[0.15cqw] text-[0.88cqw] font-medium whitespace-nowrap transition-colors ${activa ? "border-tinta text-tinta" : "border-transparent text-tinta-3 hover:text-tinta"}`}
                      onClick={(evento) => {
                        evento.stopPropagation();
                        setPosicion({ diapositiva: PRIMERA_DEL_ANEXO + indice, clic: 0 });
                      }}
                    >
                      {diapositiva.titulo}
                    </button>
                  );
                })}
              </nav>
            </>
          ) : (
            // Las seis partes del guion, con el ancho de lo que duran: la demo ocupa la mitad.
            <ol className="flex flex-1 items-start gap-[0.9cqw]">
              {PARTES.map((parte, numero) => {
                const activa = numero === parteActual;
                const demo = EN_VIVO[parte.diapositivas[0]].demo;
                const pasada = demo && reloj.inicio !== null && segundosDeParte(reloj, numero, ahora) > parte.segundos;
                return (
                  <li key={parte.nombre} className="min-w-[7.4cqw]" style={{ flex: `${parte.segundos} 1 0` }} aria-current={activa ? "step" : undefined}>
                    <div className="h-[0.3cqw] overflow-hidden rounded-full bg-linea">
                      <motion.div
                        className={`h-full origin-left rounded-full ${pasada ? "bg-avis" : demo ? "bg-aina" : "bg-tinta"}`}
                        initial={false}
                        animate={{ scaleX: lleno(parte, numero) }}
                        transition={demo ? { duration: 0.25, ease: "linear" } : { duration: 0.45, ease: [0.4, 0, 0.2, 1] }}
                      />
                    </div>
                    <span className={`mt-[0.5cqw] block truncate text-[0.85cqw] font-medium transition-colors ${activa ? "text-tinta" : "text-tinta-3"}`}>
                      <span className="mr-[0.35em] font-mono text-tinta-3">{numero + 1}</span>
                      {parte.nombre}
                    </span>
                  </li>
                );
              })}
            </ol>
          )}
          <span className="flex min-w-[10cqw] justify-end text-[0.9cqw] whitespace-nowrap text-tinta-3">
            {verCronometro ? <Cronometro reloj={reloj} parte={parteActual} ahora={ahora} /> : "Aina Hack 2026"}
          </span>
        </header>

        <AnimatePresence mode="wait">
          <motion.section
            key={posicion.diapositiva}
            // La demo y el anexo empiezan debajo de la barra; las demás ocupan todo el lienzo.
            className={actual.demo || enAnexo ? "absolute inset-x-0 top-[5.6cqw] bottom-0" : "absolute inset-0"}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.28, ease: [0.4, 0, 0.2, 1] }}
          >
            {actual.demo ? (
              <div className="size-full border-t border-linea">
                <Demo consola={consola} />
              </div>
            ) : (
              <Contenido clic={posicion.clic} irA={irA} />
            )}
          </motion.section>
        </AnimatePresence>

        {!actual.demo && (
          <span className="absolute right-[2.4cqw] bottom-[1.3cqw] font-mono text-[0.95cqw] text-tinta-3 tabular-nums" aria-label="Número de diapositiva">
            {numeroDe(posicion.diapositiva)}
          </span>
        )}
        {posicion.diapositiva === 0 && posicion.clic === 0 && reloj.inicio === null && (
          <span className="absolute right-[5cqw] bottom-[1.3cqw] text-[0.95cqw] text-tinta-3">→ avança i arrenca el rellotge · A preguntes · T cronòmetre · F pantalla completa</span>
        )}
        {enAnexo && <span className="absolute right-[5cqw] bottom-[1.3cqw] text-[0.95cqw] text-tinta-3">A índex · Esc torna a la presentació</span>}
      </div>
    </main>
  );
}
