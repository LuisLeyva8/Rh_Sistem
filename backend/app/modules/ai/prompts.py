"""Prompts versionados en archivos (`prompts/<nombre>_v<N>.md`).

Cambiar un prompt = nuevo archivo con versión nueva + actualizar la constante
aquí; el registro de uso guarda qué versión produjo cada resultado. Se usa
string.Template ($variables) para no pelear con las llaves de los ejemplos
JSON dentro de los prompts.
"""
from functools import lru_cache
from pathlib import Path
from string import Template

_PROMPTS_DIR = Path(__file__).parent / "prompts"

CV_ANALYSIS_PROMPT = "cv_analysis_v1"
EXAM_GENERATION_PROMPT = "exam_generation_v1"
EXAM_GRADING_PROMPT = "exam_grading_v1"
RANKING_EXPLANATION_PROMPT = "ranking_explanation_v1"
EXAM_OCR_PROMPT = "exam_ocr_v1"


@lru_cache
def _load(name: str) -> Template:
    return Template((_PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8"))


def render_prompt(name: str, **variables: str) -> str:
    return _load(name).substitute(**variables)
