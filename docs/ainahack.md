# Aina Hack 2026

Recopilado el 2026-11-25 a partir de las bases oficiales, la web de Eurecat y la web de CIDAI. Las fuentes están al final, numeradas. Si algo no cuadra, mandan las bases más recientes [B2].

## Resumen

Aina Hack es un hackathon presencial de 24 horas para construir aplicaciones de IA que usen recursos del Projecte Aina, es decir, modelos y datos abiertos en catalán. Esta es la **2.ª edición**; la 1.ª fue en noviembre de 2024 y **no hubo edición en 2025** [B1 §1.4]. La impulsa la Generalitat de Catalunya (Secretaria de Polítiques Digitals) y la organiza Eurecat, con el apoyo de Aina y del BSC y la colaboración de Accent Obert, BSC AI Factory y CIDAI [B2 §2].

Requisito duro: **la propuesta tiene que usar al menos un componente del Projecte Aina** [B2 §8.8], y el jurado puntúa lo central que sea ese componente. La lengua de la competición es el catalán [B2 §3.2].

## Datos clave

| Dato | Valor |
|---|---|
| Fechas | Viernes 11 de diciembre de 2026, 15:00, a sábado 12 de diciembre (Europe/Madrid) [E] |
| Sede | COAC, Col·legi d'Arquitectes de Catalunya, Plaça Nova 5, 08002 Barcelona [B2 §2] |
| Formato | Presencial obligatorio, sin participación remota [B2 §5.6] |
| Inscripción | Individual, cada miembro con el mismo nombre de equipo: https://eurecat.tfaforms.net/5203120 [E] |
| Cierre de inscripción | **1 de diciembre de 2026, 12:00** (prorrogable; puede haber lista de espera) [B2 §7.1] |
| Admisión | Inscribirse no garantiza plaza: la organización valora la experiencia de cada miembro y confirma por correo [B2 §5.2, §6.1] |
| Precio | Gratis [E] |
| Equipos | De 2 a 4 personas, mayores de 18 años con DNI o pasaporte. Se admiten estudiantes y equipos de empresa. El personal de Eurecat y del BSC no puede participar [B2 §4–5] |
| Nombre del equipo | No puede ser el de una empresa o marca existente [B2 §6.2] |
| Abandono | Si el equipo se va antes de las 16:00 del sábado, no se evalúa [B2 §5.10] |
| Baja | Hay que avisar con al menos 72 h de antelación. Las sustituciones solo se admiten si se avisan antes [B2 §5.7–5.8] |
| Pitch | Sábado 12 a partir de las 16:30, **máximo 5 minutos** por equipo [B2 §7.2, §9.2] |
| Premios | 1.º: **4.000 €**; 2.º: **2.000 €**, con retención de IRPF [B2 §11] |
| Ganadores | Se anuncian el mismo sábado, tras la deliberación [B2 §7.3] |
| Contacto | events@eurecat.org. Si no tienes equipo, puedes escribir aquí para que te ayuden a formar uno [E] |
| Qué ponen | Wi‑Fi, 3 enchufes por persona, comida y bebida durante las 24 h, zona de descanso, espacio de trabajo y mentoría. Pueden ofrecer computación opcional [E; B2 §8.7] |
| Qué llevar | Portátil, cargador y periféricos [E; B2 §5.4] |

## Retos

La información **no es coherente entre fuentes**:

- Las **bases más recientes** (PDF de 14 páginas, creado el 2026-11-05) dicen que los retos «es donaran a conèixer uns dies abans de l'inici» [B2 §3.3].
- Las **bases anteriores** (PDF de 20 páginas, creado el 2026-10-26) sí detallan cuatro retos en el Annex 1 [B1]:
  1. **Visibilidad del contenido en catalán en los asistentes de IA (GEO)**, sector privado. Herramientas que analicen cómo ChatGPT, Claude o Gemini leen, interpretan y citan contenido en catalán, cómo tratan las consultas en catalán, y que ayuden a mejorar su presencia.
  2. **Herramientas de IA para crear contenido en catalán**, sector privado. Las herramientas de vídeo y podcast más usadas (CapCut, Clipchamp, Adobe Podcast, Descript) no están en catalán. Cada equipo elige un paso del flujo (voz, edición de vídeo, edición de podcast, gestión de comunidad…) y construye una herramienta que pueda evolucionar.
  3. **Acompañamiento a la ciudadanía con IA**, sector público, propuesto por la Diputació de Barcelona. A partir de una necesidad real, orientar sobre los trámites, ayudar a rellenar instancias, recopilar la documentación y facilitar la presentación ante la administración competente.
  4. **Agentes de IA para gestionar subvenciones públicas**, sector público, propuesto por el Ajuntament de Barcelona. Agentes que entiendan lenguaje administrativo y consultas en catalán natural, cubran el ciclo completo (requisitos → solicitud → seguimiento → justificación), relacionen la información del usuario con las bases oficiales y **garanticen la trazabilidad de las respuestas**.
- La **web de Eurecat** [E] da otro reto privado: agentes de IA sobre normativa y contexto institucional y territorial catalán (derecho, urbanismo, subvenciones, fiscalidad, educación) con **citación de fuentes oficiales**. También menciona el reto GEO y deja los públicos «por anunciar».

Conclusión práctica: el reto GEO aparece en todas las versiones. Los agentes sobre normativa o subvenciones con citación de fuentes aparecen en dos (B1 reto 4 y E). Conviene preparar una base de RAG con citas sobre documentos oficiales catalanes, que sirve para varios retos.

## Criterios de evaluación

Las bases no publican ponderaciones [B2 §10]:

1. Diseño de la solución al reto.
2. Originalidad y grado de innovación.
3. **Papel de los componentes del Projecte Aina**. Puntúa más si el papel es relevante, no decorativo.
4. Replicabilidad, medida por el coste de los recursos necesarios.
5. Escalabilidad.
6. Usabilidad: facilidad de aprendizaje, eficiencia, facilidad de recordar el uso, eficacia y satisfacción.
7. Diseño funcional de la idea.
8. Calidad de la implementación: rendimiento, mantenimiento, estabilidad, código y aspecto visual.
9. **Participación femenina**: se valora la paridad y que haya al menos una mujer en el equipo.
10. Impacto social.

El jurado elige a partir del pitch **y** de la evaluación final de los mentores [B2 §9.3]. Puede revisar el código con técnicas manuales o automáticas [B2 §8.9].

El pitch de 5 minutos tiene que cubrir el objetivo inicial, el grado de consecución, las virtudes y los inconvenientes, el diseño funcional, el lenguaje, el entorno o framework, y **el uso concreto de los recursos de IA en catalán y del Projecte Aina** [B2 §9.2].

**Jurado:** expertos en IA, desarrollo y programación designados por la organización. Los nombres se comunican durante el evento [B2 §9.1]. **No publicado.**

**Mentoría:** dos sesiones por equipo, una al principio (Inception, para validar la propuesta) y otra al final [B2 §8.4].

## Reglas que afectan a la estrategia

- **No se admiten propuestas ya presentadas en público**: descalifican [B2 §5.9]. Se puede preparar infraestructura y plantillas, pero el producto no puede haberse enseñado antes.
- Cualquier lenguaje, plataforma o sistema operativo [B2 §8.7].
- La propuesta tiene que estar basada en IA [B2 §15.1]. Están prohibidos los logotipos y marcas de terceros, la publicidad de productos, los mensajes políticos y los datos personales identificables sin autorización [B2 §15].
- **Propiedad intelectual** [B2 §13.3–13.4]: el equipo conserva el 100 % de la propiedad, pero concede al BSC y a la organización una licencia de uso gratuita, **exclusiva**, sin límite territorial y transferible. Si se quiere comercializar, primero hay que ofrecerla al BSC. **Leedlo antes de reutilizar código propio de valor.**
- Hay que respetar las licencias de terceros. Algunos modelos de Aina son **CC BY‑NC** (ver `ainakit.md`).
- La organización puede usar el nombre y la imagen de los participantes en su promoción [B2 §13.1, §16.4].

## Edición anterior: Aina Hack 2024

- 8 y 9 de noviembre de 2024, 24 h, en Espai Bital (L'Hospitalet de Llobregat). Participaron 20 equipos y 68 personas [C].
- La organizaron el BSC‑CNS y Eurecat, con CTTI, CIDAI, i2CAT, Google Cloud, Microsoft y NTT DATA [C].
- Retos, todos de la administración catalana: simplificación y accesibilidad de la información administrativa; asistencia virtual y automatización de servicios digitales; inclusión de las variantes dialectales en los servicios digitales; personalización de contenidos para la ciudadanía [C][G].
- Ganadores [C]:
  - **1.º (4.000 €), equipo 12 «LAia»**: Roger Baiges, Pau Hidalgo, Abril Risso y Cai Selvas.
  - **2.º (2.000 €), equipo 16 «CC Lab»**: Marcos Muñoz, Abril Serrano y Ximena Serrano.
  - **No he encontrado qué construyeron** ninguno de los dos proyectos.
- Recursos que el BSC dio en 2024 (endpoints de Salamandra, SalamandraTA, Matxa y Whisper sobre HF Inference Endpoints, con Discord de soporte): ver la sección «Aina Hack» de `ainakit.md`.
- Vídeo resumen: https://www.youtube.com/watch?v=_ntSBx8I4co [E]

## Sin confirmar

- Lista definitiva de retos de 2026, porque las fuentes se contradicen (ver arriba).
- Hora exacta de cierre del sábado. El evento dura «24 h»; el pitch empieza a las 16:30.
- Composición del jurado y ponderación de los criterios.
- Si en 2026 habrá endpoints alojados y tokens HF, como en 2024. Las bases dicen solo que se darán «recursos de computación opcionales» y la documentación al inicio [B2 §8.5, §8.7].
- Descripción de los proyectos ganadores de 2024.

## Fuentes

- [B2] Bases 2026, versión más reciente (2026-11-05): https://cdn.eurecat.org/PDF/AinaHack/Bases_AinaHack_2026.pdf
- [B1] Bases 2026, versión anterior con el Annex 1 de retos (2026-10-26): https://storage.cdn.eurecat.org/AinaHack/Bases-2026.pdf
- [E] Página del evento en Eurecat: https://eurecat.org/calendari/aina-hack-2026/
- Formulario de inscripción: https://eurecat.tfaforms.net/5203120
- [C] CIDAI, Aina Hack (2024 y 2026): https://cidai.eu/en/ecosystems/hackatons/ainahack/
- [G] Nota del Govern sobre la edición 2024: https://govern.cat/gov/notes-premsa/654282/arrenca-l-aina-hack-la-competicio-impulsada-pel-govern-per-resoldre-reptes-de-l-administracio-catalana-amb-recursos-d-ia-generats-pel-projecte-aina
- Noticia del BSC sobre la edición 2024: https://www.bsc.es/printpdf/news/bsc-news/aina-hack-hackathon-solve-challenges-the-catalan-administration-the-ai-resources-the-aina-project
- Projecte Aina: https://projecteaina.cat/
- Aina Kit: https://langtech-bsc.gitbook.io/aina-kit
