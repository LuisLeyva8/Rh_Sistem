"""Prompts versionados.

Dos esquemas conviven:
- Un archivo por versión (`prompts/<nombre>_v<N>.md`): esquema original.
- Un archivo consolidado por familia (`prompts/<familia>.md`) con todas sus
  versiones dentro, separadas por marcadores `<!-- version: vN -->`. Se usa
  cuando ya se acumularon varias versiones y conviene verlas juntas (diff
  entre versiones a simple vista) en vez de archivos sueltos.

En ambos casos, cambiar un prompt = nueva versión + actualizar la constante
aquí; el registro de uso guarda qué versión produjo cada resultado. Se usa
string.Template ($variables) para no pelear con las llaves de los ejemplos
JSON dentro de los prompts.
"""
import re
from functools import lru_cache
from pathlib import Path
from string import Template

_PROMPTS_DIR = Path(__file__).parent / "prompts"
_VERSION_HEADER = re.compile(r"^<!-- version: (\w+) -->$")

CV_ANALYSIS_PROMPT = "cv_analysis_v4"
EXAM_GENERATION_PROMPT = "exam_generation_v1"
EXAM_GRADING_PROMPT = "exam_grading_v1"
RANKING_EXPLANATION_PROMPT = "ranking_explanation_v1"
EXAM_OCR_PROMPT = "exam_ocr_v1"
FACE_VERIFICATION_PROMPT = "face_verification_v1"


@lru_cache
def _load_versioned_sections(family: str) -> dict[str, str]:
    text = (_PROMPTS_DIR / f"{family}.md").read_text(encoding="utf-8")
    sections: dict[str, str] = {}
    version: str | None = None
    lines: list[str] = []
    for line in text.splitlines():
        match = _VERSION_HEADER.match(line)
        if match:
            if version:
                sections[version] = "\n".join(lines).strip() + "\n"
            version = match.group(1)
            lines = []
        else:
            lines.append(line)
    if version:
        sections[version] = "\n".join(lines).strip() + "\n"
    return sections


@lru_cache
def _load(name: str) -> Template:
    family, _, version = name.rpartition("_")
    consolidated = _PROMPTS_DIR / f"{family}.md"
    if version.startswith("v") and consolidated.exists():
        return Template(_load_versioned_sections(family)[version])
    return Template((_PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8"))


def render_prompt(name: str, **variables: str) -> str:
    return _load(name).substitute(**variables)
