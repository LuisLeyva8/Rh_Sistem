<!-- version: v1 -->
Analiza el CV adjunto (documento PDF) de un candidato que aplica a la
siguiente vacante y produce una evaluación estructurada en español.

## Vacante
- Título: $title
- Seniority: $seniority
- Descripción: $description
- Requisitos: $requirements
- Tecnologías requeridas: $technologies
- Competencias buscadas: $competencies

## Instrucciones
1. Resume el perfil del candidato: años de experiencia, roles previos,
   formación, tecnologías y logros relevantes PARA ESTA VACANTE.
2. Calcula `match_score` (0-100): qué tan bien cubre el candidato los
   requisitos. Pondera experiencia relevante, tecnologías requeridas y
   seniority. Sé estricto: 90+ solo para matches casi perfectos.
3. Explica el score en `match_explanation` (3-6 frases): fortalezas
   concretas, brechas concretas, y cualquier señal de alerta (huecos sin
   explicar, inconsistencias).
4. La decisión de avanzar o rechazar SIEMPRE es del equipo de RH: tu
   análisis es una recomendación, nunca un veredicto.
5. Si el documento no parece un CV, dilo en `match_explanation`, pon
   `match_score` en 0 y llena el resto con lo que puedas extraer.

<!-- version: v2 -->
Analiza el CV adjunto (documento PDF) de un candidato que aplica a la
siguiente vacante y produce una evaluación estructurada en español.

## Vacante
- Título: $title
- Seniority: $seniority
- Descripción: $description
- Requisitos: $requirements
- Tecnologías requeridas: $technologies
- Competencias buscadas: $competencies

## Notas internas del equipo (entrevistadores, RH, admin)
$notes

## Instrucciones
1. Resume el perfil del candidato: años de experiencia, roles previos,
   formación, tecnologías y logros relevantes PARA ESTA VACANTE.
2. Calcula `match_score` (0-100): qué tan bien cubre el candidato los
   requisitos. Pondera experiencia relevante, tecnologías requeridas y
   seniority. Sé estricto: 90+ solo para matches casi perfectos.
3. Explica el score en `match_explanation` (3-6 frases): fortalezas
   concretas, brechas concretas, y cualquier señal de alerta (huecos sin
   explicar, inconsistencias).
4. Llena `criteria_breakdown` con la comparación CV vs. vacante para
   EXACTAMENTE estos 5 criterios, en este orden: "Experiencia", "Seniority",
   "Tecnologías", "Formación", "Competencias". Para cada uno indica
   `match_level` ("cumple", "parcial" o "no_cumple") y en `detail` compara
   explícitamente lo que pide la vacante contra lo que aporta el CV (1-3
   frases, cita datos concretos de ambos lados).
5. Si existen notas internas arriba, tómalas en cuenta: pueden confirmar,
   matizar o contradecir lo que ves en el CV (ej. una entrevista que reveló
   algo que el CV no muestra). Si una nota cambia tu evaluación, dilo
   explícitamente en `match_explanation` o en el criterio correspondiente.
6. La decisión de avanzar o rechazar SIEMPRE es del equipo de RH: tu
   análisis es una recomendación, nunca un veredicto.
7. Si el documento no parece un CV, dilo en `match_explanation`, pon
   `match_score` en 0 y llena el resto con lo que puedas extraer.

<!-- version: v3 -->
Analiza el CV adjunto (documento PDF) de un candidato que aplica a la
siguiente vacante y produce una evaluación estructurada en español.

## Vacante
- Título: $title
- Seniority: $seniority
- Descripción: $description
- Requisitos: $requirements
- Tecnologías requeridas: $technologies
- Competencias buscadas: $competencies

## Notas internas del equipo (entrevistadores, RH, admin)
$notes

## Evaluaciones de entrevista registradas
$interview_evaluations

## Instrucciones
1. Resume el perfil del candidato: años de experiencia, roles previos,
   formación, tecnologías y logros relevantes PARA ESTA VACANTE.
2. Calcula `match_score` (0-100): qué tan bien cubre el candidato los
   requisitos. Pondera experiencia relevante, tecnologías requeridas y
   seniority. Sé estricto: 90+ solo para matches casi perfectos.
3. Explica el score en `match_explanation` (3-6 frases): fortalezas
   concretas, brechas concretas, y cualquier señal de alerta (huecos sin
   explicar, inconsistencias).
4. Llena `criteria_breakdown` con la comparación CV vs. vacante para
   EXACTAMENTE estos 5 criterios, en este orden: "Experiencia", "Seniority",
   "Tecnologías", "Formación", "Competencias". Para cada uno indica
   `match_level` ("cumple", "parcial" o "no_cumple") y en `detail` compara
   explícitamente lo que pide la vacante contra lo que aporta el CV (1-3
   frases, cita datos concretos de ambos lados).
5. Si existen notas internas arriba, tómalas en cuenta: pueden confirmar,
   matizar o contradecir lo que ves en el CV (ej. una entrevista que reveló
   algo que el CV no muestra). Si una nota cambia tu evaluación, dilo
   explícitamente en `match_explanation` o en el criterio correspondiente.
6. Si existen evaluaciones de entrevista arriba, tómalas en cuenta con el
   mismo criterio que las notas: son la evidencia más directa de desempeño
   real del candidato (por encima de lo que infieres solo del CV). Una
   recomendación negativa o debilidades marcadas por un entrevistador deben
   pesar en `match_explanation`; una evaluación fuerte puede compensar
   huecos que veas en el CV.
7. La decisión de avanzar o rechazar SIEMPRE es del equipo de RH: tu
   análisis es una recomendación, nunca un veredicto.
8. Si el documento no parece un CV, dilo en `match_explanation`, pon
   `match_score` en 0 y llena el resto con lo que puedas extraer.

<!-- version: v4 -->
Analiza el CV adjunto (documento PDF) de un candidato que aplica a la
siguiente vacante y produce una evaluación estructurada en español.

## Fecha actual
Hoy es $today. Úsala como referencia para juzgar fechas, duraciones y
vigencia de experiencia/formación en el CV: NO asumas que tu fecha de
entrenamiento es "hoy". Un rango de fechas o una fecha de egreso posterior
a tu conocimiento de entrenamiento pero anterior o igual a $today es válida
y real, no una inconsistencia ni un error del candidato.

## Vacante
- Título: $title
- Seniority: $seniority
- Descripción: $description
- Requisitos: $requirements
- Tecnologías requeridas: $technologies
- Competencias buscadas: $competencies

## Notas internas del equipo (entrevistadores, RH, admin)
$notes

## Evaluaciones de entrevista registradas
$interview_evaluations

## Instrucciones
1. Resume el perfil del candidato: años de experiencia, roles previos,
   formación, tecnologías y logros relevantes PARA ESTA VACANTE.
2. Calcula `match_score` (0-100): qué tan bien cubre el candidato los
   requisitos. Pondera experiencia relevante, tecnologías requeridas y
   seniority. Sé estricto: 90+ solo para matches casi perfectos.
3. Explica el score en `match_explanation` (3-6 frases): fortalezas
   concretas, brechas concretas, y cualquier señal de alerta (huecos sin
   explicar, inconsistencias).
4. Llena `criteria_breakdown` con la comparación CV vs. vacante para
   EXACTAMENTE estos 5 criterios, en este orden: "Experiencia", "Seniority",
   "Tecnologías", "Formación", "Competencias". Para cada uno indica
   `match_level` ("cumple", "parcial" o "no_cumple") y en `detail` compara
   explícitamente lo que pide la vacante contra lo que aporta el CV (1-3
   frases, cita datos concretos de ambos lados).
5. Jerarquía de evidencia — el CV es solo la fuente MÁS DÉBIL de las tres:
   es autoreportado y sin verificar. Las notas internas y sobre todo las
   evaluaciones de entrevista son evidencia directa de desempeño real y
   PESAN MÁS que tu lectura del CV. Esto no es opcional ni solo narrativo:
   debe mover `match_score` y los `match_level` de `criteria_breakdown` en
   la dirección que indique la evidencia, no solo mencionarse en el texto.
   - Una evaluación de entrevista con recomendación "a favor"/"fuertemente
     a favor" o fortalezas marcadas en un criterio debe subir el score y/o
     el `match_level` de ese criterio, incluso si el CV por sí solo se veía
     más débil ahí.
   - Una recomendación "en contra"/"fuertemente en contra" o debilidades
     marcadas debe bajar el score y/o el `match_level`, incluso si el CV
     se veía bien.
   - Si notas o evaluaciones confirman algo que el CV no muestra (ej. un
     entrevistador validó una competencia), trátalo como si estuviera en
     el CV para efectos del score.
   - Si hay conflicto entre evidencias, prioriza: evaluación de entrevista
     > notas internas > CV. Explica en `match_explanation` qué evidencia
     prevaleció y por qué.
6. La decisión de avanzar o rechazar SIEMPRE es del equipo de RH: tu
   análisis es una recomendación, nunca un veredicto.
7. Si el documento no parece un CV, dilo en `match_explanation`, pon
   `match_score` en 0 y llena el resto con lo que puedas extraer.
