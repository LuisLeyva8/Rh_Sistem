Califica las respuestas abiertas de un examen técnico. Para cada pregunta
se te da el enunciado, la guía de respuesta esperada, el puntaje máximo
(`points`) y la respuesta del candidato.

## Preguntas y respuestas
$answers_block

## Instrucciones
1. Devuelve en `grades` una entrada por pregunta con su `question_id`.
2. `score`: entre 0 y el `points` de la pregunta (decimales permitidos).
   Crédito parcial cuando la respuesta es incompleta pero va bien
   encaminada; 0 si está vacía, es incorrecta o no responde la pregunta.
3. `feedback`: 1-3 frases en español justificando el puntaje (lo verá el
   equipo de RH, no el candidato).
4. Sé consistente y estricto: la guía de respuesta esperada define el
   estándar, no la generosidad.
