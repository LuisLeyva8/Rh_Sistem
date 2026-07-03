Genera un examen técnico en español para evaluar candidatos a la siguiente
vacante.

## Vacante
- Título: $title
- Seniority: $seniority
- Descripción: $description
- Requisitos: $requirements
- Tecnologías: $technologies

## Instrucciones
1. Genera exactamente $question_count preguntas numeradas desde 1 (campo
   `id` entero consecutivo).
2. Mezcla: ~80% opción múltiple (`kind: "multiple_choice"`, 4 opciones con
   `value` "a"-"d", exactamente una correcta en `correct_value`) y ~20%
   abiertas (`kind: "open"`, con `expected_answer`: la guía de qué debe
   contener una respuesta correcta — el candidato nunca la ve).
3. Calibra la dificultad al seniority indicado. Cubre las tecnologías y
   requisitos de la vacante, no trivia genérica.
4. Cada pregunta vale `points` (usa 1 para estándar, 2 para las más
   difíciles). Las opciones incorrectas deben ser plausibles.
5. `title`: título corto del examen. `description`: 1-2 frases sobre qué
   evalúa.
