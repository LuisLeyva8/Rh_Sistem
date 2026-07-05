"""Puerto LLM + implementación Gemini API.

Mismo patrón que IdentityAdminPort/StoragePort: Protocol como puerto, fake en
tests. Todas las llamadas piden **structured outputs** (`response_schema` +
`response_mime_type="application/json"`): la API garantiza que la respuesta
es JSON válido contra el schema — sin parseo frágil. Los PDFs (CV) van como
`Part` base64 nativo, sin extracción de texto local.
"""
import json
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
import structlog
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.core.config import get_settings
from app.core.exceptions import AppError

logger = structlog.get_logger(__name__)


class LLMUnavailableError(AppError):
    status_code = 502
    code = "llm_unavailable"


@dataclass(frozen=True)
class LLMResult:
    data: dict[str, Any]
    model: str
    input_tokens: int
    output_tokens: int


class LLMPort(Protocol):
    async def generate_structured(
        self,
        *,
        system: str,
        user_text: str,
        schema: dict[str, Any],
        document_pdf: bytes | None = None,
        image: bytes | None = None,
        image_media_type: str = "image/png",
        max_tokens: int | None = None,
    ) -> LLMResult: ...


def _to_gemini_schema(node: Any) -> Any:
    """Convierte JSON Schema (draft usado en `ai/schemas.py`, `exams/questions.py`)
    al subset OpenAPI que espera `response_schema` de Gemini: sin uniones de
    tipo (`type: [x, "null"]` → `nullable: true`), sin `additionalProperties`,
    tipos en mayúsculas."""
    if isinstance(node, list):
        return [_to_gemini_schema(item) for item in node]
    if not isinstance(node, dict):
        return node

    converted = dict(node)
    converted.pop("additionalProperties", None)

    type_ = converted.get("type")
    if isinstance(type_, list):
        non_null = [t for t in type_ if t != "null"]
        if "null" in type_:
            converted["nullable"] = True
        type_ = non_null[0] if non_null else "string"
    if isinstance(type_, str):
        converted["type"] = type_.upper()

    if "properties" in converted:
        converted["properties"] = {
            key: _to_gemini_schema(value) for key, value in converted["properties"].items()
        }
    if "items" in converted:
        converted["items"] = _to_gemini_schema(converted["items"])

    return converted


class GeminiLLM:
    def __init__(self) -> None:
        settings = get_settings()
        if not settings.gemini_api_key:
            raise LLMUnavailableError(
                "GEMINI_API_KEY is not configured; AI features are disabled"
            )
        self._client = genai.Client(api_key=settings.gemini_api_key)
        self._model = settings.gemini_model
        self._max_tokens = settings.ai_max_tokens

    async def generate_structured(
        self,
        *,
        system: str,
        user_text: str,
        schema: dict[str, Any],
        document_pdf: bytes | None = None,
        image: bytes | None = None,
        image_media_type: str = "image/png",
        max_tokens: int | None = None,
    ) -> LLMResult:
        parts: list[types.Part] = []
        if document_pdf is not None:
            parts.append(types.Part.from_bytes(data=document_pdf, mime_type="application/pdf"))
        if image is not None:
            parts.append(types.Part.from_bytes(data=image, mime_type=image_media_type))
        parts.append(types.Part.from_text(text=user_text))

        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=[types.Content(role="user", parts=parts)],
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    max_output_tokens=max_tokens or self._max_tokens,
                    response_mime_type="application/json",
                    response_schema=_to_gemini_schema(schema),
                ),
            )
        except genai_errors.APIError as exc:
            logger.error("llm_api_error", status=exc.code, error=exc.message)
            raise LLMUnavailableError(f"Gemini API error ({exc.code})") from exc
        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            logger.error("llm_connection_error")
            raise LLMUnavailableError("Cannot reach the Gemini API") from exc

        if not response.candidates:
            block_reason = getattr(response.prompt_feedback, "block_reason", None)
            raise LLMUnavailableError(f"Gemini declined the request ({block_reason})")

        finish_reason = response.candidates[0].finish_reason
        if finish_reason not in (types.FinishReason.STOP, types.FinishReason.MAX_TOKENS):
            raise LLMUnavailableError(f"Gemini declined the request ({finish_reason})")

        text = response.text
        if text is None:
            raise LLMUnavailableError("Gemini returned no text content")
        data: dict[str, Any] = json.loads(text)

        usage = response.usage_metadata
        input_tokens = (usage.prompt_token_count if usage else None) or 0
        output_tokens = (usage.candidates_token_count if usage else None) or 0
        logger.info(
            "llm_call_completed",
            model=self._model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
        return LLMResult(
            data=data,
            model=self._model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )


def get_llm() -> LLMPort:
    """Dependencia/factory; los tests la sobreescriben con un fake. Se crea
    por llamada: el cliente httpx interno es barato y así el worker no
    comparte estado entre jobs."""
    return GeminiLLM()
