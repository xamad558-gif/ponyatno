"""Sending the sign-up confirmation e-mail.

Brevo's HTTP API, not SMTP: Render's free services block the SMTP ports, and
an HTTPS call works from any host. Without BREVO_API_KEY (development and
tests) the message is not sent; the link is written to the log instead, so a
developer can still open it.

The letter is short and plain, in the student's own language, with the link
both as a button and as text (some mail clients hide buttons).
"""

from __future__ import annotations

import html
import logging

import httpx

from ...core.settings import Settings

log = logging.getLogger("ponyatno.mail")

BREVO_URL = "https://api.brevo.com/v3/smtp/email"

TEXTS: dict[str, dict[str, str]] = {
    "ar": {
        "subject": "Понятно — تأكيد البريد الإلكتروني",
        "hello": "مرحبًا {name}،",
        "body": "افتح هذا الرابط لتأكيد بريدك وتفعيل حسابك في «Понятно»:",
        "button": "تأكيد البريد",
        "ttl": "الرابط صالح {hours} ساعة.",
        "ignore": "إن لم تنشئ حسابًا فتجاهل هذه الرسالة.",
    },
    "en": {
        "subject": "Понятно — confirm your e-mail",
        "hello": "Hello {name},",
        "body": "Open this link to confirm your e-mail and activate your Понятно account:",
        "button": "Confirm e-mail",
        "ttl": "The link is valid for {hours} hours.",
        "ignore": "If you did not create an account, ignore this message.",
    },
    "fr": {
        "subject": "Понятно — confirmez votre e-mail",
        "hello": "Bonjour {name},",
        "body": "Ouvrez ce lien pour confirmer votre e-mail et activer votre compte Понятно :",
        "button": "Confirmer l’e-mail",
        "ttl": "Le lien est valable {hours} heures.",
        "ignore": "Si vous n’avez pas créé de compte, ignorez ce message.",
    },
    "ru": {
        "subject": "Понятно — подтвердите e-mail",
        "hello": "Здравствуйте, {name}!",
        "body": "Откройте ссылку, чтобы подтвердить e-mail и активировать учётную запись «Понятно»:",
        "button": "Подтвердить e-mail",
        "ttl": "Ссылка действует {hours} ч.",
        "ignore": "Если вы не создавали учётную запись, просто проигнорируйте это письмо.",
    },
}


def compose(name: str, link: str, lang: str, hours: int) -> tuple[str, str, str]:
    """Subject, HTML and plain text of the confirmation letter."""
    t = TEXTS.get(lang, TEXTS["en"])
    rtl = lang == "ar"
    hello = t["hello"].format(name=name)
    ttl = t["ttl"].format(hours=hours)
    text = f"{hello}\n\n{t['body']}\n{link}\n\n{ttl}\n{t['ignore']}\n"
    e = html.escape
    body = (
        f'<div dir="{"rtl" if rtl else "ltr"}" style="font-family:Arial,sans-serif;font-size:15px;line-height:1.6;color:#1d2433">'
        f"<p>{e(hello)}</p><p>{e(t['body'])}</p>"
        f'<p><a href="{e(link)}" style="display:inline-block;background:#1f3a5f;color:#fff;padding:10px 18px;'
        f'border-radius:8px;text-decoration:none">{e(t["button"])}</a></p>'
        f'<p style="font-size:13px;color:#555" dir="ltr">{e(link)}</p>'
        f'<p style="font-size:13px;color:#555">{e(ttl)}<br>{e(t["ignore"])}</p></div>'
    )
    return t["subject"], body, text


def send_confirmation(settings: Settings, *, email: str, name: str, lang: str, link: str) -> bool:
    """Send the letter; True when the mail service accepted it.

    Never raises: the account is already saved, and the student can ask for
    the letter again. A failure is logged for the administrator.
    """
    subject, body, text = compose(name, link, lang, settings.email_link_ttl_hours)
    if not settings.brevo_api_key or not settings.mail_from:
        log.warning("e-mail confirmation not sent (no BREVO_API_KEY / MAIL_FROM); link for %s: %s", email, link)
        return False
    payload = {
        "sender": {"email": settings.mail_from, "name": settings.mail_from_name},
        "to": [{"email": email, "name": name}],
        "subject": subject,
        "htmlContent": body,
        "textContent": text,
    }
    try:
        r = httpx.post(BREVO_URL, json=payload, timeout=10,
                       headers={"api-key": settings.brevo_api_key, "accept": "application/json"})
    except httpx.HTTPError as exc:
        log.error("e-mail confirmation to %s failed: %s", email, exc)
        return False
    if r.status_code >= 300:
        log.error("e-mail confirmation to %s refused by Brevo: %s %s", email, r.status_code, r.text[:300])
        return False
    return True
