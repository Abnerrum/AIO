import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import dados_local


class DadosLocalTest(unittest.TestCase):
    def test_localiza_dados_no_appdata_do_usuario(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": "C:\\Users\\Pessoa\\AppData\\Local"}, clear=True):
            with patch.object(dados_local.sys, "platform", "win32"):
                self.assertEqual(
                    dados_local.diretorio_dados(),
                    "C:\\Users\\Pessoa\\AppData\\Local\\AssistenteNucleo\\AIO",
                )

    def test_copia_dados_legados_sem_apagar_origem_ou_sobrescrever_destino(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            aplicativo = raiz / "aplicativo"
            destino = raiz / "local" / "AIO"
            (aplicativo / "painel_dados" / "agentes").mkdir(parents=True)
            (aplicativo / "painel_dados" / "agentes" / "memoria.md").write_text(
                "procedimento anterior", encoding="utf-8"
            )
            (aplicativo / "anexos" / "2026-11-04").mkdir(parents=True)
            (aplicativo / "anexos" / "2026-11-04" / "nota.txt").write_text(
                "anexo", encoding="utf-8"
            )
            (aplicativo / "APRENDIZADO.md").write_text("aprendizado", encoding="utf-8")
            conexao = sqlite3.connect(aplicativo / "assistente.db")
            conexao.execute("CREATE TABLE teste (valor TEXT)")
            conexao.execute("INSERT INTO teste VALUES ('sqlite')")
            conexao.commit()
            conexao.close()

            dados_local.migrar_dados_legados(str(aplicativo), str(destino))

            memoria_local = destino / "painel_dados" / "agentes" / "memoria.md"
            self.assertEqual(memoria_local.read_text(encoding="utf-8"), "procedimento anterior")
            self.assertEqual(
                (destino / "anexos" / "2026-11-04" / "nota.txt").read_text(encoding="utf-8"),
                "anexo",
            )
            self.assertEqual((destino / "APRENDIZADO.md").read_text(encoding="utf-8"), "aprendizado")
            copia = sqlite3.connect(destino / "assistente.db")
            try:
                self.assertEqual(copia.execute("SELECT valor FROM teste").fetchone()[0], "sqlite")
            finally:
                copia.close()

            memoria_local.write_text("alteracao local", encoding="utf-8")
            (aplicativo / "painel_dados" / "agentes" / "novo.md").write_text(
                "nao ressuscitar depois da migracao", encoding="utf-8"
            )
            dados_local.migrar_dados_legados(str(aplicativo), str(destino))
            self.assertEqual(memoria_local.read_text(encoding="utf-8"), "alteracao local")
            self.assertFalse((destino / "painel_dados" / "agentes" / "novo.md").exists())
            self.assertTrue((aplicativo / "painel_dados" / "agentes" / "memoria.md").is_file())

    def test_recusa_armazenamento_dentro_da_pasta_do_aplicativo(self):
        with tempfile.TemporaryDirectory() as temporario:
            aplicativo = Path(temporario) / "aplicativo"
            destino = aplicativo / "painel_dados"
            aplicativo.mkdir()
            with self.assertRaises(ValueError):
                dados_local.migrar_dados_legados(str(aplicativo), str(destino))


if __name__ == "__main__":
    unittest.main()
