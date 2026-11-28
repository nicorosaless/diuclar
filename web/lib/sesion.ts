// El cronómetro del pitch: el total y el de cada parte. Se guarda en sessionStorage para que recargar la pestaña a
// mitad del pitch no lo ponga a cero.

export interface Reloj {
  inicio: number | null;
  /** Cuándo se paró (al entrar en el anexo). `null` mientras corre. */
  fin: number | null;
  /** Cuándo se entró por primera vez en cada parte, por su índice. */
  partes: Record<number, number>;
}

export const RELOJ_PARADO: Reloj = { inicio: null, fin: null, partes: {} };

export type AccionReloj = { tipo: "arrancar"; parte: number } | { tipo: "entrar"; parte: number } | { tipo: "parar" } | { tipo: "borrar" };

/**
 * Arranca con el primer avance, apunta la primera entrada en cada parte, se para una sola vez y solo vuelve a cero
 * si se borra. Volver atrás a una parte ya empezada no reinicia su tiempo.
 */
export function siguienteReloj(reloj: Reloj, accion: AccionReloj, ahora: number): Reloj {
  if (accion.tipo === "borrar") return RELOJ_PARADO;
  if (accion.tipo === "parar") return reloj.inicio !== null && reloj.fin === null ? { ...reloj, fin: ahora } : reloj;
  if (reloj.fin !== null) return reloj;
  if (accion.tipo === "arrancar" && reloj.inicio === null) return { inicio: ahora, fin: null, partes: { [accion.parte]: ahora } };
  if (reloj.inicio === null || accion.parte in reloj.partes) return reloj;
  return { ...reloj, partes: { ...reloj.partes, [accion.parte]: ahora } };
}

/** Segundos desde el arranque. */
export function segundosTotales(reloj: Reloj, ahora: number): number {
  if (reloj.inicio === null) return 0;
  return Math.max(((reloj.fin ?? ahora) - reloj.inicio) / 1000, 0);
}

/**
 * Segundos dentro de una parte: desde que se entró en ella hasta que se entró en la siguiente que ya se ha empezado,
 * o hasta ahora si es la última empezada.
 */
export function segundosDeParte(reloj: Reloj, parte: number, ahora: number): number {
  const entrada = reloj.partes[parte];
  if (entrada === undefined) return 0;
  const despues = Object.entries(reloj.partes)
    .filter(([indice, momento]) => Number(indice) > parte && momento >= entrada)
    .map(([, momento]) => momento);
  const salida = despues.length ? Math.min(...despues) : (reloj.fin ?? ahora);
  return Math.max((salida - entrada) / 1000, 0);
}

const CLAVE = "aina012.reloj";

export function leerReloj(): Reloj {
  try {
    const guardado = JSON.parse(window.sessionStorage.getItem(CLAVE) ?? "null") as Partial<Reloj> | null;
    if (guardado && (typeof guardado.inicio === "number" || guardado.inicio === null))
      return { inicio: guardado.inicio, fin: typeof guardado.fin === "number" ? guardado.fin : null, partes: guardado.partes ?? {} };
  } catch {
    // Sin almacenamiento o con un valor roto, el reloj empieza de cero.
  }
  return RELOJ_PARADO;
}

export function moverReloj(accion: AccionReloj): Reloj {
  const reloj = siguienteReloj(leerReloj(), accion, Date.now());
  try {
    window.sessionStorage.setItem(CLAVE, JSON.stringify(reloj));
  } catch {
    // El cronómetro sigue funcionando dentro de la pestaña aunque no se pueda guardar.
  }
  return reloj;
}
