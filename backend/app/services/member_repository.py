"""Repositório de Membros, Perfil Base, Reset de Senha e Push Tokens."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Protocol

from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from ..db import get_connection


class DuplicateEmailError(Exception):
    """E-mail já cadastrado na tabela members."""


class MemberRepository(Protocol):
    def create_member(
        self,
        *,
        name: str,
        email: str,
        password_hash: str,
        birthdate: Optional[date] = None,
    ) -> Dict[str, Any]: ...

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]: ...

    def get_by_id(self, member_id: str) -> Optional[Dict[str, Any]]: ...

    def update_profile(self, member_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]: ...

    def create_password_reset_token(
        self,
        member_id: str,
        token_hash: str,
        expires_minutes: int = 30,
    ) -> None: ...

    def consume_password_reset_token(
        self,
        token_hash: str,
        new_password_hash: str,
    ) -> bool: ...

    def upsert_device_token(self, member_id: str, expo_push_token: str, platform: str) -> None: ...


_UPDATABLE_PROFILE_COLUMNS = (
    "name",
    "region",
    "max_radius_km",
    "interests",
    "sociability",
    "conversation_style",
    "frequency",
    "wheelchair_required",
    "noise_tolerance",
    "large_text",
)


class PostgresMemberRepository:
    """Implementação oficial conectada ao PostgreSQL."""

    def create_member(
        self,
        *,
        name: str,
        email: str,
        password_hash: str,
        birthdate: Optional[date] = None,
    ) -> Dict[str, Any]:
        member_id = uuid.uuid4()
        clean_email = email.strip().lower()
        try:
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO members (member_id, name, email, password_hash, birthdate)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING *
                        """,
                        (member_id, name.strip(), clean_email, password_hash, birthdate),
                    )
                    row = cur.fetchone()
                conn.commit()
                return dict(row)
        except UniqueViolation as exc:
            raise DuplicateEmailError("E-mail já cadastrado.") from exc

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        clean_email = email.strip().lower()
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM members WHERE LOWER(email) = %s", (clean_email,))
                row = cur.fetchone()
                return dict(row) if row else None

    def get_by_id(self, member_id: str) -> Optional[Dict[str, Any]]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM members WHERE member_id = %s", (member_id,))
                row = cur.fetchone()
                return dict(row) if row else None

    def update_profile(self, member_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        fields = {k: v for k, v in updates.items() if k in _UPDATABLE_PROFILE_COLUMNS and v is not None}
        if not fields:
            return self.get_by_id(member_id)

        set_clauses: List[str] = []
        params: List[Any] = []
        for col, val in fields.items():
            set_clauses.append(f"{col} = %s")
            params.append(Jsonb(val) if col == "interests" else val)

        set_clauses.append("updated_at = NOW()")
        params.append(member_id)

        sql = f"UPDATE members SET {', '.join(set_clauses)} WHERE member_id = %s RETURNING *"
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, tuple(params))
                row = cur.fetchone()
            conn.commit()
            return dict(row) if row else None

    def create_password_reset_token(
        self,
        member_id: str,
        token_hash: str,
        expires_minutes: int = 30,
    ) -> None:
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO password_reset_tokens (token_id, member_id, token_hash, expires_at)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (uuid.uuid4(), member_id, token_hash, expires_at),
                )
            conn.commit()

    def consume_password_reset_token(self, token_hash: str, new_password_hash: str) -> bool:
        now = datetime.now(timezone.utc)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT token_id, member_id
                    FROM password_reset_tokens
                    WHERE token_hash = %s
                      AND used_at IS NULL
                      AND expires_at > %s
                    FOR UPDATE
                    """,
                    (token_hash, now),
                )
                token_row = cur.fetchone()
                if not token_row:
                    conn.rollback()
                    return False

                cur.execute(
                    "UPDATE members SET password_hash = %s, updated_at = NOW() WHERE member_id = %s",
                    (new_password_hash, token_row["member_id"]),
                )
                cur.execute(
                    "UPDATE password_reset_tokens SET used_at = %s WHERE token_id = %s",
                    (now, token_row["token_id"]),
                )
            conn.commit()
            return True

    def upsert_device_token(self, member_id: str, expo_push_token: str, platform: str) -> None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO device_tokens (member_id, expo_push_token, platform, active, updated_at)
                    VALUES (%s, %s, %s, TRUE, NOW())
                    ON CONFLICT (expo_push_token) DO UPDATE
                    SET member_id = EXCLUDED.member_id,
                        platform = EXCLUDED.platform,
                        active = TRUE,
                        updated_at = NOW()
                    """,
                    (member_id, expo_push_token.strip(), platform),
                )
            conn.commit()


class InMemoryMemberRepository:
    """Repositório em memória para testes unitários sem PostgreSQL."""

    def __init__(self) -> None:
        self.members: Dict[str, Dict[str, Any]] = {}
        self.reset_tokens: Dict[str, Dict[str, Any]] = {}
        self.device_tokens: Dict[str, Dict[str, Any]] = {}

    def create_member(
        self,
        *,
        name: str,
        email: str,
        password_hash: str,
        birthdate: Optional[date] = None,
    ) -> Dict[str, Any]:
        clean_email = email.strip().lower()
        if any(m["email"] == clean_email for m in self.members.values()):
            raise DuplicateEmailError("E-mail já cadastrado.")
        now = datetime.now(timezone.utc)
        member_id = str(uuid.uuid4())
        row = {
            "member_id": member_id,
            "name": name.strip(),
            "email": clean_email,
            "password_hash": password_hash,
            "birthdate": birthdate,
            "region": "Asa Sul",
            "max_radius_km": 5.0,
            "interests": [],
            "sociability": "ambivertido",
            "conversation_style": "leves",
            "frequency": "semanal",
            "wheelchair_required": False,
            "noise_tolerance": "baixo",
            "large_text": False,
            "commitment_points": 100,
            "no_show_count": 0,
            "account_status": "ativo",
            "suspended_until": None,
            "created_at": now,
            "updated_at": now,
        }
        self.members[member_id] = row
        return dict(row)

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        clean_email = email.strip().lower()
        for row in self.members.values():
            if row["email"] == clean_email:
                return dict(row)
        return None

    def get_by_id(self, member_id: str) -> Optional[Dict[str, Any]]:
        row = self.members.get(str(member_id))
        return dict(row) if row else None

    def update_profile(self, member_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        row = self.members.get(str(member_id))
        if not row:
            return None
        for col, val in updates.items():
            if col in _UPDATABLE_PROFILE_COLUMNS and val is not None:
                row[col] = list(val) if col == "interests" else val
        row["updated_at"] = datetime.now(timezone.utc)
        return dict(row)

    def create_password_reset_token(
        self,
        member_id: str,
        token_hash: str,
        expires_minutes: int = 30,
    ) -> None:
        self.reset_tokens[token_hash] = {
            "member_id": str(member_id),
            "expires_at": datetime.now(timezone.utc) + timedelta(minutes=expires_minutes),
            "used_at": None,
        }

    def consume_password_reset_token(self, token_hash: str, new_password_hash: str) -> bool:
        entry = self.reset_tokens.get(token_hash)
        now = datetime.now(timezone.utc)
        if not entry or entry["used_at"] is not None or entry["expires_at"] <= now:
            return False
        member = self.members.get(entry["member_id"])
        if not member:
            return False
        member["password_hash"] = new_password_hash
        member["updated_at"] = now
        entry["used_at"] = now
        return True

    def upsert_device_token(self, member_id: str, expo_push_token: str, platform: str) -> None:
        self.device_tokens[expo_push_token.strip()] = {
            "member_id": str(member_id),
            "expo_push_token": expo_push_token.strip(),
            "platform": platform,
            "active": True,
        }


_default_repo = PostgresMemberRepository()


def get_member_repository() -> MemberRepository:
    return _default_repo
