# AIO

Aplicativo AIO com painel web Flask e automações em Python.

## Hospedagem em VPS Linux

O projeto inclui `docker-compose.yml` na raiz para importação pelo Docker Manager da Hostinger. O painel atende na porta `5050`; o volume `aio-data` guarda dados, sessões do Claude e o cofre criptografado. Faça backup do volume e restrinja o acesso ao VPS.

Após iniciar o container, autentique o Claude Code dentro dele (`docker compose exec aio claude auth login`) e crie a senha administrativa na primeira abertura do painel.

O container publica o painel web e o backend, mas ainda não configura a extensão Claude in Chrome do computador local nem um navegador remoto interativo no VPS. Não considere as automações de navegador prontas até configurar e testar esse componente no servidor.

O projeto original e as instruções de uso local estão em [IA/assistente-web](./IA/assistente-web/README.md).
