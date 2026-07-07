"""Envoltorio HTML para correos salientes: aplica marca del tenant (logo,
nombre, colores) sobre el texto plano ya renderizado (`Message.body`), y
convierte el primer enlace suelto en un botón en vez de dejar la URL pelada.
El texto plano original nunca se toca — sigue siendo lo que se guarda en el
expediente y el fallback multipart/alternative del correo.
"""
from __future__ import annotations

import html
import re

from app.modules.messaging.models import EmailDesign

DEFAULT_PRIMARY = "#4F46E5"
DEFAULT_SECONDARY = "#0EA5E9"

_URL_PATTERN = re.compile(r"https?://\S+")
_CTA_LABEL = "Abrir enlace"


def _extract_cta(body: str) -> tuple[str, str | None]:
    """Saca la primera URL del texto; devuelve (texto sin la URL, url o None)."""
    match = _URL_PATTERN.search(body)
    if match is None:
        return body, None
    remaining = body[: match.start()] + body[match.end() :]
    remaining = re.sub(r"\n{3,}", "\n\n", remaining).strip()
    return remaining, match.group(0)


def _paragraphs_html(text: str) -> str:
    blocks = [p.strip() for p in text.split("\n\n") if p.strip()]
    return "".join(
        f'<p style="margin:0 0 16px 0;line-height:1.5;">'
        f'{html.escape(block).replace(chr(10), "<br>")}</p>'
        for block in blocks
    )


def _button_html(url: str, *, background: str, text_color: str = "#ffffff") -> str:
    safe_url = html.escape(url, quote=True)
    return (
        f'<a href="{safe_url}" target="_blank" rel="noopener" '
        f'style="display:inline-block;background:{background};color:{text_color};'
        f'text-decoration:none;font-weight:600;padding:12px 28px;border-radius:6px;'
        f'font-family:Arial,Helvetica,sans-serif;font-size:15px;">{_CTA_LABEL}</a>'
    )


def _link_html(url: str, *, color: str) -> str:
    safe_url = html.escape(url, quote=True)
    return (
        f'<a href="{safe_url}" target="_blank" rel="noopener" '
        f'style="color:{color};font-weight:600;text-decoration:underline;'
        f'font-family:Arial,Helvetica,sans-serif;font-size:15px;">{_CTA_LABEL}</a>'
    )


def _logo_html(logo_url: str | None, tenant_name: str, *, max_height: int = 40) -> str:
    if logo_url:
        safe_url = html.escape(logo_url, quote=True)
        return f'<img src="{safe_url}" alt="{html.escape(tenant_name)}" height="{max_height}" style="max-height:{max_height}px;">'
    return f'<span style="font-size:18px;font-weight:700;">{html.escape(tenant_name)}</span>'


def _wrap_document(inner: str, *, background: str = "#f1f5f9") -> str:
    return (
        '<!doctype html><html><body style="margin:0;padding:24px;'
        f'background:{background};font-family:Arial,Helvetica,sans-serif;color:#1e293b;">'
        f"{inner}</body></html>"
    )


def _render_classic(
    *, tenant_name: str, logo_url: str | None, primary: str, secondary: str,
    subject: str | None, paragraphs_html: str, cta_url: str | None,
) -> str:
    cta = f'<div style="text-align:center;margin:24px 0;">{_button_html(cta_url, background=primary)}</div>' if cta_url else ""
    subject_html = f'<h2 style="margin:0 0 16px 0;font-size:20px;color:#0f172a;">{html.escape(subject)}</h2>' if subject else ""
    return _wrap_document(
        '<div style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:10px;'
        f'overflow:hidden;border-top:4px solid {primary};">'
        '<div style="padding:28px 32px 0 32px;text-align:center;">'
        f"{_logo_html(logo_url, tenant_name)}"
        "</div>"
        f'<div style="padding:24px 32px 32px 32px;">{subject_html}{paragraphs_html}{cta}</div>'
        f'<div style="padding:16px 32px;border-top:1px solid {secondary}22;'
        f'background:#f8fafc;text-align:center;font-size:12px;color:#94a3b8;">'
        f"Enviado por {html.escape(tenant_name)}</div>"
        "</div>"
    )


def _render_modern(
    *, tenant_name: str, logo_url: str | None, primary: str, secondary: str,
    subject: str | None, paragraphs_html: str, cta_url: str | None,
) -> str:
    cta = f'<div style="margin:24px 0;">{_button_html(cta_url, background=secondary)}</div>' if cta_url else ""
    subject_html = f'<h2 style="margin:0 0 16px 0;font-size:20px;color:#0f172a;">{html.escape(subject)}</h2>' if subject else ""
    return _wrap_document(
        '<div style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:10px;overflow:hidden;">'
        f'<div style="background:{primary};padding:22px 32px;">'
        '<span style="color:#ffffff;">'
        f"{_logo_html(logo_url, tenant_name)}"
        "</span></div>"
        f'<div style="padding:28px 32px;">{subject_html}{paragraphs_html}{cta}</div>'
        '<div style="padding:14px 32px;background:#f8fafc;text-align:left;'
        'font-size:12px;color:#94a3b8;">'
        f"Enviado por {html.escape(tenant_name)}</div>"
        "</div>"
    )


def _render_minimal(
    *, tenant_name: str, logo_url: str | None, primary: str, secondary: str,
    subject: str | None, paragraphs_html: str, cta_url: str | None,
) -> str:
    cta = f'<div style="margin:20px 0;">{_link_html(cta_url, color=primary)}</div>' if cta_url else ""
    subject_html = f'<h2 style="margin:0 0 14px 0;font-size:18px;color:#0f172a;">{html.escape(subject)}</h2>' if subject else ""
    return _wrap_document(
        '<div style="max-width:520px;margin:0 auto;background:#ffffff;padding:28px 30px;'
        f'border-radius:8px;border:1px solid #e2e8f0;">'
        f'<div style="margin-bottom:16px;">{_logo_html(logo_url, tenant_name, max_height=28)}</div>'
        f'<div style="height:2px;background:{secondary};width:40px;margin-bottom:20px;"></div>'
        f"{subject_html}{paragraphs_html}{cta}"
        '<div style="margin-top:24px;font-size:11px;color:#94a3b8;">'
        f"Enviado por {html.escape(tenant_name)}</div>"
        "</div>",
        background="#ffffff",
    )


_RENDERERS = {
    EmailDesign.CLASSIC: _render_classic,
    EmailDesign.MODERN: _render_modern,
    EmailDesign.MINIMAL: _render_minimal,
}


def render_email_html(
    *,
    design: EmailDesign,
    tenant_name: str,
    logo_url: str | None,
    primary_color: str | None,
    secondary_color: str | None,
    subject: str | None,
    body: str,
) -> str:
    text, cta_url = _extract_cta(body)
    renderer = _RENDERERS.get(design, _render_classic)
    return renderer(
        tenant_name=tenant_name,
        logo_url=logo_url,
        primary=primary_color or DEFAULT_PRIMARY,
        secondary=secondary_color or DEFAULT_SECONDARY,
        subject=subject,
        paragraphs_html=_paragraphs_html(text),
        cta_url=cta_url,
    )
