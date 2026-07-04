"""Puerto LLM + implementación Claude API.

Mismo patrón que IdentityAdminPort/StoragePort: Protocol como puerto, fake en
tests. Todas las llamadas piden **structured outputs** (`output_config.format`
con JSON Schema): la API garantiza que el primer bloque de texto es JSON
válido contra el schema — sin parseo frágil. Los PDFs (CV) van como bloque
`document` base64 nativo, sin extracción de texto local.
"""
import base64
import json
from dataclasses import dataclass
from typing import Any, Protocol

import anthropic
import structlog
from anthropic.types import (
    Base64ImageSourceParam,
    Base64PDFSourceParam,
    ContentBlockParam,
    DocumentBlockParam,
    ImageBlockParam,
    JSONOutputFormatParam,
    MessageParam,
    OutputConfigParam,
    TextBlockParam,
    ThinkingConfigAdaptiveParam,
)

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


class AnthropicLLM:
    def __init__(self) -> None:
        settings = get_settings()
        if not settings.anthropic_api_key:
            raise LLMUnavailableError(
                "ANTHROPIC_API_KEY is not configured; AI features are disabled"
            )
        self._client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        self._model = settings.anthropic_model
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
        content: list[ContentBlockParam] = []
        if document_pdf is not None:
            content.append(
                DocumentBlockParam(
                    type="document",
                    source=Base64PDFSourceParam(
                        type="base64",
                        media_type="application/pdf",
                        data=base64.standard_b64encode(document_pdf).decode("ascii"),
                    ),
                )
            )
        if image is not None:
            content.append(
                ImageBlockParam(
                    type="image",
                    source=Base64ImageSourceParam(
                        type="base64",
                        media_type=image_media_type,  # type: ignore[typeddict-item]
                        data=base64.standard_b64encode(image).decode("ascii"),
                    ),
                )
            )
        content.append(TextBlockParam(type="text", text=user_text))

        try:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=max_tokens or self._max_tokens,
                system=system,
                thinking=ThinkingConfigAdaptiveParam(type="adaptive"),
                output_config=OutputConfigParam(
                    format=JSONOutputFormatParam(type="json_schema", schema=schema)
                ),
                messages=[MessageParam(role="user", content=content)],
            )
        except anthropic.APIStatusError as exc:
            logger.error("llm_api_error", status=exc.status_code, error=exc.message)
            raise LLMUnavailableError(f"Claude API error ({exc.status_code})") from exc
        except anthropic.APIConnectionError as exc:
            logger.error("llm_connection_error")
            raise LLMUnavailableError("Cannot reach the Claude API") from exc

        if response.stop_reason == "refusal":
            raise LLMUnavailableError("Claude declined the request (refusal)")

        text = next(
            (block.text for block in response.content if block.type == "text"), None
        )
        if text is None:
            raise LLMUnavailableError("Claude returned no text content")
        data: dict[str, Any] = json.loads(text)

        usage = response.usage
        logger.info(
            "llm_call_completed",
            model=response.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
        )
        return LLMResult(
            data=data,
            model=response.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
        )


def get_llm() -> LLMPort:
    """Dependencia/factory; los tests la sobreescriben con un fake. Se crea
    por llamada: el cliente httpx interno es barato y así el worker no
    comparte estado entre jobs."""
    return AnthropicLLM()
