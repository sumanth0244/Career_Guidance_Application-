"""End-to-end tests for Email OTP Authentication (real SMTP, expiry, single-use, cooldown, max attempts, login)."""
from datetime import datetime, timedelta
import os
import sys
import uuid
import httpx

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from core.database import SessionLocal  # noqa: E402
from models.otp import EmailOTP  # noqa: E402
from api.auth import _hash_otp  # noqa: E402
from app.email_service import send_otp_email  # noqa: E402


def test_real_smtp_delivery():
    """Verify real SMTP delivery using backend .env credentials."""
    send_otp_email(
        to_email="careconnectoff@gmail.com",
        otp_code="123456",
        purpose="login",
        full_name="SkillForge Verification Test",
    )


def test_email_otp_registration_cooldown_attempts_expiry_and_login():
    # Use Gmail +alias so real SMTP accepts and delivers cleanly
    alias = uuid.uuid4().hex[:8]
    email = f"careconnectoff+sf_{alias}@gmail.com"
    full_name = "Ananya Krishnan"

    with httpx.Client(base_url="http://127.0.0.1:8002", timeout=60.0) as client:
        # 1. Request registration OTP -> dispatches real SMTP email
        req1 = client.post(
            "/api/auth/otp/request",
            json={"email": email, "purpose": "register", "full_name": full_name},
        )
        assert req1.status_code == 200, req1.text
        data1 = req1.json()
        assert data1["expires_in_seconds"] == 300
        assert data1["resend_cooldown_seconds"] == 45
        assert "otp" not in data1  # never expose OTP in response

        # 2. Immediate resend blocked by 45s cooldown
        req_cool = client.post(
            "/api/auth/otp/request",
            json={"email": email, "purpose": "register", "full_name": full_name},
        )
        assert req_cool.status_code == 429

        # 3. Max 5 incorrect attempts lockout
        for attempt_num in range(1, 5):
            bad = client.post(
                "/api/auth/otp/verify",
                json={"email": email, "otp": "000000", "purpose": "register"},
            )
            assert bad.status_code == 400, bad.text
        fifth = client.post(
            "/api/auth/otp/verify",
            json={"email": email, "otp": "000000", "purpose": "register"},
        )
        assert fifth.status_code == 429

        # 4. Expired OTP check (insert a known hashed OTP that expired 1 min ago)
        db = SessionLocal()
        try:
            expired_otp = "654321"
            db.add(
                EmailOTP(
                    email=email,
                    purpose="register",
                    full_name=full_name,
                    otp_hash=_hash_otp(email, "register", expired_otp),
                    attempts=0,
                    used=False,
                    expires_at=datetime.utcnow() - timedelta(minutes=1),
                    resend_available_at=datetime.utcnow() - timedelta(minutes=1),
                )
            )
            db.commit()
        finally:
            db.close()

        exp_res = client.post(
            "/api/auth/otp/verify",
            json={"email": email, "otp": "654321", "purpose": "register"},
        )
        assert exp_res.status_code == 400
        assert "expired" in exp_res.json()["detail"].lower()

        # 5. Valid registration OTP -> issues JWT + single-use enforcement
        db = SessionLocal()
        try:
            valid_reg_otp = "246810"
            db.add(
                EmailOTP(
                    email=email,
                    purpose="register",
                    full_name=full_name,
                    otp_hash=_hash_otp(email, "register", valid_reg_otp),
                    attempts=0,
                    used=False,
                    expires_at=datetime.utcnow() + timedelta(minutes=5),
                    resend_available_at=datetime.utcnow() - timedelta(seconds=1),
                )
            )
            db.commit()
        finally:
            db.close()

        ver_reg = client.post(
            "/api/auth/otp/verify",
            json={"email": email, "otp": "246810", "purpose": "register"},
        )
        assert ver_reg.status_code == 200, ver_reg.text
        token = ver_reg.json()["access_token"]
        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == email
        assert me.json()["is_verified"] is True

        # Single-use: reusing same OTP fails
        reuse = client.post(
            "/api/auth/otp/verify",
            json={"email": email, "otp": "246810", "purpose": "register"},
        )
        assert reuse.status_code == 400

        # 6. Login OTP flow for existing registered student (real SMTP)
        login_req = client.post(
            "/api/auth/otp/request",
            json={"email": email, "purpose": "login"},
        )
        assert login_req.status_code == 200, login_req.text

        db = SessionLocal()
        try:
            valid_login_otp = "135791"
            db.query(EmailOTP).filter(EmailOTP.email == email, EmailOTP.purpose == "login").update({"used": True})
            db.add(
                EmailOTP(
                    email=email,
                    purpose="login",
                    full_name=full_name,
                    otp_hash=_hash_otp(email, "login", valid_login_otp),
                    attempts=0,
                    used=False,
                    expires_at=datetime.utcnow() + timedelta(minutes=5),
                    resend_available_at=datetime.utcnow() + timedelta(seconds=45),
                )
            )
            db.commit()
        finally:
            db.close()

        ver_login = client.post(
            "/api/auth/otp/verify",
            json={"email": email, "otp": "135791", "purpose": "login"},
        )
        assert ver_login.status_code == 200, ver_login.text
        assert ver_login.json()["access_token"]
