# Deck del pitch: agente telefónico del 012 (Aina Hack 2026)

Las diapositivas del pitch de 5:00, en catalán, con la demo en el centro. Mismo patrón que el deck de MAPS
(`~/src/respirahackathon2026/web`): diapositivas en vivo que se construyen por clics, cronómetro, navegación con
teclado, un anexo con respuestas al jurado y export estático.

## Arrancar

```bash
pnpm install
pnpm dev                                    # http://127.0.0.1:3000 (solo localhost)
pnpm test                                   # el cronómetro por partes
pnpm build                                  # sitio estático en out/
NEXT_PUBLIC_BASE_PATH=/pitch pnpm build     # para servirlo en /pitch/
```

`out/` no necesita Node: lo sirve cualquier servidor de ficheros. `?d=<n>&clicks=<k>` abre la diapositiva n en el paso k.

## El recorrido (5:00)

| # | Parte | Tiempo | Clics | Lo que se ve |
|---|---|---|---:|---|
| 1 | Problema | 0:30 | 3 | 2.322.402 llamadas en 2025, +14 % y 350 agentes, la RGC en cabeza |
| 2 | Idea y arquitectura | 0:20 | 1 | Teléfono → Pipecat → Whisper ca → agente (MCP + verificador) → Matxa; la consola |
| 3 | **Demo** | **2:30** | 0 | La consola del operador a pantalla completa, en un iframe |
| 4 | Benchmark | 0:50 | 2 | Una figura: la ablación, los mejores abiertos y la franja de los frontera |
| 5 | Despliegue e inconvenientes | 0:30 | 2 | Coste, qué está simulado y qué falta |
| 6 | Cierre | 0:20 | 1 | Una frase y tres cifras |

Los tiempos están en `PARTES` (`components/deck/Deck.tsx`). La barra de arriba reparte el ancho según lo que dura
cada parte, así que la demo es el tramo más largo.

## Teclas

| Tecla | Qué hace |
|---|---|
| `→`, espacio o clic | Avanza un paso. El primer avance arranca el cronómetro |
| `←` | Retrocede |
| `T` | Enseña el cronómetro: el de la parte actual frente a su tiempo, y el total frente a 5:00 |
| `A` | Abre el índice del anexo; en el índice, vuelve a donde se estaba |
| `Esc` | Del anexo, vuelve a la presentación |
| `Home` | Vuelve al principio y pone el cronómetro a cero |
| `F` | Pantalla completa |

**El cronómetro** apunta cuándo se entra en cada parte (volver atrás no la reinicia) y se para al entrar en el anexo.
Sobrevive a recargar la pestaña (sessionStorage). En la demo, el tramo de la barra se llena con el tiempo y se pone
naranja al pasar de 2:30, aunque el cronómetro esté oculto.

## La demo

La diapositiva 3 incrusta la consola del operador:

- URL por defecto: `http://127.0.0.1:8459/consola`.
- Al compilar: `NEXT_PUBLIC_CONSOLA_URL=https://… pnpm build` (o `pnpm dev`).
- Sin recompilar: `?consola=<url>` en la URL del deck. Se conserva al navegar.

Antes de montar el iframe se comprueba que la consola responde. Si no, se ve un placeholder que reintenta cada 3 s;
nunca la página de error del navegador.

**El foco.** Al hacer clic dentro de la consola, el teclado va al iframe y las flechas dejan de mover el deck. Para
seguir, clic en la barra de arriba (fuera del iframe): devuelve el foco al deck y avanza a la diapositiva 4.

## Las cifras

Todas salen de `lib/cifras.ts`, con un comentario por valor que dice de qué sección de `docs/cifras.md` (o de otro doc
del repo) sale. Ninguna diapositiva escribe un número a mano. Las cifras se congelan el 09/12: para actualizar el
deck basta con cambiar ese fichero.

Un valor `null` es una cifra que no existe todavía. El deck la enseña con el marcador ámbar **pendent** para que se vea
a distancia. Hoy faltan:

- € por llamada (`DESPLEGAMENT.euroPerTrucada`).
- Llamadas simultáneas por GPU (`DESPLEGAMENT.trucadesPerGpu`).
- El IC del 95 % de cada barra de la figura (`ABLACIO[].ic95`). `cifras.md` solo da diferencias pareadas, que son las
  que enseña la figura.

Y tres textos del anexo marcados como pendientes: qué ha entrado de verdad en el hack, si la Ley 10/2025 se aplica a
la Administración y la declaración del uso de IA para el código.

## El anexo

Índice y once respuestas, una por diapositiva: qué traíamos y qué se ha hecho en el hack, datos del LoRA, higiene del
test, texto frente a voz (capa C), teclado DTMF, ASR a 16 y 8 kHz, salvaguardas y crisis, normativa, licencias, MN5 y
uso de IA.

## Diseño

Tinta sobre papel y un solo color con significado: el azul es nuestro sistema y lo que es de Aina. El naranja es una
pérdida o un aviso; el ámbar discontinuo, una cifra pendiente. Sin logotipos oficiales. Dentro del lienzo 16:9 todo se
mide en `cqw`, así que la diapositiva es la misma a cualquier resolución.
