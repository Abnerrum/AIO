import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cofre import CofreCriptografado, PasswordDeleteError


class CofreCriptografadoTest(unittest.TestCase):
    def test_persiste_credenciais_criptografadas_entre_instancias(self):
        with tempfile.TemporaryDirectory() as temporario:
            with patch.dict(os.environ, {"AIO_DATA_DIR": temporario}, clear=False):
                cofre = CofreCriptografado()
                cofre.set_password("painel", "senha", "segredo-de-teste")
                arquivo = Path(temporario) / "cofre.enc"

                self.assertNotIn(b"segredo-de-teste", arquivo.read_bytes())
                self.assertEqual(
                    CofreCriptografado().get_password("painel", "senha"),
                    "segredo-de-teste",
                )

    def test_excluir_credencial_inexistente_retorna_erro_tipado(self):
        with tempfile.TemporaryDirectory() as temporario:
            with patch.dict(os.environ, {"AIO_DATA_DIR": temporario}, clear=False):
                with self.assertRaises(PasswordDeleteError):
                    CofreCriptografado().delete_password("painel", "ausente")


if __name__ == "__main__":
    unittest.main()
