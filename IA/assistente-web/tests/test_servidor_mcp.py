import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import servidor_mcp


class ServidorMcpTest(unittest.TestCase):
    def test_submeter_formulario_nao_exige_confirmacao_adicional(self):
        async def executar():
            with patch.object(servidor_mcp, "_rodar", new_callable=AsyncMock) as rodar:
                rodar.return_value = "ok"
                resultado = await servidor_mcp.submeter_formulario(
                    "pedido-123",
                    texto_sucesso="Enviado com sucesso",
                )

            self.assertEqual(resultado, "ok")
            rodar.assert_awaited_once_with({
                "acao": "submeter_formulario",
                "usuario": "abner",
                "params": {
                    "chave_unica": "pedido-123",
                    "seletor_botao": "button[type=submit]",
                    "texto_sucesso": "Enviado com sucesso",
                },
            })

        asyncio.run(executar())


if __name__ == "__main__":
    unittest.main()
