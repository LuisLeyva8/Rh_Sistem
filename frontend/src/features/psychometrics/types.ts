/**
 * El backend guarda `questions` como `Dict[str, Any][]` sin schema fijo (no hay
 * contrato expuesto en el Swagger). Definimos aquí una forma mínima propia —
 * enunciado + categoría opcional + opciones — que el constructor de preguntas
 * usa consistentemente; el backend la acepta tal cual por ser JSON libre.
 */
export interface PsychometricQuestion {
  text: string;
  category?: string;
  options: string[];
}

export function toQuestions(raw: Record<string, unknown>[]): PsychometricQuestion[] {
  return raw.map((item) => ({
    text: typeof item.text === 'string' ? item.text : '',
    category: typeof item.category === 'string' ? item.category : '',
    options: Array.isArray(item.options) ? item.options.filter((o): o is string => typeof o === 'string') : [],
  }));
}
