"""Real SMTP email delivery service for SkillForge AI Email OTP authentication."""
from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import structlog

from core.config import settings

logger = structlog.get_logger(__name__)


def send_otp_email(to_email: str, otp_code: str, purpose: str, full_name: str | None = None) -> None:
    """Send a SkillForge-branded 6-digit OTP email via configured SMTP. Never logs otp_code."""
    smtp_user = (settings.SMTP_USER or "").strip()
    smtp_pass = (settings.SMTP_PASSWORD or "").strip()
    smtp_from = (settings.SMTP_FROM or smtp_user).strip()

    if not smtp_user or not smtp_pass or not smtp_from:
        raise RuntimeError("SMTP credentials are not configured in backend .env.")

    action_label = "Verify your new SkillForge account" if purpose == "register" else "Sign in to SkillForge AI"
    greeting = f"Hi {full_name}," if full_name else "Hi,"
    expire_mins = settings.OTP_EXPIRE_MINUTES

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Your SkillForge AI Verification Code ({action_label})"
    msg["From"] = f"SkillForge AI <{smtp_from}>"
    msg["To"] = to_email

    text_body = (
        f"{greeting}\n\n"
        f"Use the following 6-digit verification code to {action_label.lower()}:\n\n"
        f"    {otp_code}\n\n"
        f"This code expires in {expire_mins} minutes and can only be used once.\n"
        "If you did not request this code, you can safely ignore this email.\n\n"
        "— SkillForge AI Career Intelligence"
    )

    html_body = f"""<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;background:#0b0f1c;font-family:Arial,Helvetica,sans-serif;color:#e2e8f0;">
  <table width="100%" cellpadding="0" cellspacing="0" style="padding:32px 16px;">
    <tr>
      <td align="center">
        <table width="520" cellpadding="0" cellspacing="0" style="max-width:520px;background:#111827;border:1px solid #1f2937;border-radius:14px;padding:32px;">
          <tr>
            <td>
              <div style="font-size:13px;font-weight:700;letter-spacing:1.2px;color:#22d3ee;text-transform:uppercase;margin-bottom:8px;">
                SkillForge AI
              </div>
              <h2 style="margin:0 0 12px;font-size:20px;color:#f8fafc;">{action_label}</h2>
              <p style="margin:0 0 18px;font-size:14px;line-height:1.6;color:#cbd5e1;">
                {greeting}<br/>
                Enter this 6-digit one-time verification code to continue:
              </p>
              <div style="background:#030712;border:1px solid #334155;border-radius:10px;padding:18px;text-align:center;margin:0 0 20px;">
                <span style="font-size:32px;font-weight:700;letter-spacing:8px;color:#22d3ee;font-family:monospace;">{otp_code}</span>
              </div>
              <p style="margin:0 0 10px;font-size:13px;color:#94a3b8;line-height:1.5;">
                • Expires in <strong>{expire_mins} minutes</strong> and works <strong>only once</strong>.<br/>
                • Never share this code with anyone.
              </p>
              <p style="margin:18px 0 0;font-size:12px;color:#64748b;border-top:1px solid #1f2937;padding-top:14px;">
                If you did not request this verification code, please ignore this message.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as server:
        if settings.SMTP_USE_TLS:
            server.starttls()
        server.login(smtp_user, smtp_pass)
        server.sendmail(smtp_from, [to_email], msg.as_string())

    logger.info("OTP email dispatched", recipient=to_email, purpose=purpose)
