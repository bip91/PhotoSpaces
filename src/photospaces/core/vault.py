"""What opens an account (a password given by a service to this application alone): kept by
the system's own keychain (GNOME, KDE, Windows, macOS), never written in a file of ours.
Without a keychain, only for the time the application runs. No Qt."""

from __future__ import annotations


class Vault:
    SERVICE = "PhotoSpaces"

    def __init__(self) -> None:
        self._here: dict[str, str] = {}

    def put(self, key: str, secret: str) -> bool:
        """Whether it will still be there at the next launch."""
        self._here[key] = secret
        return self._asked(lambda k: k.set_password(self.SERVICE, key, secret) or True, False)

    def get(self, key: str) -> str:
        """« » if it is not known. May wait for the person to unlock her keychain: in a worker thread."""
        return self._here.get(key) or self._asked(lambda k: k.get_password(self.SERVICE, key), None) or ""

    def forget(self, key: str) -> None:
        self._here.pop(key, None)
        self._asked(lambda k: k.delete_password(self.SERVICE, key), None)

    @staticmethod
    def _asked(ask, otherwise):
        import keyring  # Here: 50 ms, only for who has an account.
        try:
            return ask(keyring)
        except keyring.errors.KeyringError:
            return otherwise


__all__ = ["Vault"]
