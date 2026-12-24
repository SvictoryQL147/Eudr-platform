"""
Transactional email: password resets and team invitations.

"console" (default) prints the email to the server log and keeps it in
OUTBOX — enough for local development and tests. "resend" posts to the
Resend API (https://resend.com, free tier covers early usage). Sending
never raises into the request: a failed email is logged and reported back
as False so the route can fall back to showing the link to an admin.
"""
import html
import logging

import httpx

from app.config import Settings

log = logging.getLogger("ala.email")
OUTBOX: list[dict] = []  # console backend only; tests read this


def _layout(settings: Settings, heading: str, body_html: str, button_text: str, button_url: str, footer: str) -> str:
    name = html.escape(settings.app_name)
    return f"""<!doctype html><html><body style="margin:0;background:#F6FBE9;font-family:Geist,Segoe UI,Arial,sans-serif;color:#0B1F0F">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="padding:32px 12px"><tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border-radius:16px;overflow:hidden;border:1px solid #DCE6D3">
<tr><td style="background:#014B17;padding:22px 28px;color:#F6FBE9;font-size:18px;font-weight:600;letter-spacing:-.01em">{name}<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#98C922;margin-left:4px;vertical-align:1px"></span></td></tr>
<tr><td style="padding:28px">
<h1 style="margin:0 0 12px;font-size:20px;line-height:1.3">{html.escape(heading)}</h1>
<div style="font-size:15px;line-height:1.6;color:#3d4b42">{body_html}</div>
<p style="margin:26px 0"><a href="{html.escape(button_url)}" style="background:#98C922;color:#0B1F0F;text-decoration:none;padding:12px 22px;border-radius:999px;font-weight:600;display:inline-block">{html.escape(button_text)}</a></p>
<p style="font-size:12px;color:#7a877e;line-height:1.5;word-break:break-all">If the button doesn't work, paste this link into your browser:<br>{html.escape(button_url)}</p>
</td></tr>
<tr><td style="padding:16px 28px;border-top:1px solid #eef1ed;font-size:12px;color:#7a877e">{html.escape(footer)}</td></tr>
</table></td></tr></table></body></html>"""


def send_email(settings: Settings, to: str, subject: str, html_body: str, text_body: str,
               attachments: list[dict] | None = None, reply_to: str | None = None) -> bool:
    """attachments: [{"filename": str, "content": base64 str}] (Resend's format)."""
    if settings.email_backend == "resend":
        if not settings.resend_api_key:
            log.error("EUDR_EMAIL_BACKEND=resend but EUDR_RESEND_API_KEY is empty")
            return False
        try:
            r = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                json={"from": settings.email_from, "to": [to], "subject": subject, "html": html_body, "text": text_body,
                      **({"attachments": attachments} if attachments else {}),
                      **({"reply_to": reply_to} if reply_to else {})},
                timeout=15,
            )
            if r.status_code >= 300:
                log.error("Resend rejected email to %s: %s %s", to, r.status_code, r.text[:300])
                return False
            return True
        except httpx.HTTPError as exc:
            log.error("Resend request failed: %s", exc)
            return False
    OUTBOX.append({"to": to, "subject": subject, "html": html_body, "text": text_body,
                   "attachments": [a["filename"] for a in attachments or []], "reply_to": reply_to})
    del OUTBOX[:-50]
    log.warning("EMAIL (console backend) to=%s subject=%s\n%s", to, subject, text_body)
    return False  # not actually delivered


def send_password_reset(settings: Settings, to: str, name: str, url: str) -> bool:
    subject = f"Reset your {settings.app_name} password"
    body = (f"<p>Hi {html.escape(name.split()[0] if name else '')},</p>"
            f"<p>Someone asked to reset the password for your {html.escape(settings.app_name)} account. "
            "The link works once and expires in 1 hour.</p>")
    text = f"Hi,\n\nReset your {settings.app_name} password (link expires in 1 hour):\n{url}\n\nIf you didn't ask for this, ignore this email."
    return send_email(settings, to, subject,
                      _layout(settings, "Reset your password", body, "Choose a new password", url,
                              "Didn't ask for this? You can ignore this email; your password stays the same."), text)


def send_invite(settings: Settings, to: str, name: str, inviter: str, org: str, role_label: str, url: str) -> bool:
    subject = f"{inviter} invited you to {org} on {settings.app_name}"
    body = (f"<p>Hi {html.escape(name.split()[0] if name else '')},</p>"
            f"<p><b>{html.escape(inviter)}</b> added you to <b>{html.escape(org)}</b> on {html.escape(settings.app_name)} "
            f"as <b>{html.escape(role_label)}</b>. {html.escape(settings.app_name)} keeps farm, batch and shipment records "
            "ready for EU deforestation (EUDR) checks.</p><p>Set a password to activate your account. The link expires in 7 days.</p>")
    text = f"{inviter} invited you to {org} on {settings.app_name} as {role_label}.\nSet your password (expires in 7 days):\n{url}"
    return send_email(settings, to, subject,
                      _layout(settings, f"Join {org}", body, "Accept invitation", url,
                              "Not expecting this? You can ignore this email."), text)


def send_membership_invite(settings: Settings, to: str, name: str, inviter: str, org: str, role_label: str,
                           url: str) -> bool:
    subject = f"{inviter} added you to {org} on {settings.app_name}"
    body = (f"<p>Hi {html.escape(name.split()[0] if name else '')},</p>"
            f"<p><b>{html.escape(inviter)}</b> invited you to join <b>{html.escape(org)}</b> as "
            f"<b>{html.escape(role_label)}</b>. You keep your existing account; sign in and accept to switch "
            "between the two from your account menu.</p>")
    text = f"{inviter} invited you to join {org} on {settings.app_name} as {role_label}.\nSign in to accept:\n{url}"
    return send_email(settings, to, subject,
                      _layout(settings, f"Join {org}", body, "See invitation", url,
                              "Not expecting this? You can ignore this email."), text)


def send_relationship_invite(settings: Settings, to: str, inviter: str, org: str, their_side: str,
                             commodities: list[str], message: str | None, url: str) -> bool:
    role = "a buyer" if their_side == "buyer" else "a supplier"
    goods = ", ".join(c.replace("_", " ") for c in commodities)
    subject = f"{org} wants to connect with you on {settings.app_name}"
    note = f"<p style=\"border-left:3px solid #C9E36B;padding-left:12px\">{html.escape(message)}</p>" if message else ""
    body = (f"<p><b>{html.escape(inviter)}</b> at <b>{html.escape(org)}</b> invited your company to connect on "
            f"{html.escape(settings.app_name)} as {role} of {html.escape(goods)}.</p>{note}"
            "<p>Accepting links the two companies. It doesn't share any records on its own; each company "
            "chooses what to share. The link expires in 14 days.</p>")
    text = (f"{inviter} at {org} invited your company to connect on {settings.app_name} as {role} of {goods}.\n"
            + (f"\n{message}\n" if message else "") + f"\nOpen the invitation (expires in 14 days):\n{url}")
    return send_email(settings, to, subject,
                      _layout(settings, f"Connect with {org}", body, "Open invitation", url,
                              "Not expecting this? You can ignore this email."), text)


def send_lead(settings: Settings, lead: dict, attachment: dict | None) -> bool:
    """A free-check request from the website, sent to the team's inbox.
    Reply goes straight to the person who asked."""
    if not settings.leads_email:
        log.error("Free-check request from %s not sent: EUDR_LEADS_EMAIL is empty", lead.get("email"))
        return False
    rows = [("Name", lead["name"]), ("Work email", lead["email"]), ("Company", lead["company"]),
            ("Crop", lead.get("crop") or ""), ("Size (kg)", lead.get("kg") or ""), ("Phone", lead.get("phone") or ""),
            ("Plot file", attachment["filename"] if attachment else "none")]
    table = "".join(f'<tr><td style="padding:6px 12px 6px 0;color:#4F5D4F">{html.escape(k)}</td>'
                    f'<td style="padding:6px 0;font-weight:600">{html.escape(str(v))}</td></tr>' for k, v in rows)
    body = f'<p>New free shipment check request from the website.</p><table role="presentation">{table}</table>'
    text = "New free shipment check request\n\n" + "\n".join(f"{k}: {v}" for k, v in rows)
    page = _layout(settings, "Free shipment check request", body, "Reply to " + lead["name"].split()[0],
                   f"mailto:{lead['email']}", "Sent from the free check form on the website.")
    return send_email(settings, settings.leads_email, f"Free check: {lead['company']} ({lead['name']})", page, text,
                      attachments=[attachment] if attachment else None, reply_to=lead["email"])
