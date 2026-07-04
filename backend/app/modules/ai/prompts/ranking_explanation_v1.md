Explica el ranking de candidatos de la siguiente vacante, en español.

## Vacante
- Título: $title
- Seniority: $seniority

## Pesos configurados (por componente, 0-100)
$weights

## Ranking (posición, total 0-100 y componentes; null = aún sin evaluar)
$candidates_block

## Instrucciones
1. Devuelve en `explanations` una entrada por posición del ranking.
2. `explanation`: 2-4 frases factuales sobre por qué el candidato está en
   esa posición: qué componentes lo sostienen, cuáles le faltan o lo
   debilitan, y qué evaluación pendiente cambiaría más su posición.
3. No inventes datos: solo usa los componentes dados. Un componente null
   significa "sin evaluar", nunca "cero".
4. La decisión de avanzar o descartar SIEMPRE es del equipo de RH.
