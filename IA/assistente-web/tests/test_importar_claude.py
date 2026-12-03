import json
import sys
import tempfile
import types
import unittest
import zipfile
from email.message import Message
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

keyring_falso = types.ModuleType("keyring")
keyring_falso.get_password = lambda servico, usuario: None
keyring_falso.set_password = lambda servico, usuario, valor: None
with patch.dict(sys.modules, {"keyring": keyring_falso}):
    import painel
    import importar_claude


class ImportarClaudeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.pasta = Path(self.temp.name)
        patcher = patch.object(painel, "AGENTES_DIR", str(self.pasta / "agentes"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.export = self.pasta / "export.zip"
        with zipfile.ZipFile(self.export, "w") as pacote:
            pacote.writestr("projects.json", json.dumps([{
                "uuid": "p1", "name": "CONTROLADORIA", "description": "Fechamento mensal",
                "prompt_template": "Responda com tabelas.",
                "docs": [{"filename": "plano de contas.csv", "content": "conta;nome"}],
            }]))
            pacote.writestr("conversations.json", json.dumps([
                {"uuid": "c1", "name": "ATUALIZAÇÃO DRE 2026", "created_at": "2026-10-01T12:00:00Z",
                 "project": {"uuid": "p1"},
                 "chat_messages": [
                     {"sender": "human", "text": "Atualize a DRE", "created_at": "2026-10-01T12:00:00Z",
                      "attachments": [{"file_name": "dre.txt", "extracted_content": "Receita 100"}]},
                     {"sender": "assistant", "text": "", "created_at": "2026-10-01T12:01:00Z",
                      "content": [{"type": "text", "text": "DRE atualizada."}]},
                 ]},
                {"uuid": "c2", "name": "PROCESSOS CIVIL", "created_at": "2026-10-02T12:00:00Z",
                 "chat_messages": [{"sender": "human", "text": "Liste os processos"}]},
                {"uuid": "c3", "name": "vazia", "chat_messages": []},
            ]))

    def test_importa_projetos_como_pastas_e_conversas_sem_duplicar(self):
        resumo = importar_claude.importar(str(self.export))
        self.assertEqual({k: resumo[k] for k in ("pastas", "documentos", "conversas", "puladas", "vazias")},
                         {"pastas": 1, "documentos": 2, "conversas": 2, "puladas": 1, "vazias": 1})

        pasta = painel.listar_pastas("claude-ia")[0]
        self.assertEqual((pasta["nome"], pasta["conversas"], pasta["arquivos"]), ("CONTROLADORIA", 1, 2))
        conteudo = painel.conteudo_pasta("claude-ia", pasta["id"])
        self.assertEqual(conteudo["conversas"][0]["titulo"], "ATUALIZAÇÃO DRE 2026")
        self.assertEqual({a["nome"] for a in conteudo["arquivos"]},
                         {"INSTRUCOES_DO_PROJETO.md", "plano_de_contas.csv"})
        arquivo = Path(painel._dir_conversas("claude-ia", pasta["id"])) / conteudo["conversas"][0]["nome"]
        mensagens = json.loads(arquivo.read_text(encoding="utf-8"))["mensagens"]
        self.assertIn("Receita 100", mensagens[0]["texto"])
        self.assertEqual((mensagens[1]["papel"], mensagens[1]["texto"]), ("claude", "DRE atualizada."))
        soltas = painel.conteudo_pasta("claude-ia", "historico")["conversas"]
        self.assertEqual([c["titulo"] for c in soltas], ["PROCESSOS CIVIL"])

        segunda = importar_claude.importar(str(self.export))
        self.assertEqual((segunda["pastas"], segunda["documentos"], segunda["conversas"]), (0, 0, 0))
        self.assertEqual(len(painel.listar_pastas("claude-ia")), 1)

    def test_importa_zip_de_memorias_markdown_em_pastas_e_departamentos(self):
        exportacao = self.pasta / "claude-memory.zip"
        with zipfile.ZipFile(exportacao, "w") as pacote:
            pacote.writestr(
                "claude-memory-2026-11-05/projects/CONTROLADORIA/areas/fechamento.md",
                "# Fechamento\nProcedimento de teste.",
            )
            pacote.writestr(
                "claude-memory-2026-11-05/projects/JURIDICO/overview.md",
                "# Juridico\nMemoria de teste.",
            )
            pacote.writestr(
                "claude-memory-2026-11-05/areas/politica.md",
                "# Politica geral\nConteudo de teste.",
            )
            pacote.writestr(
                "claude-memory-2026-11-05/profile.md",
                "# Perfil\nPreferencias de teste.",
            )
            pacote.writestr(
                "claude-memory-2026-11-05/people/contato.md",
                "# Contato\nInformacao de teste.",
            )

        resumo = importar_claude.importar(
            str(exportacao), "claude-ia", importar_claude.MAPA_DEPARTAMENTOS
        )
        self.assertEqual(
            {chave: resumo[chave] for chave in ("pastas", "documentos", "conversas")},
            {"pastas": 3, "documentos": 5, "conversas": 0},
        )
        pasta_financeira = painel.listar_pastas("financeiro")[0]
        self.assertEqual(pasta_financeira["nome"], "CONTROLADORIA")
        conteudo_financeiro = painel.conteudo_pasta("financeiro", pasta_financeira["id"])
        self.assertEqual(
            [arquivo["nome"] for arquivo in conteudo_financeiro["arquivos"]],
            ["areas__fechamento.md"],
        )
        pasta_administrativa = painel.listar_pastas("administrativo")[0]
        self.assertEqual(pasta_administrativa["nome"], "JURIDICO")
        self.assertEqual(pasta_administrativa["arquivos"], 1)
        geral = next(
            pasta for pasta in painel.listar_pastas("claude-ia")
            if pasta["nome"] == "Claude - Memórias Gerais"
        )
        self.assertEqual(geral["arquivos"], 3)

        repeticao = importar_claude.importar(
            str(exportacao), "claude-ia", importar_claude.MAPA_DEPARTAMENTOS
        )
        self.assertEqual(
            {chave: repeticao[chave] for chave in ("pastas", "documentos", "conversas")},
            {"pastas": 0, "documentos": 0, "conversas": 0},
        )

    def test_recusa_zip_sem_formato_reconhecido_em_vez_de_informar_zero(self):
        exportacao = self.pasta / "sem-dados.zip"
        with zipfile.ZipFile(exportacao, "w") as pacote:
            pacote.writestr("outro-arquivo.txt", "sem export Claude")
        with self.assertRaisesRegex(ValueError, "nao contem projetos, conversas ou arquivos de memoria"):
            importar_claude.importar(str(exportacao))

    def test_mapa_manda_projeto_e_suas_conversas_para_o_departamento(self):
        importar_claude.importar(str(self.export), "claude-ia", importar_claude.MAPA_DEPARTAMENTOS)

        pasta = painel.listar_pastas("financeiro")[0]
        self.assertEqual((pasta["nome"], pasta["conversas"], pasta["arquivos"]), ("CONTROLADORIA", 1, 2))
        self.assertEqual(painel.listar_pastas("claude-ia"), [])
        soltas = painel.conteudo_pasta("claude-ia", "historico")["conversas"]
        self.assertEqual([c["titulo"] for c in soltas], ["PROCESSOS CIVIL"])

        segunda = importar_claude.importar(str(self.export), "claude-ia", importar_claude.MAPA_DEPARTAMENTOS)
        self.assertEqual((segunda["pastas"], segunda["conversas"]), (0, 0))

    def test_le_um_arquivo_por_projeto_e_ignora_projeto_de_exemplo(self):
        projetos_zip = self.pasta / "projects-000.zip"
        with zipfile.ZipFile(projetos_zip, "w") as pacote:
            pacote.writestr("projects/p1.json", json.dumps({
                "uuid": "p1", "name": "CONTRATOS", "is_starter_project": False,
                "docs": [{"filename": "modelo.md", "content": "Clausulas"}],
            }))
            pacote.writestr("projects/p2.json", json.dumps({
                "uuid": "p2", "name": "How to use Claude", "is_starter_project": True, "docs": [],
            }))
        resumo = importar_claude.importar([str(projetos_zip)])
        self.assertEqual((resumo["pastas"], resumo["documentos"]), (1, 1))
        self.assertEqual([p["nome"] for p in painel.listar_pastas("claude-ia")], ["CONTRATOS"])

    def test_chave_do_projeto_ignora_acento_e_caixa(self):
        self.assertEqual(importar_claude._chave_projeto(" Conciliação  financeiro "), "CONCILIACAO FINANCEIRO")

    def test_api_importa_exportacao_para_pastas_e_departamentos(self):
        cliente = painel.app.test_client()
        with cliente.session_transaction() as sessao:
            sessao["ok"] = True
        with patch.dict(sys.modules, {"painel": painel, "importar_claude": importar_claude}):
            resposta = cliente.post(
                "/api/importar-claude",
                data={"arquivo": (BytesIO(self.export.read_bytes()), "data-export.zip")},
                headers={"X-Painel": "1"},
            )

        self.assertEqual(resposta.status_code, 200)
        resumo = resposta.json["resumo"]
        self.assertEqual((resumo["pastas"], resumo["documentos"], resumo["conversas"]), (1, 2, 2))
        self.assertEqual(painel.listar_pastas("financeiro")[0]["nome"], "CONTROLADORIA")
        self.assertEqual(
            [c["titulo"] for c in painel.conteudo_pasta("claude-ia", "historico")["conversas"]],
            ["PROCESSOS CIVIL"],
        )

    def test_api_importa_partes_zip_selecionadas_juntas(self):
        projetos_zip = BytesIO()
        with zipfile.ZipFile(projetos_zip, "w") as pacote:
            pacote.writestr("projects.json", json.dumps([{
                "uuid": "p1", "name": "CONTROLADORIA",
                "docs": [{"filename": "procedimento.txt", "content": "Conferir saldos"}],
            }]))
        conversas_zip = BytesIO()
        with zipfile.ZipFile(conversas_zip, "w") as pacote:
            pacote.writestr("conversations.json", json.dumps([{
                "uuid": "c1", "name": "CONVERSA POR ZIP", "project": {"uuid": "p1"},
                "chat_messages": [{"sender": "human", "text": "Importada da parte"}],
            }]))

        cliente = painel.app.test_client()
        with cliente.session_transaction() as sessao:
            sessao["ok"] = True
        with patch.dict(sys.modules, {"painel": painel, "importar_claude": importar_claude}):
            resposta = cliente.post(
                "/api/importar-claude",
                data={"arquivo": [
                    (BytesIO(projetos_zip.getvalue()), "projects-000.zip"),
                    (BytesIO(conversas_zip.getvalue()), "conversations-000.zip"),
                ]},
                headers={"X-Painel": "1"},
            )

        self.assertEqual(resposta.status_code, 200, resposta.get_data(as_text=True))
        pasta = painel.listar_pastas("financeiro")[0]
        self.assertEqual(pasta["nome"], "CONTROLADORIA")
        self.assertEqual(pasta["conversas"], 1)

    def test_api_recusa_manifesto_sem_tentar_consumir_links(self):
        cliente = painel.app.test_client()
        with cliente.session_transaction() as sessao:
            sessao["ok"] = True
        with patch.dict(sys.modules, {"painel": painel, "importar_claude": importar_claude}):
            resposta = cliente.post(
                "/api/importar-claude",
                data={"arquivo": (BytesIO(self.export.read_bytes()), "manifest.json")},
                headers={"X-Painel": "1"},
            )

        self.assertEqual(resposta.status_code, 400)
        self.assertIn("AIO nao acessa os links automaticamente", resposta.json["erro"])

    def test_manifesto_recusa_links_fora_do_claude_sem_tentar_baixar(self):
        manifesto = {
            "version": "1.0",
            "total_files": 1,
            "data_files": [{
                "filename": "conversations-000.zip",
                "export_url": "https://example.com/export/nao-seguro.zip",
            }],
        }
        caminho = self.pasta / "manifest.json"
        caminho.write_text(json.dumps(manifesto), encoding="utf-8")
        with patch.object(importar_claude.urllib.request, "build_opener") as construir:
            with self.assertRaisesRegex(ValueError, "link ou nome de arquivo invalido"):
                importar_claude._baixar_manifesto(str(caminho), str(self.pasta))
        construir.assert_not_called()

    def test_manifesto_explica_quando_claude_responde_html_em_vez_do_zip(self):
        manifesto = {
            "version": "1.0",
            "total_files": 1,
            "data_files": [{
                "filename": "light_metadata-000.zip",
                "export_url": (
                    "https://claude.ai/export/7174da56-e1a6-405f-819f-449fadbe949e/"
                    "download/00000000000000000000000000000001"
                ),
            }],
        }
        caminho = self.pasta / "manifest-html.json"
        caminho.write_text(json.dumps(manifesto), encoding="utf-8")

        class RespostaHtml(BytesIO):
            headers = Message()
            headers["Content-Type"] = "text/html; charset=utf-8"

        class OpenerHtml:
            def open(self, _requisicao, timeout):
                self.timeout = timeout
                return RespostaHtml(b"<html>Sign in</html>")

        opener = OpenerHtml()
        with patch.object(importar_claude.urllib.request, "build_opener", return_value=opener):
            with self.assertRaisesRegex(ValueError, "Confirme que esta conectado ao claude.ai"):
                importar_claude._baixar_manifesto(str(caminho), str(self.pasta))

    def test_le_conversas_e_projetos_separados_em_partes_zip(self):
        projetos = self.pasta / "projetos.zip"
        conversas = self.pasta / "conversas.zip"
        with zipfile.ZipFile(projetos, "w") as pacote:
            pacote.writestr("projects.json", json.dumps([{"uuid": "p2", "name": "NOVO"}]))
        with zipfile.ZipFile(conversas, "w") as pacote:
            pacote.writestr("conversations.json", json.dumps([{"uuid": "c2", "name": "Teste"}]))

        lidas_conversas, lidos_projetos = importar_claude._ler_export(
            [str(conversas), str(projetos)]
        )
        self.assertEqual([item["uuid"] for item in lidas_conversas], ["c2"])
        self.assertEqual([item["uuid"] for item in lidos_projetos], ["p2"])

    def test_api_recusa_arquivo_que_nao_e_exportacao_zip(self):
        cliente = painel.app.test_client()
        with cliente.session_transaction() as sessao:
            sessao["ok"] = True

        resposta = cliente.post(
            "/api/importar-claude",
            data={"arquivo": (BytesIO(b"nao e um zip"), "arquivo.zip")},
            headers={"X-Painel": "1"},
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("ZIP valido", resposta.json["erro"])

        with cliente.session_transaction() as sessao:
            sessao["perfil"] = "rh"
        resposta = cliente.post(
            "/api/importar-claude",
            data={"arquivo": (BytesIO(self.export.read_bytes()), "data-export.zip")},
            headers={"X-Painel": "1"},
        )
        self.assertEqual(resposta.status_code, 403)


if __name__ == "__main__":
    unittest.main()
