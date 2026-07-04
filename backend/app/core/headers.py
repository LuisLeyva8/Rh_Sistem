"""Headers de seguridad en toda respuesta (hardening, Fase 11).

API JSON pura: no sirve HTML, así que la política es simple — nunca sniffing,
nunca en un frame, nunca cachear respuestas (llevan datos por-tenant).
"""
from fastapi import FastAPI, Request, Response

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def register_security_headers(app: FastAPI) -> None:
    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        response.headers.update(_SECURITY_HEADERS)
        return response
