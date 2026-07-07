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
