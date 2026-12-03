"""Entrypoint Linux; credentials are provisioned via server environment."""
import os
import json
import secrets
import hashlib
import keyring
from keyring.backend import KeyringBackend
from keyring.errors import PasswordDeleteError
from pathlib import Path
from threading import RLock
from cryptography.fernet import Fernet

class ServerVault(KeyringBackend):
    priority = 1
    def __init__(self):
        self.lock = RLock()
        self.root = Path(os.environ["AIO_DATA_DIR"])
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.file = self.root / "vault.enc"
        self.cipher = Fernet(os.environ["AIO_VAULT_KEY"].encode())
    def read(self):
        return json.loads(self.cipher.decrypt(self.file.read_bytes())) if self.file.exists() else {}
    def write(self, data):
        tmp = self.file.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(self.cipher.encrypt(json.dumps(data).encode()))
        os.replace(tmp, self.file)
    def get_password(self, service, username):
        with self.lock:
            return self.read().get(service, {}).get(username)
    def set_password(self, service, username, password):
        with self.lock:
            data = self.read()
            data.setdefault(service, {})[username] = password
            self.write(data)
    def delete_password(self, service, username):
        with self.lock:
            data = self.read()
            try:
                del data[service][username]
            except KeyError:
                raise PasswordDeleteError()
            self.write(data)

vault = ServerVault()
keyring.set_keyring(vault)
if not vault.get_password("assistente-web:painel", "senha"):
    password = os.environ.pop("AIO_ADMIN_PASSWORD", "")
    if len(password) < 16:
        raise RuntimeError("Configure AIO_ADMIN_PASSWORD (minimo 16 caracteres).")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    vault.set_password("assistente-web:painel", "senha", json.dumps({"sal":salt.hex(),"hash":digest.hex()}))
else:
    os.environ.pop("AIO_ADMIN_PASSWORD", None)
os.environ.pop("AIO_VAULT_KEY", None)
from painel import app
from flask import request, jsonify, abort
app.config.update(SESSION_COOKIE_SECURE=True)
@app.before_request
def cloud_guard():
    if request.path == "/primeiro-acesso":
        abort(403)
    if request.path == "/api/claude-rh/login":
        return jsonify(erro="Autentique a conta RH separadamente no servidor."), 503
    if request.path.startswith("/compartilhado/"):
        abort(403)
    if request.path == "/api/mensagem":
        return jsonify(erro="Execucao Claude desativada nesta versao ate validar autenticacao e isolamento no servidor."), 503
    if request.path == "/api/transcrever":
        return jsonify(erro="Transcricao local indisponivel nesta versao."), 503
