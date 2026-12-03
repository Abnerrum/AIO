import asyncio
import json
import os
import sys
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

cofre = {}
keyring_falso = types.ModuleType("keyring")
keyring_falso.get_password = lambda servico, usuario: cofre.get((servico, usuario))
keyring_falso.set_password = lambda servico, usuario, valor: cofre.__setitem__((servico, usuario), valor)
with patch.dict(sys.modules, {"keyring": keyring_falso}):
    import painel


class AgentesDepartamentoTest(unittest.TestCase):
    def setUp(self):
        cofre.clear()
        self.temp = tempfile.TemporaryDirectory()
        self.pasta = Path(self.temp.name)
        legado = self.pasta / "APRENDIZADO.md"
        legado.write_text(
            "# Aprendizado\n\n"
            "## Usuario\n- Prefere respostas curtas.\n\n"
            "## Como trabalhar\n- Confirmar antes de executar.\n\n"
            "## Fatura Clara\n- Conferir contas no Conta Azul.\n\n"
            "## Cobli\n- Consultar veiculos da frota.\n\n"
            "## COS (mapa do menu)\n- Abrir ordem de servico.\n",
            encoding="utf-8",
        )
        self.conversa_legada = self.pasta / "conversa.json"
        patches = (
            patch.object(painel, "DADOS", str(self.pasta)),
            patch.object(painel, "ANEXOS", str(self.pasta / "anexos")),
            patch.object(painel, "RELATORIOS", str(self.pasta / "relatorios")),
            patch.object(painel, "AGENTES_DIR", str(self.pasta / "agentes")),
            patch.object(painel, "CONVERSA", str(self.conversa_legada)),
            patch.object(painel, "CONHECIMENTO", str(legado)),
            patch.object(painel, "USO_CLAUDE", str(self.pasta / "uso.json")),
            patch.object(painel, "LIMITE_DIARIO", 150),
            patch.dict(painel.atuais, {}, clear=True),
        )
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        self.addCleanup(self.temp.cleanup)

    def cliente(self):
        cliente = painel.app.test_client()
        with cliente.session_transaction() as sessao:
            sessao["ok"] = True
        return cliente

    def test_disponibiliza_os_cinco_departamentos(self):
        resposta = self.cliente().get("/api/agentes")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json["perfil"], "admin")
        self.assertEqual(
            [agente["id"] for agente in resposta.json["agentes"]],
            ["rh", "frotas", "financeiro", "operacional", "administrativo", "claude-ia"],
        )

    def test_mini_agentes_templates_personalizados_e_isolamento(self):
        cliente = self.cliente()
        resposta = cliente.get("/api/mini-agentes?agente=financeiro")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(len(resposta.json["mini_agentes"]), 3)
        self.assertEqual(resposta.json["modelo"], "haiku")
        self.assertEqual(resposta.json["turnos_maximos"], 4)

        payload = {
            "nome": "Conferir notas",
            "descricao": "Conferir notas fiscais e identificar campos ausentes.",
            "prompt": "Confira somente as notas fornecidas e liste dados divergentes.",
        }
        criado = cliente.post(
            "/api/mini-agentes?agente=financeiro",
            json=payload,
            headers={"X-Painel": "1"},
        )
        self.assertEqual(criado.status_code, 200)
        mini = criado.json["mini_agentes"][0]
        self.assertEqual(mini["id"], "conferir-notas")
        self.assertEqual(criado.json["personalizados"], 1)

        editado = cliente.post(
            "/api/mini-agentes?agente=financeiro",
            json={**payload, "id": mini["id"], "nome": "Revisar notas"},
            headers={"X-Painel": "1"},
        )
        self.assertEqual(editado.status_code, 200)
        self.assertEqual(editado.json["mini_agentes"][0]["id"], mini["id"])
        self.assertEqual(editado.json["mini_agentes"][0]["nome"], "Revisar notas")

        duplicado = cliente.post(
            "/api/mini-agentes?agente=financeiro",
            json={**payload, "id": None, "nome": "Revisor de documentos"},
            headers={"X-Painel": "1"},
        )
        self.assertEqual(duplicado.status_code, 400)

        removido = cliente.delete(
            "/api/mini-agentes?agente=financeiro",
            json={"id": mini["id"]},
            headers={"X-Painel": "1"},
        )
        self.assertEqual(removido.status_code, 200)
        self.assertEqual(removido.json["personalizados"], 0)
        self.assertEqual(
            cliente.get("/api/mini-agentes?agente=financeiro").json["personalizados"],
            0,
        )

        rh = self.cliente()
        with rh.session_transaction() as sessao:
            sessao["perfil"] = "rh"
        self.assertEqual(rh.get("/api/mini-agentes?agente=financeiro").status_code, 403)

    def test_modelo_economico_apenas_para_tarefas_simples(self):
        self.assertEqual(
            painel._selecionar_modelo_mensagem("Explique essa frase", False),
            "haiku",
        )
        self.assertEqual(
            painel._selecionar_modelo_mensagem("Explique essa frase", True),
            "sonnet",
        )
        self.assertEqual(
            painel._selecionar_modelo_mensagem("Pode seguir", False, "Gerar relatorio mensal"),
            "sonnet",
        )
        self.assertEqual(
            painel._selecionar_modelo_mensagem("Abrir o site e emitir nota", False),
            "sonnet",
        )

    def test_login_rh_tem_acesso_exclusivo_ao_departamento(self):
        administrador = self.cliente()
        acesso_inicial = administrador.get("/api/acesso-rh")
        self.assertEqual(acesso_inicial.status_code, 200)
        self.assertFalse(acesso_inicial.json["configurado"])
        configuracao = administrador.post(
            "/api/acesso-rh",
            json={"usuario": "Equipe-Área", "senha": "senha-segura-123",
                  "repetir": "senha-segura-123"},
            headers={"X-Painel": "1"},
        )
        self.assertEqual(configuracao.status_code, 200)
        self.assertNotIn("senha-segura-123", configuracao.get_data(as_text=True))
        self.assertNotIn("senha-segura-123", cofre[(painel.COFRE_RH, "conta")])

        rh = painel.app.test_client()
        login = rh.post(
            "/login-rh",
            data={"usuario": "equipe-área", "senha": "senha-segura-123"},
        )
        self.assertEqual(login.status_code, 302)

        agentes = rh.get("/api/agentes")
        self.assertEqual(agentes.status_code, 200)
        self.assertEqual(agentes.json["perfil"], "rh")
        self.assertEqual([agente["id"] for agente in agentes.json["agentes"]], ["rh"])
        self.assertEqual(rh.get("/api/conversa").json["agente"], "rh")
        negado = rh.get("/api/conversa?agente=financeiro")
        self.assertEqual(negado.status_code, 403)
        self.assertIn("somente o departamento de RH", negado.json["erro"])
        self.assertEqual(rh.get("/api/conhecimentos?agente=operacional").status_code, 403)
        self.assertEqual(
            rh.post(
                "/api/mensagem",
                data={"agente": "frotas", "texto": "Consultar frota"},
                headers={"X-Painel": "1"},
            ).status_code,
            403,
        )
        self.assertEqual(rh.get("/api/acesso-rh").status_code, 403)
        self.assertEqual(rh.get("/api/claude-rh").status_code, 403)
        self.assertEqual(
            rh.post("/api/claude-rh/login", headers={"X-Painel": "1"}).status_code,
            403,
        )
        self.assertEqual(rh.get("/api/limite").status_code, 403)

    def test_mensagem_de_rh_exige_a_conta_claude_correta(self):
        with patch.object(painel, "_status_claude_rh", return_value={
            "instalado": True,
            "conectado": False,
            "email_esperado": painel.CLAUDE_RH_EMAIL,
        }):
            resposta = self.cliente().post(
                "/api/mensagem",
                data={"agente": "rh", "texto": "Olá"},
                headers={"X-Painel": "1"},
            )

        self.assertEqual(resposta.status_code, 503)
        self.assertIn(painel.CLAUDE_RH_EMAIL, resposta.json["erro"])

    def test_login_rh_recusa_senha_incorreta(self):
        painel.definir_acesso_rh("equipe-rh", "senha-segura-123")
        resposta = self.cliente().post(
            "/login-rh",
            data={"usuario": "equipe-rh", "senha": "senha-incorreta"},
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("Login ou senha incorretos", resposta.get_data(as_text=True))

    def test_conta_claude_rh_usa_configuracao_de_autenticacao_separada(self):
        saida = json.dumps({
            "loggedIn": True,
            "email": painel.CLAUDE_RH_EMAIL,
        })
        resultado = subprocess.CompletedProcess(
            args=["claude", "auth", "status", "--json"],
            returncode=0,
            stdout=saida,
            stderr="",
        )
        with (
            patch.dict(os.environ, {
                "ANTHROPIC_API_KEY": "nao-usar",
                "CLAUDE_CODE_OAUTH_TOKEN": "nao-usar",
            }),
            patch.object(painel, "_caminho_claude", return_value="claude"),
            patch.object(painel.subprocess, "run", return_value=resultado) as executar,
        ):
            status = painel._status_claude_rh()

        self.assertTrue(status["conectado"])
        self.assertEqual(status["email_esperado"], painel.CLAUDE_RH_EMAIL)
        self.assertEqual(
            executar.call_args.kwargs["env"]["CLAUDE_CONFIG_DIR"],
            painel.CLAUDE_RH_CONFIG,
        )
        self.assertNotIn("ANTHROPIC_API_KEY", executar.call_args.kwargs["env"])

    def test_conta_claude_rh_recusa_outra_conta(self):
        resultado = subprocess.CompletedProcess(
            args=["claude", "auth", "status", "--json"],
            returncode=0,
            stdout=json.dumps({"loggedIn": True, "email": "outra-conta@example.com"}),
            stderr="",
        )
        with (
            patch.object(painel, "_caminho_claude", return_value="claude"),
            patch.object(painel.subprocess, "run", return_value=resultado),
        ):
            status = painel._status_claude_rh()

        self.assertFalse(status["conectado"])
        self.assertEqual(status["email_conectado"], "outra-conta@example.com")

    def test_login_oficial_claude_do_rh_abre_configuracao_separada(self):
        class ProcessoFalso:
            def poll(self):
                return None

        painel._login_claude_rh = None
        with (
            patch.object(painel, "_caminho_claude", return_value="claude.exe"),
            patch.object(painel.os, "makedirs"),
            patch.object(painel.subprocess, "Popen", return_value=ProcessoFalso()) as iniciar,
        ):
            self.assertTrue(painel._iniciar_login_claude_rh())

        argumentos, opcoes = iniciar.call_args
        self.assertEqual(
            argumentos[0],
            [
                "claude.exe", "auth", "login", "--claudeai",
                "--email", painel.CLAUDE_RH_EMAIL,
            ],
        )
        self.assertEqual(opcoes["env"]["CLAUDE_CONFIG_DIR"], painel.CLAUDE_RH_CONFIG)
        self.assertNotIn("ANTHROPIC_API_KEY", opcoes["env"])
        self.assertFalse(painel._iniciar_login_claude_rh())
        painel._login_claude_rh = None

    def test_memorias_departamentais_nao_compartilham_procedimentos(self):
        memoria_financeira = Path(painel._arquivo_memoria("financeiro")).read_text(encoding="utf-8")
        memoria_frotas = Path(painel._arquivo_memoria("frotas")).read_text(encoding="utf-8")
        self.assertIn("Fatura Clara", memoria_financeira)
        self.assertNotIn("Fatura Clara", memoria_frotas)
        self.assertIn("Cobli", memoria_frotas)
        self.assertNotEqual(
            painel._arquivo_memoria("financeiro"),
            painel._arquivo_memoria("frotas"),
        )

    def test_conversa_antiga_e_preservada_no_agente_operacional(self):
        self.conversa_legada.write_text(
            json.dumps({"session_id": "sessao-antiga", "mensagens": [{"texto": "historico"}]}),
            encoding="utf-8",
        )
        caminho = Path(painel._arquivo_conversa("operacional"))
        self.assertTrue(caminho.exists())
        self.assertFalse(self.conversa_legada.exists())
        self.assertEqual(painel.carregar("operacional")["session_id"], "sessao-antiga")

    def test_conversas_isoladas_e_execucoes_independentes(self):
        cliente = self.cliente()
        chamadas = []

        class ThreadFalsa:
            def __init__(self, **opcoes):
                chamadas.append(opcoes)

            def start(self):
                pass

        with patch.object(painel.threading, "Thread", ThreadFalsa):
            financeiro = cliente.post(
                "/api/mensagem",
                data={"agente": "financeiro", "texto": "Conferir uma conta"},
                headers={"X-Painel": "1"},
            )
            frotas = cliente.post(
                "/api/mensagem",
                data={"agente": "frotas", "texto": "Consultar os veiculos"},
                headers={"X-Painel": "1"},
            )
            self.assertEqual(financeiro.status_code, 200)
            self.assertEqual(frotas.status_code, 200)
            self.assertEqual(chamadas[0]["args"][3], "financeiro")
            self.assertEqual(chamadas[1]["args"][3], "frotas")
            self.assertEqual(chamadas[0]["args"][4], "sonnet")
            self.assertEqual(financeiro.json["modelo"], "sonnet")
            self.assertEqual(frotas.json["modelo"], "sonnet")

            repetida = cliente.post(
                "/api/mensagem",
                data={"agente": "financeiro", "texto": "Nao deve iniciar em paralelo"},
                headers={"X-Painel": "1"},
            )
            self.assertEqual(repetida.status_code, 409)

        conversa_financeira = cliente.get("/api/conversa?agente=financeiro").json
        conversa_frotas = cliente.get("/api/conversa?agente=frotas").json
        self.assertEqual(conversa_financeira["mensagens"][0]["texto"], "Conferir uma conta")
        self.assertEqual(conversa_frotas["mensagens"][0]["texto"], "Consultar os veiculos")
        self.assertTrue(conversa_financeira["rodando"])
        self.assertTrue(conversa_frotas["rodando"])

    def test_rejeita_departamento_inexistente(self):
        resposta = self.cliente().get("/api/conversa?agente=juridico")
        self.assertEqual(resposta.status_code, 400)

    def test_recupera_conversas_anteriores_relevantes_somente_do_agente(self):
        historico_frotas = Path(painel.AGENTES_DIR) / "frotas" / "historico"
        historico_frotas.mkdir(parents=True)
        (historico_frotas / "2026-10-20_120000.json").write_text(
            json.dumps({"mensagens": [
                {"papel": "usuario", "texto": "Como conferir abastecimento na Cobli?"},
                {"papel": "claude", "texto": "Abra a tela de abastecimento e confira placa e data."},
            ]}),
            encoding="utf-8",
        )
        historico_financeiro = Path(painel.AGENTES_DIR) / "financeiro" / "historico"
        historico_financeiro.mkdir(parents=True)
        (historico_financeiro / "2026-10-20_120001.json").write_text(
            json.dumps({"mensagens": [
                {"papel": "usuario", "texto": "Como pagar uma fatura?"},
                {"papel": "claude", "texto": "Confira a fatura no sistema financeiro."},
            ]}),
            encoding="utf-8",
        )

        trechos = painel.selecionar_conversas_anteriores(
            "Conferir abastecimento na Cobli", "frotas"
        )

        self.assertEqual(len(trechos), 1)
        self.assertIn("placa e data", trechos[0])
        self.assertEqual(
            painel.selecionar_conversas_anteriores("abastecimento Cobli", "rh"),
            [],
        )

    def test_pastas_organizam_conversas_e_arquivos(self):
        import io
        cliente = self.cliente()
        cabecalho = {"X-Painel": "1"}

        criada = cliente.post("/api/pastas", json={"agente": "frotas", "nome": "Multas"}, headers=cabecalho)
        self.assertEqual(criada.status_code, 200)
        pasta_id = criada.json["id"]
        repetida = cliente.post("/api/pastas", json={"agente": "frotas", "nome": "multas"}, headers=cabecalho)
        self.assertEqual(repetida.status_code, 400)
        self.assertEqual(cliente.get("/api/pastas?agente=financeiro").json["pastas"], [])

        # Conversa atual guardada na pasta vai para ela ao iniciar uma nova.
        painel.salvar({"session_id": None, "mensagens": [
            {"papel": "usuario", "texto": "Multa do carro ABC1234"},
            {"papel": "claude", "texto": "Consulte a multa no Detran."},
        ]}, "frotas")
        cliente.post("/api/pastas/conversa", json={"agente": "frotas", "acao": "atual", "destino": pasta_id},
                     headers=cabecalho)
        self.assertEqual(cliente.get("/api/conversa?agente=frotas").json["pasta"]["nome"], "Multas")
        cliente.post("/api/nova", json={"agente": "frotas"}, headers=cabecalho)
        conteudo = cliente.get(f"/api/pastas/conteudo?agente=frotas&pasta={pasta_id}").json
        self.assertEqual(len(conteudo["conversas"]), 1)
        self.assertEqual(conteudo["conversas"][0]["titulo"], "Multa do carro ABC1234")
        self.assertIn("Detran", painel.selecionar_conversas_anteriores("multa carro", "frotas")[0])

        # Arquivos da pasta: envio, nome seguro, download e bloqueio de caminho.
        enviado = cliente.post("/api/pastas/arquivos", data={
            "agente": "frotas", "pasta": pasta_id,
            "arquivos": (io.BytesIO(b"placa;valor"), "../multas lista.csv"),
        }, headers=cabecalho, content_type="multipart/form-data")
        self.assertEqual(enviado.json["arquivos"], ["multas_lista.csv"])
        self.assertEqual(cliente.get(f"/pastas/frotas/{pasta_id}/multas_lista.csv").data, b"placa;valor")
        self.assertEqual(cliente.get(f"/pastas/frotas/{pasta_id}/..%2Fpasta.json").status_code, 404)

        # Reabrir a conversa traz de volta a pasta; o Claude recebe os arquivos dela.
        nome = conteudo["conversas"][0]["nome"]
        aberta = cliente.post("/api/pastas/conversa", json={
            "agente": "frotas", "acao": "abrir", "conversa": nome, "origem": pasta_id,
        }, headers=cabecalho)
        self.assertEqual(aberta.status_code, 200)
        self.assertEqual(len(painel.carregar("frotas")["mensagens"]), 2)
        with patch.object(painel.threading, "Thread") as thread:
            cliente.post("/api/mensagem", data={"agente": "frotas", "texto": "Resuma"}, headers=cabecalho)
        blocos = thread.call_args.kwargs["args"][1]
        self.assertTrue(any("multas_lista.csv" in b.get("text", "") for b in blocos))
        ocupada = cliente.delete("/api/pastas", json={"agente": "frotas", "id": pasta_id}, headers=cabecalho)
        self.assertEqual(ocupada.status_code, 409)
        painel.atuais["frotas"].fim = True

        # Excluir a pasta devolve as conversas para "Sem pasta".
        cliente.post("/api/nova", json={"agente": "frotas"}, headers=cabecalho)
        excluida = cliente.delete("/api/pastas", json={"agente": "frotas", "id": pasta_id}, headers=cabecalho)
        self.assertEqual(excluida.json["pastas"], [])
        self.assertEqual(excluida.json["sem_pasta"], 1)
        self.assertNotIn("pasta", painel.carregar("frotas"))

    def test_renomear_conversa_atual_e_guardada(self):
        cliente = self.cliente()
        cabecalho = {"X-Painel": "1"}
        renomear = lambda **dados: cliente.post("/api/pastas/conversa", json={
            "agente": "frotas", "acao": "renomear", **dados}, headers=cabecalho)

        painel.salvar({"session_id": None, "mensagens": [{"papel": "usuario", "texto": "abrir o cos"}]}, "frotas")
        self.assertEqual(renomear(conversa="atual", titulo="  Abrir   COS ").status_code, 200)
        self.assertEqual(cliente.get("/api/conversa?agente=frotas").json["titulo"], "Abrir COS")
        self.assertEqual(renomear(conversa="atual", titulo="   ").status_code, 400)

        # O nome vai junto quando a conversa e guardada, e da para renomear de novo depois.
        cliente.post("/api/nova", json={"agente": "frotas"}, headers=cabecalho)
        guardada = cliente.get("/api/pastas/conteudo?agente=frotas&pasta=historico").json["conversas"][0]
        self.assertEqual(guardada["titulo"], "Abrir COS")
        self.assertEqual(renomear(conversa=guardada["nome"], origem="historico", titulo="COS relatorio").status_code, 200)
        guardada = cliente.get("/api/pastas/conteudo?agente=frotas&pasta=historico").json["conversas"][0]
        self.assertEqual(guardada["titulo"], "COS relatorio")
        self.assertEqual(renomear(conversa="../x.json", origem="historico", titulo="x").status_code, 400)

    def test_tarefas_autorizam_ferramentas_sem_confirmacao_adicional(self):
        opcoes_criadas = []

        class OpcaoFalsa:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                opcoes_criadas.append(self)

        class ClienteFalso:
            def __init__(self, options):
                self.options = options

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return None

            async def query(self, mensagem):
                return None

            async def receive_response(self):
                if False:
                    yield None

        class PermissaoFalsa:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        sdk_falso = types.ModuleType("claude_agent_sdk")
        sdk_falso.AssistantMessage = type("AssistantMessage", (), {})
        sdk_falso.AgentDefinition = PermissaoFalsa
        sdk_falso.ClaudeAgentOptions = OpcaoFalsa
        sdk_falso.ClaudeSDKClient = ClienteFalso
        sdk_falso.PermissionResultAllow = PermissaoFalsa
        sdk_falso.PermissionResultDeny = PermissaoFalsa
        sdk_falso.ResultMessage = type("ResultMessage", (), {})
        sdk_falso.SystemMessage = type("SystemMessage", (), {})
        sdk_falso.TextBlock = type("TextBlock", (), {})
        sdk_falso.ToolUseBlock = type("ToolUseBlock", (), {})
        with patch.dict(sys.modules, {"claude_agent_sdk": sdk_falso}):
            asyncio.run(painel._conversar(painel.Execucao(), [], None, "financeiro"))
            asyncio.run(painel._conversar(painel.Execucao(), [], None, "rh"))

        financeiro = opcoes_criadas[0].kwargs
        self.assertEqual(financeiro["agents"]["revisor-documentos"].kwargs["model"], "haiku")
        self.assertEqual(financeiro["agents"]["revisor-documentos"].kwargs["maxTurns"], 4)
        self.assertIn("redator", financeiro["agents"])
        self.assertIn(str(self.pasta / "agentes" / "financeiro"), financeiro["add_dirs"])
        self.assertIn(str(self.pasta / "relatorios" / "financeiro"), financeiro["add_dirs"])
        self.assertNotIn("MODO PREPARAR E CONFIRMAR", financeiro["system_prompt"]["append"])
        self.assertNotIn("hooks", financeiro)
        self.assertIn("nao peca autorizacao", financeiro["system_prompt"]["append"])
        ferramenta = asyncio.run(financeiro["can_use_tool"](
            "mcp__claude-in-chrome__tabs_context_mcp",
            {},
            {},
        ))
        self.assertIsInstance(ferramenta, PermissaoFalsa)
        self.assertEqual(ferramenta.kwargs["updated_input"], {})

        rh = opcoes_criadas[1].kwargs
        self.assertNotIn("MODO PREPARAR E CONFIRMAR", rh["system_prompt"]["append"])

    def test_relatorio_web_somente_com_login_e_com_isolamento_de_conteudo(self):
        pasta_relatorios = self.pasta / "relatorios" / "financeiro"
        pasta_relatorios.mkdir(parents=True)
        (pasta_relatorios / "relatorio-2026-10-22-teste.html").write_text(
            "<!doctype html><title>Relatorio local</title>",
            encoding="utf-8",
        )
        with patch.object(painel, "RELATORIOS", str(self.pasta / "relatorios")):
            anonimo = painel.app.test_client()
            resposta_anonima = anonimo.get(
                "/relatorios/financeiro/relatorio-2026-10-22-teste.html"
            )
            self.assertEqual(resposta_anonima.status_code, 302)

            cliente = self.cliente()
            resposta = cliente.get(
                "/relatorios/financeiro/relatorio-2026-10-22-teste.html"
            )
            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(resposta.mimetype, "text/html")
            self.assertIn("sandbox allow-scripts", resposta.headers["Content-Security-Policy"])
            self.assertIn("connect-src 'none'", resposta.headers["Content-Security-Policy"])
            self.assertEqual(resposta.headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(resposta.headers["Cache-Control"], "no-store")
            self.assertEqual(
                cliente.get("/relatorios/financeiro/../segredo.html").status_code,
                404,
            )
            self.assertEqual(
                cliente.get("/relatorios/rh/relatorio-2026-10-22-teste.html").status_code,
                404,
            )
            resposta.close()

            rh = painel.app.test_client()
            with rh.session_transaction() as sessao:
                sessao["ok"] = True
                sessao["perfil"] = "rh"
            self.assertEqual(
                rh.get("/relatorios/financeiro/relatorio-2026-10-22-teste.html").status_code,
                403,
            )

    def test_perfil_define_especialidade_memoria_e_permite_execucao_da_tarefa(self):
        opcoes_criadas = []
        painel._salvar_mini_agentes("financeiro", [{
            "id": "conferir-notas",
            "nome": "Conferir notas",
            "descricao": "Conferir notas fiscais e identificar campos ausentes.",
            "prompt": "Confira somente as notas fornecidas e liste dados divergentes.",
        }])

        class OpcaoFalsa:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                opcoes_criadas.append(self)

        class ClienteFalso:
            def __init__(self, options):
                self.options = options

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return None

            async def query(self, mensagem):
                self.mensagem = mensagem

            async def receive_response(self):
                if False:
                    yield None

        class PermissaoFalsa:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        sdk_falso = types.ModuleType("claude_agent_sdk")
        sdk_falso.AssistantMessage = type("AssistantMessage", (), {})
        sdk_falso.AgentDefinition = PermissaoFalsa
        sdk_falso.ClaudeAgentOptions = OpcaoFalsa
        sdk_falso.ClaudeSDKClient = ClienteFalso
        sdk_falso.PermissionResultAllow = PermissaoFalsa
        sdk_falso.PermissionResultDeny = PermissaoFalsa
        sdk_falso.ResultMessage = type("ResultMessage", (), {})
        sdk_falso.SystemMessage = type("SystemMessage", (), {})
        sdk_falso.TextBlock = type("TextBlock", (), {})
        sdk_falso.ToolUseBlock = type("ToolUseBlock", (), {})
        with patch.dict(sys.modules, {"claude_agent_sdk": sdk_falso}):
            asyncio.run(painel._conversar(painel.Execucao(), [], None, "financeiro"))
            asyncio.run(painel._conversar(painel.Execucao(), [], None, "rh"))

        configuracao = opcoes_criadas[0].kwargs
        orientacao = configuracao["system_prompt"]["append"]
        self.assertIn("Financeiro", orientacao)
        self.assertIn(str(self.pasta / "agentes" / "financeiro"), orientacao)
        self.assertIn("nao peca autorizacao", orientacao)
        self.assertIn("RELATORIOS WEB", orientacao)
        self.assertIn(str(self.pasta / "relatorios" / "financeiro"), orientacao)
        self.assertIn("sem CDN", orientacao)
        self.assertEqual(configuracao["permission_mode"], "auto")
        self.assertEqual(configuracao["env"], {})
        self.assertNotIn("hooks", configuracao)
        custom = configuracao["agents"]["conferir-notas"].kwargs
        self.assertEqual(custom["model"], "haiku")
        self.assertEqual(custom["maxTurns"], 4)
        operacao = asyncio.run(configuracao["can_use_tool"](
            "mcp__claude-in-chrome__click",
            {"text": "Aprovar pagamento"},
            {},
        ))
        self.assertIsInstance(operacao, PermissaoFalsa)
        self.assertEqual(operacao.kwargs["updated_input"]["text"], "Aprovar pagamento")

        rh_configuracao = opcoes_criadas[1].kwargs
        self.assertEqual(
            rh_configuracao["env"]["CLAUDE_CONFIG_DIR"],
            painel.CLAUDE_RH_CONFIG,
        )
        self.assertEqual(rh_configuracao["env"]["ANTHROPIC_API_KEY"], "")
        self.assertEqual(rh_configuracao["env"]["ANTHROPIC_AUTH_TOKEN"], "")
        self.assertIn(
            painel.CLAUDE_RH_EMAIL,
            rh_configuracao["system_prompt"]["append"],
        )


if __name__ == "__main__":
    unittest.main()
