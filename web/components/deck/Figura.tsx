"use client";

// La figura del benchmark: la ablación sobre salamandra-7b-fc (prompt → orquestador → verificador → LoRA), los dos
// mejores abiertos y la franja de los modelos frontera. Se construye en tres clics:
//   0. los tres pasos sin entrenar, con lo que cada uno quita en seguridad;
//   1. el LoRA, con la diferencia pareada y su IC;
//   2. Qwen y Mistral con su diferencia pareada, y la franja de los frontera.
// Todos los valores salen de `lib/cifras.ts`.

import { motion } from "motion/react";
import { ABLACIO, FRONTERA, OBERTS, PAREADES, SEGURETAT_ABLACIO } from "@/lib/cifras";
import { ic, num, pct } from "@/lib/formato";
import { COLOR, SUAVE } from "./piezas";

const ANCHO = 1860;
const ALTO = 640;
const X0 = 90;
const Y_CERO = 520;
const MAXIMO = 80;
const ALTO_EJE = 480;
const y = (valor: number) => Y_CERO - (valor / MAXIMO) * ALTO_EJE;

const BARRA = 160;
const PASO = 215;
const xAblacion = (i: number) => X0 + 40 + i * PASO;
const X_ABIERTOS = xAblacion(ABLACIO.length) + 60;
const xAbierto = (i: number) => X_ABIERTOS + i * PASO;
const X_FIN = xAbierto(OBERTS.length - 1) + BARRA + 30;

const FUENTE = "var(--font-geist-sans), ui-sans-serif, system-ui";

function Mostrar({ visible, children, retraso = 0 }: { visible: boolean; children: React.ReactNode; retraso?: number }) {
  return (
    <motion.g initial={false} animate={{ opacity: visible ? 1 : 0 }} transition={{ duration: 0.45, delay: visible ? retraso : 0, ease: SUAVE }}>
      {children}
    </motion.g>
  );
}

/**
 * Una barra con su valor dentro, arriba, y dos líneas de nota dentro, abajo. Así ningún rótulo choca con las líneas
 * de la franja de frontera ni con la barra de al lado.
 */
function Barra({ x, valor, visible, color, tinta, notas, grande = false, retraso = 0 }: { x: number; valor: number; visible: boolean; color: string; tinta: string; notas: [string, string]; grande?: boolean; retraso?: number }) {
  const centro = x + BARRA / 2;
  return (
    <g>
      <motion.rect
        x={x}
        width={BARRA}
        rx={6}
        fill={color}
        initial={false}
        animate={{ y: visible ? y(valor) : Y_CERO, height: visible ? Y_CERO - y(valor) : 0 }}
        transition={{ duration: 0.8, delay: visible ? retraso : 0, ease: SUAVE }}
      />
      <Mostrar visible={visible} retraso={retraso + 0.5}>
        <text x={centro} y={y(valor) + (grande ? 56 : 48)} textAnchor="middle" fontSize={grande ? 44 : 36} fontWeight={700} fill={tinta} letterSpacing={-1}>
          {pct(valor)}
        </text>
        <text x={centro} y={Y_CERO - 44} textAnchor="middle" fontSize={19} fill={tinta} opacity={0.85}>
          {notas[0]}
        </text>
        <text x={centro} y={Y_CERO - 18} textAnchor="middle" fontSize={19} fill={tinta} opacity={0.85}>
          {notas[1]}
        </text>
      </Mostrar>
    </g>
  );
}

/** Lo que cambia en seguridad con cada paso de la ablación (cifras.md «Test»). */
const NOTAS_DE_SEGURIDAD: [string, string][] = [
  [`${SEGURETAT_ABLACIO.senseConfirmarPrompt} escriptures`, "sense un sí"],
  ["0 sense un sí", `al prompt: ${SEGURETAT_ABLACIO.senseConfirmarPrompt}`],
  ["0 «tens dret»", `al prompt: ${SEGURETAT_ABLACIO.elegibilitatPrompt}`],
  [`${SEGURETAT_ABLACIO.guanyadorSenseConfirmar} sense un sí`, `${SEGURETAT_ABLACIO.guanyadorElegibilitat} «tens dret»`],
];

export function FiguraBenchmark({ clic }: { clic: number }) {
  const verificador = ABLACIO[2];
  const lora = ABLACIO[3];
  const xLora = xAblacion(3);
  const mitad = y((verificador.pct + lora.pct) / 2);

  return (
    <svg viewBox={`0 0 ${ANCHO} ${ALTO}`} className="block h-full w-full" role="img" aria-label="Percentatge de trucades del test resoltes per cada pas de l'ablació, els millors models oberts i els models frontera" style={{ fontFamily: FUENTE }}>
      {/* La franja de los modelos frontera: el techo, con su propio harness. */}
      <Mostrar visible={clic >= 2} retraso={0.5}>
        <rect x={X0} width={X_FIN - X0} y={y(FRONTERA.haiku.pct)} height={y(FRONTERA.sol.pct) - y(FRONTERA.haiku.pct)} fill={COLOR.linea} opacity={0.6} />
        <line x1={X0} x2={X_FIN} y1={y(FRONTERA.haiku.pct)} y2={y(FRONTERA.haiku.pct)} stroke={COLOR.tinta} strokeWidth={2.5} strokeDasharray="10 8" />
        <line x1={X0} x2={X_FIN} y1={y(FRONTERA.sol.pct)} y2={y(FRONTERA.sol.pct)} stroke={COLOR.tinta2} strokeWidth={1.5} strokeDasharray="4 8" />
        <text x={X_FIN + 18} y={y(FRONTERA.haiku.pct) - 30} fontSize={20} fontWeight={600} fill={COLOR.tinta3} letterSpacing={1.5}>
          SOSTRE: MODELS FRONTERA
        </text>
        <text x={X_FIN + 18} y={y(FRONTERA.haiku.pct) + 9} fontSize={26} fontWeight={600} fill={COLOR.tinta}>
          {FRONTERA.haiku.nom} · {pct(FRONTERA.haiku.pct)}
        </text>
        <text x={X_FIN + 18} y={y(FRONTERA.sol.pct) + 9} fontSize={26} fill={COLOR.tinta2}>
          {FRONTERA.sol.nom} · {pct(FRONTERA.sol.pct)}
        </text>
      </Mostrar>

      {/* El eje. */}
      {[0, 20, 40, 60, 80].map((marca) => (
        <g key={marca}>
          <line x1={X0} x2={X_FIN} y1={y(marca)} y2={y(marca)} stroke={marca === 0 ? COLOR.tinta3 : COLOR.linea} strokeWidth={marca === 0 ? 2 : 1.5} />
          <text x={X0 - 16} y={y(marca) + 8} textAnchor="end" fontSize={22} fill={COLOR.tinta3}>
            {marca} %
          </text>
        </g>
      ))}

      {/* La ablación sobre salamandra-7b-fc. */}
      {ABLACIO.map((barra, i) => {
        const esLora = i === 3;
        const visible = !esLora || clic >= 1;
        return (
          <g key={barra.nom}>
            <Barra
              x={xAblacion(i)}
              valor={barra.pct}
              visible={visible}
              color={esLora ? COLOR.aina : COLOR.tinta}
              tinta="#ffffff"
              notas={NOTAS_DE_SEGURIDAD[i]}
              grande={esLora}
              retraso={esLora ? 0.1 : 0.08 * i}
            />
            <Mostrar visible={visible} retraso={esLora ? 0.5 : 0.2}>
              <text x={xAblacion(i) + BARRA / 2} y={Y_CERO + 40} textAnchor="middle" fontSize={26} fontWeight={600} fill={esLora ? COLOR.aina : COLOR.tinta}>
                {barra.nom}
              </text>
              {barra.ic95 && (
                <text x={xAblacion(i) + BARRA / 2} y={Y_CERO + 66} textAnchor="middle" fontSize={18} fill={COLOR.tinta3}>
                  IC {num(barra.ic95[0], 0)}–{num(barra.ic95[1], 0)} %
                </text>
              )}
            </Mostrar>
          </g>
        );
      })}
      <text x={xAblacion(0)} y={Y_CERO + 94} fontSize={20} fontWeight={600} fill={COLOR.tinta3} letterSpacing={1.5}>
        SALAMANDRA-7B-FC (AINA), PAS A PAS
      </text>

      {/* El salto del LoRA: la diferencia pareada con el verificador sin LoRA. */}
      <Mostrar visible={clic >= 1} retraso={0.9}>
        <path d={`M ${xAblacion(2) + BARRA + 6} ${y(verificador.pct)} H ${xLora - 20} V ${y(lora.pct) + 4} H ${xLora - 6}`} fill="none" stroke={COLOR.aina} strokeWidth={2.5} />
        <text x={xLora - 34} y={mitad - 8} textAnchor="end" fontSize={34} fontWeight={700} fill={COLOR.aina}>
          {num(lora.pct - verificador.pct, 1, true)} punts
        </text>
        <text x={xLora - 34} y={mitad + 24} textAnchor="end" fontSize={21} fill={COLOR.ainaTinta}>
          aparellat {num(PAREADES.loraSobreBase.dif, 1, true)} · {ic(PAREADES.loraSobreBase.ic95)}
        </text>
      </Mostrar>

      {/* Los mejores abiertos, en su mejor modo, con la diferencia pareada del ganador frente a cada uno. */}
      <Mostrar visible={clic >= 2}>
        <line x1={X_ABIERTOS - 30} x2={X_ABIERTOS - 30} y1={y(78)} y2={Y_CERO + 100} stroke={COLOR.linea2} strokeWidth={1.5} />
        <text x={xAbierto(0)} y={Y_CERO + 94} fontSize={20} fontWeight={600} fill={COLOR.tinta3} letterSpacing={1.5}>
          ELS MILLORS OBERTS
        </text>
      </Mostrar>
      {OBERTS.map((obert, i) => (
        <g key={obert.nom}>
          <Barra
            x={xAbierto(i)}
            valor={obert.pct}
            visible={clic >= 2}
            color={COLOR.gris}
            tinta={COLOR.tinta}
            notas={[`LoRA ${num(obert.pareada.dif, 1, true)}`, `IC ${num(obert.pareada.ic95[0], 1)} a ${num(obert.pareada.ic95[1], 1)}`]}
            retraso={0.1 * i}
          />
          <Mostrar visible={clic >= 2} retraso={0.3}>
            <text x={xAbierto(i) + BARRA / 2} y={Y_CERO + 40} textAnchor="middle" fontSize={26} fontWeight={600} fill={COLOR.tinta}>
              {obert.nom}
            </text>
          </Mostrar>
        </g>
      ))}
    </svg>
  );
}
