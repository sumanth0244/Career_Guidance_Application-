"""Email OTP verification model (hashed OTPs, 5-min expiry, single-use, attempt limits)."""
from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Integer, String

from core.database import Base


class EmailOTP(Base):
    """Stores hashed 6-digit email OTPs for registration and login."""
    __tablename__ = "email_otps"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), nullable=False, index=True)
    purpose = Column(String(20), nullable=False)  # register | login
    full_name = Column(String(255), nullable=True)
    otp_hash = Column(String(128), nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    used = Column(Boolean, default=False, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    resend_available_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
