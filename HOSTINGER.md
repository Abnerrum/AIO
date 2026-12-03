# AIO no VPS — prévia protegida

Clone a branch deploy-linux em uma pasta nova, sem alterar os projetos existentes.
Crie um arquivo .env com permissão 600, fora do controle de versão, contendo AIO_ADMIN_PASSWORD (mínimo 16 caracteres) e AIO_VAULT_KEY (chave Fernet). Gere a chave com Python cryptography ou com openssl rand -base64 32 | tr '+/' '-_'.
Execute docker compose -p aio up -d --build. Verifique docker compose -p aio logs.
O serviço escuta apenas em 127.0.0.1:5050. Configure um proxy reverso HTTPS existente no VPS para esse endereço; não exponha diretamente a porta. Verifique se a porta está livre antes da implantação.
Não envie credenciais ao GitHub. Preserve a chave Fernet e faça backup do volume aio_data.
Esta versão é uma prévia do painel: execução Claude, login interativo RH e transcrição estão desativados até validação de autenticação, isolamento e dependências Linux. Não importe dados corporativos antes de revisar os controles de acesso. Não foi testada no VPS.
