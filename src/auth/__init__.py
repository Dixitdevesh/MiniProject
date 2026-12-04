"""Secure local account registration and login helpers."""

from __future__ import annotations

import hashlib
import secrets
from pathlib import Path
from typing import Any, Dict, Optional, Union

import bcrypt

from src.config import DATABASE_PATH
from src.database import connect_database, initialize_database


def _hash_password(password: str) -> str:
    """Hash a password with bcrypt and a per-password generated salt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, stored_hash: str) -> bool:
    """Verify bcrypt hashes and legacy PBKDF2 hashes during migration."""
    if stored_hash.startswith("$2"):
        try:
            return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
        except (TypeError, ValueError):
            return False

    try:
        algorithm, rounds, salt, expected = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(rounds)
        ).hex()
        return secrets.compare_digest(digest, expected)
    except (TypeError, ValueError):
        return False


def register_user(
    name: str,
    email: str,
    password: str,
    db_path: Union[str, Path] = DATABASE_PATH,
) -> Dict[str, Any]:
    """Register a local user and return a safe user dictionary."""
    name = name.strip()
    email = email.strip().lower()
    if len(name) < 2:
        raise ValueError("Name must contain at least 2 characters.")
    if "@" not in email or "." not in email:
        raise ValueError("Enter a valid email address.")
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    initialize_database(db_path)
    connection = connect_database(db_path)
    try:
        existing = connection.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            raise ValueError("An account with this email already exists.")
        cursor = connection.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, _hash_password(password)),
        )
        connection.commit()
        return {"id": int(cursor.lastrowid), "name": name, "email": email}
    finally:
        connection.close()


def authenticate_user(
    email: str,
    password: str,
    db_path: Union[str, Path] = DATABASE_PATH,
) -> Optional[Dict[str, Any]]:
    """Authenticate a user by email and password."""
    initialize_database(db_path)
    connection = connect_database(db_path)
    try:
        row = connection.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
        if not row or not row["password_hash"]:
            return None

        stored_hash = str(row["password_hash"])
        if not _verify_password(password, stored_hash):
            return None

        # Upgrade legacy PBKDF2 password records to bcrypt after a valid login.
        if not stored_hash.startswith("$2"):
            connection.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (_hash_password(password), int(row["id"])),
            )
            connection.commit()

        return {"id": int(row["id"]), "name": row["name"], "email": row["email"]}
    finally:
        connection.close()
