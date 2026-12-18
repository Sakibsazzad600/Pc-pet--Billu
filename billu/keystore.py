"""API keys live in Windows Credential Manager (via keyring), never in a file."""
import keyring

SERVICE = "Billu"
GEMINI = "gemini_api_key"
PICOVOICE = "picovoice_access_key"


def get(name: str) -> str | None:
    try:
        return keyring.get_password(SERVICE, name) or None
    except Exception:
        return None


def save(name: str, value: str) -> None:
    keyring.set_password(SERVICE, name, value.strip())


def delete(name: str) -> None:
    try:
        keyring.delete_password(SERVICE, name)
    except Exception:
        pass
