from __future__ import annotations

"""Secrets handling.

Default strategy:
- Prefer OS keyring (if available).
- Else fallback to a local file `.blockbus/secrets.env` (chmod 600 when possible).

Optional stronger fallback when keyring is absent:
- Encrypted vault file `.blockbus/secrets.vault.json` using `cryptography`.
  Enable by setting:
    - BLOCKBUS_SECRETS_STORE=vault
    - and BLOCKBUS_SECRET_PASSPHRASE=... (required)

Rationale: keep zero-friction defaults, but allow a "strong" store on servers.
"""

from pathlib import Path
from typing import Optional, Dict
import os
import json
import base64


def _store_pref() -> str:
    return os.environ.get("BLOCKBUS_SECRETS_STORE", "").strip().lower()  # keyring|vault|envfile|""


def _try_keyring_set(key: str, value: str) -> bool:
    try:
        import keyring  # type: ignore
        keyring.set_password("blockbus", key, value)
        return True
    except Exception:
        return False


def _try_keyring_get(key: str) -> Optional[str]:
    try:
        import keyring  # type: ignore
        return keyring.get_password("blockbus", key)
    except Exception:
        return None


def _envfile_path(project_root: Path) -> Path:
    sec_dir = project_root / ".blockbus"
    sec_dir.mkdir(exist_ok=True)
    return sec_dir / "secrets.env"


def _read_envfile(path: Path) -> Dict[str, str]:
    if not path.exists():
        return {}
    out: Dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _write_envfile(path: Path, data: Dict[str, str]) -> None:
    content = "\n".join([f"{k}={v}" for k, v in data.items()]) + "\n"
    path.write_text(content, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


def _vault_path(project_root: Path) -> Path:
    sec_dir = project_root / ".blockbus"
    sec_dir.mkdir(exist_ok=True)
    return sec_dir / "secrets.vault.json"


def _vault_available() -> bool:
    try:
        import cryptography  # noqa: F401
        return True
    except Exception:
        return False


def _vault_get_passphrase() -> str:
    pw = os.environ.get("BLOCKBUS_SECRET_PASSPHRASE", "")
    if not pw:
        raise RuntimeError("Missing BLOCKBUS_SECRET_PASSPHRASE for vault store")
    return pw


def _vault_derive_key(passphrase: str, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes

    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=200_000,
    )
    return base64.urlsafe_b64encode(kdf.derive(passphrase.encode("utf-8")))


def _vault_load_all(path: Path) -> Dict[str, str]:
    from cryptography.fernet import Fernet

    if not path.exists():
        return {}
    blob = json.loads(path.read_text(encoding="utf-8"))
    salt = base64.b64decode(blob["salt"])
    token = blob["token"].encode("utf-8")
    key = _vault_derive_key(_vault_get_passphrase(), salt)
    f = Fernet(key)
    plain = f.decrypt(token)
    data = json.loads(plain.decode("utf-8"))
    return {str(k): str(v) for k, v in (data or {}).items()}


def _vault_save_all(path: Path, data: Dict[str, str]) -> None:
    from cryptography.fernet import Fernet

    salt = os.urandom(16)
    key = _vault_derive_key(_vault_get_passphrase(), salt)
    f = Fernet(key)
    token = f.encrypt(json.dumps(data).encode("utf-8")).decode("utf-8")
    blob = {"salt": base64.b64encode(salt).decode("utf-8"), "token": token}
    path.write_text(json.dumps(blob, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


def set_secret(project_root: Path, key: str, value: str) -> str:
    """Store a secret and return the backend used: keyring|vault|envfile."""
    pref = _store_pref()

    # Keyring
    if pref in ("", "keyring"):
        if _try_keyring_set(key, value):
            return "keyring"
        if pref == "keyring":
            raise RuntimeError("Keyring requested but not available")

    # Vault
    if pref in ("vault", "encrypted") or os.environ.get("BLOCKBUS_SECRET_PASSPHRASE"):
        if not _vault_available():
            if pref in ("vault", "encrypted"):
                raise RuntimeError("Vault requested but cryptography is not installed")
        else:
            vp = _vault_path(project_root)
            data = _vault_load_all(vp)
            data[key] = value
            _vault_save_all(vp, data)
            return "vault"

    # Env file fallback
    sec_file = _envfile_path(project_root)
    existing = _read_envfile(sec_file)
    existing[key] = value
    _write_envfile(sec_file, existing)
    return "envfile"


def load_secrets(project_root: Path) -> None:
    """Load secrets into environment variables (best-effort)."""
    # 1) vault file (if passphrase set)
    if os.environ.get("BLOCKBUS_SECRET_PASSPHRASE") and _vault_available():
        try:
            data = _vault_load_all(_vault_path(project_root))
            for k, v in data.items():
                os.environ.setdefault(k, v)
        except Exception:
            pass

    # 2) env file
    sec_file = _envfile_path(project_root)
    if sec_file.exists():
        for k, v in _read_envfile(sec_file).items():
            os.environ.setdefault(k, v)
