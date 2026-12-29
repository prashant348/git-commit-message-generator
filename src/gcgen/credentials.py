import keyring


SERVICE_NAME = "cogen"
API_KEY_ACCOUNT = "groq-api-key"
MODEL_ACCOUNT = "model"


class CredentialStoreError(RuntimeError):
    exit_code = 3


def get_credential(account: str) -> str | None:
    try:
        return keyring.get_password(SERVICE_NAME, account)
    except keyring.errors.KeyringError as exc:
        raise CredentialStoreError(
            f"Could not access the operating system credential store: {exc}. "
            "Configure a system keyring or use GROQ_API_KEY/.env."
        ) from exc


def set_credential(account: str, value: str) -> None:
    try:
        keyring.set_password(SERVICE_NAME, account, value)
    except keyring.errors.KeyringError as exc:
        raise CredentialStoreError(
            f"Could not save to the operating system credential store: {exc}. "
            "No plaintext credential file was created."
        ) from exc


def remove_credential(account: str) -> bool:
    try:
        keyring.delete_password(SERVICE_NAME, account)
        return True
    except keyring.errors.PasswordDeleteError:
        return False
    except keyring.errors.KeyringError as exc:
        raise CredentialStoreError(f"Could not remove from the operating system credential store: {exc}") from exc
