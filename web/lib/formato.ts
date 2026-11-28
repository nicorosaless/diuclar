// Las cifras, como se escriben en catalán: coma decimal y punto de miles («2.322.402», «67,4 %»).

const enters = new Intl.NumberFormat("ca-ES", { maximumFractionDigits: 0, useGrouping: "always" });

/** Un número con `decimales` fijos. `signo` añade el «+» de las diferencias. */
export function num(valor: number, decimales = 0, signo = false): string {
  const texto = new Intl.NumberFormat("ca-ES", { minimumFractionDigits: decimales, maximumFractionDigits: decimales, useGrouping: "always" })
    .format(Math.abs(valor));
  const menos = valor < 0 ? "−" : signo && valor > 0 ? "+" : "";
  return `${menos}${texto}`;
}

export function enter(valor: number): string {
  return enters.format(valor);
}

/** Un porcentaje en puntos: 67.4 → «67,4 %». */
export function pct(valor: number, decimales = 1): string {
  return `${num(valor, decimales)} %`;
}

/** Un IC del 95 %: «IC 95 % 25,3 a 46,1». */
export function ic(par: readonly [number, number], decimales = 1): string {
  return `IC 95 % ${num(par[0], decimales)} a ${num(par[1], decimales)}`;
}

/** Segundos como «m:ss». */
export function minutos(segundos: number): string {
  const s = Math.max(Math.floor(segundos), 0);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
