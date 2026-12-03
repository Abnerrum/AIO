"""Cofre criptografado para servidores sem keyring do sistema."""

import json
import os
import secrets
import sys
import tempfile
import threading
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class PasswordDeleteError(Exception):
    pass


class CofreCriptografado:
    def __init__(self):
        raiz = Path(os.environ.get(
            "AIO_DATA_DIR",
            os.path.join(
                os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")),
                "aio",
            ),
        ))
        self._arquivo = raiz / "cofre.enc"
        self._chave = Path(os.environ.get("AIO_CREDENTIAL_KEY_FILE", raiz / ".chave-cofre"))
        self._trava = threading.RLock()

    def _criptografia(self) -> Fernet:
        self._chave.parent.mkdir(parents=True, exist_ok=True)
        try:
            descritor = os.open(
                str(self._chave), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
            )
        except FileExistsError:
            chave = self._chave.read_bytes()
        else:
            chave = Fernet.generate_key()
            with os.fdopen(descritor, "wb") as arquivo:
                arquivo.write(chave)
                arquivo.flush()
                os.fsync(arquivo.fileno())
        if os.name != "nt":
            os.chmod(self._chave, 0o600)
            os.chmod(self._chave.parent, 0o700)
        try:
            return Fernet(chave)
        except (TypeError, ValueError) as exc:
            raise RuntimeError("A chave do cofre criptografado está inválida.") from exc

    def _ler(self, criptografia: Fernet) -> dict:
        if not self._arquivo.exists():
            return {}
        try:
            return json.loads(criptografia.decrypt(self._arquivo.read_bytes()))
        except (InvalidToken, json.JSONDecodeError) as exc:
            raise RuntimeError("Não foi possível descriptografar o cofre do AIO.") from exc

    def _gravar(self, criptografia: Fernet, dados: dict) -> None:
        self._arquivo.parent.mkdir(parents=True, exist_ok=True)
        conteudo = criptografia.encrypt(
            json.dumps(dados, ensure_ascii=False).encode("utf-8")
        )
        descritor, temporario = tempfile.mkstemp(
            prefix=".cofre-", suffix=".tmp", dir=str(self._arquivo.parent)
        )
        try:
            if os.name != "nt":
                os.chmod(temporario, 0o600)
            with os.fdopen(descritor, "wb") as arquivo:
                arquivo.write(conteudo)
                arquivo.flush()
                os.fsync(arquivo.fileno())
            os.replace(temporario, self._arquivo)
            if os.name != "nt":
                os.chmod(self._arquivo, 0o600)
        finally:
            if os.path.exists(temporario):
                os.remove(temporario)

    def get_password(self, servico: str, usuario: str) -> str | None:
        with self._trava:
            criptografia = self._criptografia()
            return self._ler(criptografia).get(servico, {}).get(usuario)

    def set_password(self, servico: str, usuario: str, senha: str) -> None:
        with self._trava:
            criptografia = self._criptografia()
            dados = self._ler(criptografia)
            dados.setdefault(servico, {})[usuario] = senha
            self._gravar(criptografia, dados)

    def delete_password(self, servico: str, usuario: str) -> None:
        with self._trava:
            criptografia = self._criptografia()
            dados = self._ler(criptografia)
            contas = dados.get(servico, {})
            if usuario not in contas:
                raise PasswordDeleteError("Credencial não encontrada.")
            del contas[usuario]
            if not contas:
                dados.pop(servico, None)
            self._gravar(criptografia, dados)


class _Erros:
    PasswordDeleteError = PasswordDeleteError


if sys.platform == "win32":
    import keyring as keyring
else:
    keyring = CofreCriptografado()
    keyring.errors = _Erros
