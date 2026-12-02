"""Admin hesabı oluşturur (veya mevcut bir kullanıcıyı admin yapar).

Admin hesabı güvenlik nedeniyle API üzerinden açılamaz. Sunucuda / geliştirme
ortamında şu komutla oluşturulur (backend klasöründen):

    python -m app.scripts.create_admin --phone 5550000000 --name "Admin Kullanıcı"

Parola komut satırına yazılmaz, güvenli şekilde sorulur
(otomasyon için ADMIN_PASSWORD ortam değişkeni de kullanılabilir).
"""

import argparse
import getpass
import os
import sys
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.user import User
from app.models.role import Role
from app.repositories.user_repository import UserRepository
from app.services.user_service import password_hash

MIN_ADMIN_PASSWORD_LENGTH = 8


def create_or_promote_admin(
    session: Session,
    full_name: str,
    phone_number: str,
    password: str,
    email: str | None = None,
) -> User:
    phone_number = phone_number.strip()

    if not phone_number:
        raise ValueError("Telefon numarası boş olamaz.")

    if len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Admin parolası en az {MIN_ADMIN_PASSWORD_LENGTH} karakter olmalı."
        )

    user = UserRepository.get_by_phone(session, phone_number)

    if user is not None:
        # Mevcut kullanıcı: rolü admin yap, parolayı verilen parolayla güncelle.
        admin_role = session.query(Role).filter(Role.code == "admin").one_or_none()
        if admin_role is None:
            raise ValueError("'admin' rolü veritabanında tanımlı değil.")
        if admin_role not in user.roles:
            user.roles.append(admin_role)
        user.password_hash = password_hash.hash(password)
        user.deleted_at = None
        user.is_active = True
        session.commit()
        session.refresh(user)
        return user

    admin_role = session.query(Role).filter(Role.code == "admin").one_or_none()
    if admin_role is None:
        raise ValueError("'admin' rolü veritabanında tanımlı değil.")

    user = User(
        full_name=full_name,
        phone_number=phone_number,
        email=email,
        password_hash=password_hash.hash(password),
        roles=[admin_role],
        created_at=datetime.now(timezone.utc),
    )

    return UserRepository.create(session, user)


def main() -> int:
    parser = argparse.ArgumentParser(description="Admin hesabı oluştur / yükselt")
    parser.add_argument("--phone", required=True, help="Telefon numarası")
    parser.add_argument("--name", default="Platform Admin", help="Ad soyad")
    parser.add_argument("--email", default=None, help="E-posta (isteğe bağlı)")
    args = parser.parse_args()

    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Admin parolası: ")

    from app.database import SessionLocal

    with SessionLocal() as session:
        try:
            user = create_or_promote_admin(
                session, args.name, args.phone, password, args.email
            )
        except ValueError as error:
            print(f"Hata: {error}", file=sys.stderr)
            return 1

    print(f"Admin hazır: id={user.id}, telefon={user.phone_number}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
