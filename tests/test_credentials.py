from unittest.mock import Mock

import keyring

from gcgen import credentials


def test_credentials_use_os_keyring(monkeypatch):
    get_password = Mock(return_value="secret")
    set_password = Mock()
    delete_password = Mock()
    monkeypatch.setattr(keyring, "get_password", get_password)
    monkeypatch.setattr(keyring, "set_password", set_password)
    monkeypatch.setattr(keyring, "delete_password", delete_password)

    assert credentials.get_credential(credentials.API_KEY_ACCOUNT) == "secret"
    credentials.set_credential(credentials.API_KEY_ACCOUNT, "new-secret")
    assert credentials.remove_credential(credentials.API_KEY_ACCOUNT)
    get_password.assert_called_once_with(credentials.SERVICE_NAME, credentials.API_KEY_ACCOUNT)
    set_password.assert_called_once_with(credentials.SERVICE_NAME, credentials.API_KEY_ACCOUNT, "new-secret")
    delete_password.assert_called_once_with(credentials.SERVICE_NAME, credentials.API_KEY_ACCOUNT)


def test_remove_missing_credential_returns_false(monkeypatch):
    error = keyring.errors.PasswordDeleteError("not found")
    monkeypatch.setattr(keyring, "delete_password", Mock(side_effect=error))

    assert not credentials.remove_credential(credentials.API_KEY_ACCOUNT)
