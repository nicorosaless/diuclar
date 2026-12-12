# Sistema de diseño de diuclar:

La consola lleva la marca **diuclar:** (antes Digui; ver «Marca»). Es un servicio de la Generalitat, así que el resto se ve como la Generalitat. La base es el **sistema de diseño oficial «Eixam»** ([sistemadedisseny.gencat.cat](https://sistemadedisseny.gencat.cat)) tal y como lo pinta hoy **gencat.cat**. Lo de **Aina Hack** queda para el pitch y los créditos. Este documento manda sobre todo lo que ve una persona: la consola del operador primero (`gencat/voz/web/consola.html`) y, después, el teléfono de la demo y el deck.

Fuentes (consultadas el 11/12/2026):

- **Eixam**, de la DGSEC y el CTTI. Fundamentos, tokens y unos 80 componentes, con una capa de *back office* para aplicaciones internas. Su referencia de librería es el AGENTS.md de `gencat-core` v13.0.1 (03/12/2026). Los paquetes están en el JFrog del CTTI y piden GICAR, así que **copiamos los tokens con el mismo valor** y anotamos al lado el nombre del token. Pasar a `gencat-core` después es mecánico.
- **Programa d'identificació visual**: [identitatcorporativa.gencat.cat](https://identitatcorporativa.gencat.cat/ca/identitat-visual/), con el color, el logotipo y la tipografía.
- **gencat.cat medido**: el CSS del framework AEM de las páginas de inicio, trámites, el trámite 8624 (título de familia numerosa) y el 012, con capturas.
- **Guia de comunicació clara** (2025), los criterios de **Política Lingüística** (mayúsculas y abreviaciones) y el **Decret 216/2023** de accesibilidad.
- **Aina Hack**: la guía oficial de modelos (`docs/aina-hack-guia-models.html`) y projecteaina.cat.

## Principios

1. **Un solo rojo, y escaso.** El `#c00000` solo va en la acción principal y en el punto inferior de los dos puntos de la marca. Todo lo demás es `#333` sobre blanco o sobre `#f2f2f2`. Un estado que no es un error nunca va en rojo.
2. **El color nunca va solo.** Cada estado lleva texto, como «En curs», «Correcta» o «Bloquejada». Cada aviso lleva icono y título. El color refuerza, no informa.
3. **Las familias de estado de Eixam y nada más.** Informativo (azul), positivo (verde), alerta (naranja), error (rojo) y alternativo (lila). Cada familia tiene tres tonos: fondo 300, etiqueta 500 y gráfico o texto 700.
4. **El operador lee de lejos y con prisa.** La transcripción está a 26 px a 1080p, los datos van en monoespaciada y lo nuevo aparece arriba (avisos) o abajo (conversación), siempre en el mismo sitio.
5. **Interfaz en catalán, frases cortas y verbos en imperativo.**

## Color

Valores de `gencat-core` v13 (tema Gencat). En la consola son variables locales cortas y el comentario dice a qué token equivalen.

| Variable local | Valor | Token Eixam | Uso |
|---|---|---|---|
| `--surface` | `#fff` | `background-primary` | Paneles, cabecera, burbujas de Diuclar |
| `--page` | `#f2f2f2` | `background-decorative` (neutral-200) | Fondo de página, burbujas del ciudadano. Nunca es el único elemento que distingue algo |
| `--hover` | `#f5f5f5` | `background-primary-hover` | Fila al pasar el ratón |
| `--line` | `#ddd` | `border-tertiary` | Separadores y bordes de tarjeta |
| `--field` | `#939393` | `border-secondary` | Líneas de campos y bordes discontinuos. **No es para texto** (3:1) |
| `--ink` | `#333` | `content-texts-body` | Todo el texto |
| `--muted` | `#6e6e6e` | `content-secondary-default` | Texto secundario, horas, argumentos |
| `--red` | `#c00000` | `brand-primary-500` | Botón principal, punto inferior de los dos puntos de la marca |
| `--red-hover` / `--red-press` | `#900000` / `#600` | `brand-primary-600/700` | Hover del secundario / botón pulsado |
| `--red-soft` | `#f9e5e5` | `brand-secondary-50` | Hover del botón secundario (decorativo) |
| `--focus` | `#1e87e7` | `border-focus` | Anillo de foco, 2 px con 3 px de separación |

Familias de estado (fondo 300 · etiqueta 500 · gráfico o texto 700):

| Familia | 300 | 500 | 700 | En la consola |
|---|---|---|---|---|
| Informativa | `#ecf9fb` | `#c8e5f8` | `#006db5` | Herramienta en curso, teclado, interrupción |
| Positiva | `#eaf9ea` | `#c4e4c4` | `#3f7200` | Llamada en curso, herramienta correcta, campo válido, número de registro |
| Alerta | `#fff5e1` | `#fbe4bc` | `#bc5000` | Llamada con el operador, herramienta bloqueada, DNI, derivación |
| Error | `#fbeeed` | `#f5b4b4` | `#dd0404` | Crisis, herramienta con error, campo con error |
| Alternativa | — | `#dcc0f8` | `#7320c2` | Verificador |
| Neutra | `#f2f2f2` | `#ddd` | `#939393` | Sin llamada, fuera de ámbito, fusión |

Proporción 70-20-10: blanco y gris dominan, el `#333` estructura y el color es acento.

Colores de identidad del PIV, que no se usan en la interfaz: rojo Pantone 485 `#C00000`, negro, amarillo Pantone 109 `#FFD100` y oro Pantone 871 `#857040`. Los colores no se modifican.

## Tipografía

- **Open Sans** (licencia SIL OFL 1.1) a 400, 600 y 700, con cursiva a 400. Es la tipografía corporativa para pantalla. Helvetica Neue es solo para impresión y para el logotipo. Fallback: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`.
- **JetBrains Mono** para todo lo que se compara carácter a carácter: horas de llamada, nombres de herramienta, identificadores de trámite, DNI enmascarado, números de registro y códigos de cita. Viene de la guía de Aina Hack, que hace lo mismo; Eixam no define monoespaciada.
- Los títulos van a 600 con interletrado un poco negativo (gencat.cat: H1 40/50 px a -0,7 px, H2 32–36 px), siempre con mayúscula solo inicial. Nada de versalitas ni de MAYÚSCULAS en etiquetas.
- El texto corrido va a 16 px como mínimo, con interlineado de 1,5 o más, alineado a la izquierda y nunca justificado.
- Escala de la consola a 1920×1080 (1 rem = 16 px, y todo escala con `min(vw, vh)`):

| Rol | Tamaño | Peso |
|---|---|---|
| Frase de la transcripción | 1,65 rem (26 px) | 400 |
| Estado de la llamada | 1,25 rem | 600 |
| Título de panel | 1,3 rem | 600 |
| Nombre de herramienta | 1,25 rem mono | 600 |
| Argumentos, avisos y datos del expediente | 1,05–1,15 rem | 400 / 600 |
| Hora y metadatos | 0,95 rem mono | 400 |

## Espacio, forma y profundidad

- Escala de espaciado de Eixam: 2, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56… px. La consola usa 1,5 rem entre paneles y 2,5 rem de margen, como el margen de 80 px de la rejilla *back office* a escala.
- Radios: **12 px** para tarjetas, botones y avisos; 8 px para campos; **4 px** para etiquetas y la píldora de estado. Los avisos tienen la esquina izquierda recta, porque ahí va la barra.
- Elevación L1, `0 4px 30px rgba(51,51,51,.1)`, solo para paneles y la insignia DEMO. La cabecera tiene una línea de 1 px `#ddd` y ninguna sombra.
- Movimiento: de 0,2 a 0,3 s con *ease*. Lo nuevo entra con un fundido y 8 px de desplazamiento. El punto de estado late. Con `prefers-reduced-motion` todo queda quieto.

## Marca

**diuclar:** («diu» + «clar», se pronuncia diu-CLAR). Una voz que ayuda a entender qué hacer a continuación. Lema: **«Parlem clar.»** Tono: directo, tranquilo y comprensible («T'ho explico pas a pas.»).

- **Logotipo:** la palabra **diuclar** en minúsculas, Open Sans 700 con −3,5 % de espaciado, seguida de **dos puntos redondos del grosor del trazo, el inferior en rojo** (`.wordmark` + `.colon` en `gencat.css`, sin imagen). Es el único gesto rojo de la marca; no se repite como adorno.
- **Favicon:** la versión reducida, «d:» en blanco sobre un cuadrado `#333` con radio de 12/64 y el punto inferior en rojo (`web/diuclar.svg`).
- **Los dos puntos en los titulares:** los títulos de grupo y de panel acaban en dos puntos, con los dos en gris tinta (`.colon.ink`): «Per a tu:», «Les atén Diuclar:», «La conversa:», «El tràmit:», «Els avisos:», «Les eines:». La firma de las intervenciones del agente en la transcripción es «Diuclar:» con el punto rojo.
- **En el texto corrido** se escribe «Diuclar», con mayúscula inicial («Diuclar et passa aquesta trucada»). En minúsculas solo como logotipo.
- **Composición:** muy limpia, con mucho blanco. Sin el marcador de cuatro barras de gencat.cat: era la firma de la versión anterior y competiría con los dos puntos.
- **Pendiente:** comprobar que «diu-» se entiende bien oído una sola vez. La voz del 012 todavía se presenta como «l'assistent virtual» de la Generalitat, sin nombre.
- **Logotipo de la Generalitat: no lo usamos.** Eixam permite el isotipo en color en la cabecera de aplicaciones internas, pero eso vale para aplicaciones de la Generalitat. Un prototipo de hackathon no lo es, y las web públicas necesitan autorización de la DGSEC. Si se adopta, la cabecera pasa al `header-component` con el isotipo a 32 px de alto.
- **Logotipo de Aina Hack** (el de `docs/aina-hack-guia-models.html`): solo en el deck y en los créditos, nunca dentro de la consola.

## Componentes

### Cabecera (adaptación de la «capçalera per aplicacions internes»)

- Es blanca y fija, con una línea de 1 px `#ddd`.
- A la izquierda están el logotipo **diuclar:** (a 2,4 rem; en la llamada lleva a las trucadas), un separador y «Consola de l'operador» con el subtítulo «Atenció ciutadana 012».
- En el centro, el **estado de la llamada** como etiqueta de 4 px con punto y cronómetro en mono: gris para «Sense trucada», verde (500) para «Trucada en curs», naranja (500) para «En línia amb l'operador».
- A la derecha, como mucho dos botones. Sin navegación.

### Botones

- **Principal:** fondo `#c00000` y texto blanco; hover `#333`, pulsado `#600`. Solo hay **uno** por pantalla («Passa a una persona»).
- **Secundario:** blanco con borde y texto rojos de 1 px; en hover, fondo `#f9e5e5` y rojo `#900000`.
- Radio de 12 px y altura mínima de 48 px (3 rem). Opcionalmente un icono, siempre a la izquierda.
- Desactivado: opacidad 0,35. Foco: anillo azul de 2 px.
- Texto en **imperativo**, con mayúscula solo inicial y 4 palabras como máximo: «Activa l'àudio», «Passa a una persona».

### Panel de llamadas (`/consola`): una bandeja plana y la llamada a la derecha

- Fondo blanco, como las páginas de gencat.cat. **Dos columnas:** a la izquierda (30 rem) la bandeja; a la derecha, la llamada elegida, en la misma pantalla. Nunca se cambia de página para atender.
- **La bandeja es como la del correo:** una fila por llamada, sin cajas ni fondos de color, separadas por una línea `#ddd`. Cada fila: un punto, el trámite o el motivo (y debajo, en gris, por qué te necesita) y el tiempo a la derecha en mono. Hover `#f5f5f5`; la elegida, el mismo gris con una barra de 3 px a la izquierda.
- **Tres grupos con el título a 700 y el número a la derecha:**
  - **«Et necessiten»** (número en rojo 700): las que piden una persona, **por orden de llegada a la cola** (`espera`): la nueva va al final y nada salta. Las que ya tiene el operador van primero (punto naranja, «Amb tu»). Punto rojo con halo si está en línia («En línia · espera» o el motivo; tiempo de espera en rojo); punto rojo hueco si ha colgado («Ha penjat · per revisar»). Vacía: «**Tot en ordre.** Diuclar porta totes les trucades.» en verde.
  - **«Diuclar està atenent»**: las que lleva Diuclar, en gris, sin plegar, con la duración. Una que acaba se queda 2,5 s en verde suave y pasa a resueltas.
  - **«Les últimes resoltes»**: las 6 últimas (`DONE_ON_BOARD`), en gris y con punto apagado; solo si se piden.
- Debajo, una línea: «17 resoltes per Diuclar» y **Veure-les ›** / **Amaga-les**; el navegador lo recuerda.
- **No hay botones en la bandeja:** una fila en línia se abre a la derecha, que tiene **Atén la trucada** en el aviso (el clic está dentro de la llamada, así que el audio arranca a la primera). Abrir una que ha colgado es revisarla.
- **Arriba a la izquierda, el saludo** a 700 («Bon dia» de 6 a 14 h, «Bona tarda» hasta las 21 h, «Bona nit» después, con la hora de Madrid sea cual sea la del portátil, y el nombre). Cambia solo con la página abierta. Debajo, en gris: «Totes les trucades, en un sol lloc.»
- **A la derecha:** sin elegir, la marca y «Tria una trucada» (o «N trucades et necessiten»). Al elegir, `consola?trucada=<id>&incrustat=1`: sin cabecera propia, más compacta. La URL guarda la elegida (`?seleccionada=`).
- El título de la pestaña lleva el número de llamadas en rojo («(1) diuclar: les trucades»).
- **Demo:** la etiqueta DEMO (solo en `eval/voz/consola_demo.py`) se esconde y vuelve con **Ctrl+P** (⌘P), también con el foco dentro de la llamada, y el navegador lo recuerda. En el pitch no se ve.

### Llamada abierta (`/consola?trucada=<id>`): solo lo que hay

- Al abrir una llamada activa sale **solo la conversación**, centrada a 80 rem como máximo. «El tràmit:» aparece cuando hay trámite o resultado, y «Els avisos:» con el primer aviso; entonces la conversación pasa a la izquierda.
- Se esconde lo que es de depuración y vuelve con el botón de las eines (solo icono `</>` con el número de crides): las crides a herramientas, la latencia de cada frase, las frases de espera («Un moment, ho consulto»), los avisos del propio pipeline (verificador, interrupción, turnos fusionados) y el código del trámite.
- En «El tràmit:» solo salen los campos **por rellenar o por corregir**, no los que ya están bien. La derivación muestra su resumen, nunca el código del motivo.

### Paneles

- Tarjeta blanca con borde `#ddd`, radio de 12 px y elevación L1.
- La cabecera del panel tiene el título a 700 acabado en dos puntos («El tràmit:») y, a la derecha, un contador opcional. El contador es una etiqueta gris en mono de 3 caracteres como máximo («99+»).

### Transcripción

- **Ciudadano:** a la izquierda, fondo `#f2f2f2` y sin borde.
- **Diuclar:** a la derecha, fondo blanco con borde `#ddd`. La etiqueta es «Diuclar:» a 700 con los dos puntos de la marca (el inferior rojo), en lugar del icono de robot.
- **Operador:** a la derecha, en la familia alerta (fondo 300 con una barra 700 a la derecha).
- **Frase de espera** («Un moment, ho consulto»): borde discontinuo `#939393`, cursiva y texto secundario. Es lo único en cursiva.
- **Eventos del sistema** («Trucada entrant al 012», «Fi de la trucada»): etiqueta centrada, blanca con borde. Si tiene que ver con el operador, la etiqueta es naranja (500).
- Cada mensaje lleva quién habla y la hora de la llamada en mono. Si hay latencia de la primera frase, se añade en mono gris.

### Herramientas (las «Eines»)

- **Son de depuración, no del trabajo del operador.** Están ocultas por defecto y se abren con el botón terciario **Mostra les eines** de la cabecera: texto gris sin borde, icono `</>` y el contador. Al abrirlas, la consola pasa de dos columnas a tres y el panel lleva la etiqueta lila «Depuració». El navegador recuerda la elección.
- Cada herramienta ocupa una fila con separador `#ddd` y hover `#f5f5f5`: hora en mono, nombre en mono a 600, argumentos en texto secundario y estado a la derecha.
- Estados como etiquetas en **adjetivo** y en femenino («la crida»): «En curs» (azul 500, con *spinner*), «Correcta» (verde 500), «Bloquejada» (naranja 500), «Error» (rojo 500).
- El motivo va debajo, como aviso en miniatura con fondo 300 y barra 700: el bloqueo del orquestador o el código de error en mono.

### Expediente

- El nombre del trámite va a 600 y el identificador en una etiqueta blanca con borde, en mono.
- Pares clave–valor: la clave en texto secundario y el valor a 600.
- Cada campo del formulario es una etiqueta: verde si es válido, roja si tiene error, blanca con borde discontinuo si falta.
- El número de registro va en una etiqueta verde (500) en mono a 600.
- Fechas y horas en formato de interfaz: `13/05/2026, 09:30`.

### Avisos

- Siguen el componente de aviso de Eixam y gencat.cat: fondo de la familia (300), **barra izquierda de 4 px** (700), **icono obligatorio** de 24 px, título corto a 600, hora en mono y detalle debajo.
- Los más nuevos van arriba.
- La crisis va en la familia error y es el único texto de título en rojo.
- El verificador usa la familia alternativa (lila) para no confundirse con un error.
- Vacío: «Cap avís de moment.»

### Franja del operador

- **Cal atenció:** si Diuclar deriva la llamada o hay una crisis y nadie la ha atendido, aparece una franja de error (fondo 300, barra de 6 px 700 e icono de alerta) con «Diuclar et passa aquesta trucada» y el motivo, y el botón principal **Atén la trucada** a la derecha. La etiqueta de estado de la cabecera pasa a rojo, «Cal atenció».

- Cuando la llamada pasa a una persona, aparece debajo de la cabecera un **aviso de alerta a todo el ancho** (fondo `#fff5e1`, barra de 6 px `#bc5000` e icono de micrófono) con «En línia amb l'operador» y el medidor del micrófono a la derecha.
- Es lo más visible de la pantalla después del botón principal.

### Estado vacío

- Un pictograma de línea de 2 px en `#333`, al estilo de los de gencat.cat, un título que dice qué falta («Esperant una trucada») y una frase que dice cómo hacer que pase.

## Redacción

- **Catalán claro.** Frases de 20 a 30 palabras como mucho, en voz activa y en positivo.
- La interfaz se dirige al operador de **tú**. El agente trata al ciudadano según la política de la voz (`gencat/voz/politica.py`). No se mezclan *vós* y *vostè*.
- **Mayúscula solo inicial** en títulos, botones y etiquetas. Los meses y los días, en minúscula.
- **Botones en imperativo** («Desa», «Envia», «Passa a una persona»), nunca en infinitivo, con 4 palabras como mucho. Nada de «Més informació» ni «Clica aquí».
- **Etiquetas de estado en adjetivo**, de categoría en sustantivo, nunca en verbo.
- **Avisos.** El título es corto y el cuerpo dice qué hacer, sin repetir el título. Se evitan «invàlid», «il·legal» e «incorrecte» en lo que redactamos nosotros.
- **Formatos.** En la interfaz: `13/05/2026`, `09:30` y duraciones `2 h 30 min` (nunca `2:30`). En frases: «a les 9.30 h». Números con `1.234,50`, teléfonos `612 345 678`, prefijo `+34` y `25 %` con espacio.
- **Etiquetado de IA.** Una consola interna no lo necesita. La voz al ciudadano sí: un aviso hablado breve al empezar («Sóc l'assistent virtual»), que ya dice.
- **El final de una llamada** se cuenta en frase, no en código: «Resolta: Diuclar s'acomiada», «El ciutadà penja abans que l'atenguin», «Acaba amb la resposta de crisi».

## Accesibilidad

El Decret 216/2023 cubre intranets y aplicaciones internas, así que el objetivo es WCAG 2.2 AA (EN 301 549).

- **Contraste.** `#333` sobre blanco da 12,6:1, `#c00000` da 6,5:1 y `#6e6e6e` da 5,1:1. Los 700 de cada familia se usan como texto o icono; `#939393` nunca es texto.
- **El foco nunca se quita:** `:focus-visible` con 2 px `#1e87e7` y 3 px de separación.
- `lang="ca"`, botones con nombre visible y los iconos decorativos con `aria-hidden`.
- Funciona con zoom al 200 % porque todo va en rem.
- Respeta `prefers-reduced-motion`.

## Variante Aina Hack (pitch y créditos)

En las piezas de la hackathon, no en el producto, se puede usar la marca de Aina Hack:

- **Logotipo:** «Ai» en rojo `#E43231`, «na» en negro y las cuatro barras.
- **Colores de la guía:** crema `#FFFCF0`, amarillo senyera `#FCDD09` para lo seleccionado o activo y rojo `#DA121A` para la acción.
- **Neutros cálidos:** texto `#1B140D` y secundario `#66594A`.
- **Tipografía:** Inter, con monoespaciada para identificadores.

El deck (`web/`) tiene su propio sistema de «tinta sobre papel». Cuando enmarca la consola en un iframe, la consola mantiene el suyo.

## Aplicación en la consola

| Evento de la consola | Componente |
|---|---|
| `trucada` / `penjada` | Evento del sistema + etiqueta de estado (gris o verde) |
| `ciutada` / `agent` / `teclat` | Burbuja del ciudadano / burbuja de Diuclar (firma «Diuclar:») / burbuja del ciudadano con las teclas en mono |
| Frase de espera | Burbuja discontinua en cursiva |
| `eina` inici / fi | Fila de herramienta: «En curs», luego «Correcta», «Bloquejada» o «Error» |
| `torn.first_sentence_ms` | Metadato en mono junto a la hora |
| `tramit` / `expedient` | Panel de expediente |
| `avis` (crisi, dni, teclat, verificador, interrupcio, fora_abast, fusio, derivacio) | Aviso de su familia |
| `operador` demanat / atesa / en_linia | Evento naranja, franja roja con «Atén la trucada» si nadie la ha atendido, luego franja del operador + burbuja del operador + estado naranja |
| Resumen de cada llamada (`/consola/trucades/events`) | Tarjeta del panel: gris, roja, naranja o verde |
