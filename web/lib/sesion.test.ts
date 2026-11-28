import { describe, expect, it } from "vitest";
import { RELOJ_PARADO, segundosDeParte, segundosTotales, siguienteReloj, type Reloj } from "./sesion";

const s = (segundos: number) => segundos * 1000;

function recorrido(pasos: [number, Parameters<typeof siguienteReloj>[1]][]): Reloj {
  return pasos.reduce((reloj, [momento, accion]) => siguienteReloj(reloj, accion, momento), RELOJ_PARADO);
}

describe("el cronómetro del pitch", () => {
  // Problema 0:30, idea 0:20 y la demo a partir del segundo 50.
  const hastaLaDemo = recorrido([
    [s(0), { tipo: "arrancar", parte: 0 }],
    [s(30), { tipo: "entrar", parte: 1 }],
    [s(50), { tipo: "entrar", parte: 2 }],
  ]);

  it("mide la demo desde que se entra en ella", () => {
    expect(segundosDeParte(hastaLaDemo, 2, s(50 + 150))).toBe(150);
    expect(segundosTotales(hastaLaDemo, s(200))).toBe(200);
  });

  it("cierra cada parte cuando empieza la siguiente", () => {
    const despues = siguienteReloj(hastaLaDemo, { tipo: "entrar", parte: 3 }, s(50 + 152));
    expect(segundosDeParte(despues, 2, s(300))).toBe(152);
    expect(segundosDeParte(despues, 0, s(300))).toBe(30);
  });

  it("no reinicia una parte al volver a ella con la flecha atrás", () => {
    const vuelta = siguienteReloj(hastaLaDemo, { tipo: "entrar", parte: 1 }, s(60));
    expect(vuelta.partes[1]).toBe(s(30));
  });

  it("se para al entrar en el anexo y no vuelve a correr", () => {
    const parado = siguienteReloj(hastaLaDemo, { tipo: "parar" }, s(100));
    const otraVez = siguienteReloj(parado, { tipo: "entrar", parte: 3 }, s(120));
    expect(segundosTotales(otraVez, s(500))).toBe(100);
    expect(segundosDeParte(otraVez, 2, s(500))).toBe(50);
  });

  it("no cuenta nada antes del primer avance", () => {
    expect(siguienteReloj(RELOJ_PARADO, { tipo: "entrar", parte: 2 }, s(10))).toBe(RELOJ_PARADO);
    expect(segundosTotales(RELOJ_PARADO, s(10))).toBe(0);
  });
});
