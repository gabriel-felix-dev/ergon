# Ergon — administração de assistências técnicas

Para publicar no Supabase, Cloudflare Workers e Cloudflare Pages, siga o [guia de publicação](DEPLOY.md).

Sistema web para Administradores Master e Comum, baseado em `idealizacao-ergon-multi-tenant.md` da branch `documentacao`. O frontend usa React/Vite, a API usa Flask e os dados ficam em PostgreSQL. Esta entrega cobre a **visão dos administradores**; a operação interna de gerentes, técnicos e clientes é uma etapa separada.

## Funcionalidades

- Login, logout, cadastro por convite e recuperação de senha por email. Senhas e tokens de verificação são armazenados como hash; JWT expira em 12 horas e é invalidado no logout ou na troca de senha.
- Convite de gerente para cadastrar uma assistência, seleção de plano, lista e perfil das assistências, edição e desativação lógica. A desativação é bloqueada se houver cobrança em aberto.
- Planos de assinatura, emissão idempotente de cobranças mensais, registro ou correção manual do pagamento, painel e exportação CSV.
- Administrador Master: todas as funções, inclusive convidar, listar, editar e desativar administradores; gerenciar planos; desativar assistências. Administrador Comum: acesso às demais telas, sem essas permissões.

## Executar localmente

Requisitos: Python 3.12+, Node.js 22+, PostgreSQL 16+ e um servidor SMTP para convites e recuperação.

1. Crie um **banco vazio** e aplique [`data-base/script/script-ergon.sql`](data-base/script/script-ergon.sql). O esquema substitui o do protótipo anterior; não aplique as migrações antigas.
2. Configure as variáveis de ambiente da API. Exemplo em shell POSIX:

   ```sh
   export DATABASE_URL='postgresql://usuario:senha@localhost:5432/ergon'
   export JWT_SECRET='um-segredo-aleatorio-com-pelo-menos-32-caracteres'
   export FRONTEND_ORIGIN='http://localhost:5173'
   export PUBLIC_FRONTEND_URL='http://localhost:5173'
   export MAIL_SERVER='localhost'
   export MAIL_PORT='1025'
   export MAIL_USE_TLS='false'
   export MAIL_DEFAULT_SENDER='ergon@exemplo.local'
   # Em SMTP autenticado, defina também MAIL_USERNAME e MAIL_PASSWORD.
   ```

3. Instale a API e crie o primeiro Master. Não coloque a senha no repositório:

   ```sh
   python3 -m venv back-end/.venv
   back-end/.venv/bin/pip install -e back-end
   export ADMIN_MASTER_NAME='Administrador Inicial'
   export ADMIN_MASTER_EMAIL='master@exemplo.com'
   export ADMIN_MASTER_CELULAR='71999999999'
   export ADMIN_MASTER_PASSWORD='Senha1!A'
   back-end/.venv/bin/python back-end/bootstrap_master.py
   back-end/.venv/bin/python back-end/app.py
   ```

   A senha deve ter 8 a 12 caracteres, maiúscula, minúscula, número e caractere especial. No Windows, use `.venv\Scripts\python.exe` e configure as variáveis no PowerShell.

4. Em outro terminal, execute:

   ```sh
   cd front-end
   npm ci
   npm run dev
   ```

   Acesse `http://localhost:5173`. O Vite encaminha `/api` para `http://127.0.0.1:5000`. Após entrar, o Master deve criar um plano antes de convidar a primeira assistência.

Para ensaiar sem envio externo, rode `back-end/.venv/bin/python back-end/tests/smtp_capture.py` em outro terminal e mantenha `MAIL_SERVER=127.0.0.1`, `MAIL_PORT=1025`, `MAIL_USE_TLS=false` e sem credenciais de SMTP. Abra `http://127.0.0.1:8025/` para ver os emails recebidos e acessar os links de convite e recuperação.

## Cobranças automáticas

O comando `back-end/.venv/bin/python back-end/generate_charges.py` é seguro para repetição e gera as cobranças do mês a partir do dia 15. Configure-o em um agendador diário, como cron, para garantir emissão mesmo sem acessos ao sistema. A API também emite as cobranças pendentes quando um administrador acessa Início, Cobranças ou Dashboard depois do dia 15. Cada assistência recebe no máximo uma cobrança por mês; o valor é copiado do plano no momento da emissão. A confirmação do pagamento é manual: o sistema não processa transações financeiras.

## Verificação

Para executar o teste de integração, crie um banco descartável chamado `ergon_admin_test`, aplique o esquema nele e use `DATABASE_URL` apontando **somente para esse banco**:

```sh
JWT_SECRET='segredo-local-com-mais-de-trinta-e-dois-caracteres' \
DATABASE_URL='postgresql://usuario:senha@localhost:5432/ergon_admin_test' \
back-end/.venv/bin/python -m unittest discover -s back-end/tests -p 'test_admin_system.py' -v

back-end/.venv/bin/python -m unittest discover -s back-end/tests -p 'test_auth.py' -v
cd front-end && npm run build
```

O teste de integração limpa as tabelas **do banco de teste** no início. Para validação completa da interface e do envio externo, configure SMTP e faça a jornada no navegador.

## Decisões desta entrega

Como a idealização não define a estrutura dos planos, o Master informa nome e valor mensal. Convites são de uso único e não têm vencimento temporal; novo envio invalida o anterior. Links de recuperação expiram em 30 minutos. A alteração de plano afeta cobranças futuras; as já geradas preservam valor e plano. O primeiro Master é criado por comando local, sem cadastro público. Uma assistência pode ser desativada só quando todas as suas cobranças estiverem pagas. O último Master ativo não pode ser desativado ou rebaixado.
