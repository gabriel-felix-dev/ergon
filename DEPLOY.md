# Publicação do Ergon: Supabase, Cloudflare Workers e Pages

Este guia usa **Supabase somente como PostgreSQL**, **Cloudflare Workers para a API Flask** e **Cloudflare Pages para o frontend React/Vite**. O navegador conversa com o Worker; ele acessa o banco. As credenciais do banco e do SMTP nunca entram no frontend.

```text
Navegador → Cloudflare Pages (React)
          → Cloudflare Worker (Flask /api)
          → Supabase PostgreSQL (pooler de transações)
```

O projeto precisa de uma conta Cloudflare, uma conta Supabase, um repositório Git remoto acessível ao Pages e um serviço SMTP autenticado na porta 587. **Seu computador é usado apenas para configurar e enviar a API e para criar o primeiro administrador. Ele pode ser desligado depois: o frontend roda no Cloudflare Pages, a API no Cloudflare Workers e o banco no Supabase.** Nesta máquina, os comandos de Python Worker usam o Ubuntu/WSL, onde Node.js 24 e [uv](https://docs.astral.sh/uv/getting-started/installation/) já foram instalados. O uv usa Python 3.14 na pasta `back-end`, conforme [`.python-version`](back-end/.python-version), e instala essa versão automaticamente caso esteja ausente. Os comandos abaixo começam no PowerShell; `wsl --distribution Ubuntu -- bash -lc '...'` executa a parte entre aspas no Ubuntu.

## 1. Preparar o banco no Supabase

1. Crie um projeto no [Supabase](https://supabase.com/dashboard). Escolha a região próxima do público e guarde a senha do banco em um gerenciador de senhas. Na tela **Data access**, desmarque **Enable Data API**, mantenha **Grant API access to new tables automatically** desmarcado e marque **Enable RLS on new tables automatically** como proteção adicional para tabelas futuras. Em **Postgres Type**, deixe **Postgres (Default)**. Se o projeto já tiver sido criado com a Data API ativa, desligue-a depois em **Integrations → Data API**.
2. No projeto, abra **SQL Editor**. Execute todo o conteúdo de [`data-base/script/script-ergon.sql`](data-base/script/script-ergon.sql) em um banco novo. O script cria as sete tabelas da área administrativa. Não execute novamente no mesmo banco, pois não é uma migração idempotente.
3. **Logo após o passo 2 terminar sem erros**, ainda no mesmo projeto Supabase, abra uma **nova consulta** no SQL Editor. Cole todo o conteúdo de [`data-base/script/supabase-hardening.sql`](data-base/script/supabase-hardening.sql) e execute. Não rode novamente `script-ergon.sql`: as tabelas já foram criadas no passo 2. Se o passo 2 apresentou algum erro, resolva-o antes de executar este segundo script. O `supabase-hardening.sql` ativa RLS sem políticas nas tabelas existentes e remove o acesso das funções da Data API às tabelas e sequências. A aplicação acessa o PostgreSQL com o usuário do banco.
4. Em **Connect**, selecione **Transaction pooler** e copie a URI completa. Ela costuma ter a forma:

   ```text
   postgresql://postgres.PROJECT_REF:SENHA@POOLER_HOST:6543/postgres
   ```

   Copie a URI exibida pelo Supabase e substitua **somente** `[YOUR-DATABASE-PASSWORD]` pela senha do **banco de dados** definida ao criar o projeto (não pela senha da sua conta Supabase). Mantenha o usuário, o host, a porta `6543` e `/postgres` exatamente como aparecem na URI copiada; não monte o host a partir da região. Se a senha contiver `@`, `:`, `/`, `#` ou outros caracteres reservados, codifique-a para URL. Por exemplo, uma senha fictícia `G@b4545` vira `G%40b4545` dentro da URI. Guarde a URI completa em local privado e, na seção **Publicar a API no Cloudflare Workers** abaixo, coloque-a como `DATABASE_URL` no arquivo local `back-end/.env.production`. Não a coloque no frontend nem no Git. O pooler de transações é indicado para funções de curta duração; `pg8000` não usa prepared statements persistentes neste projeto.

5. Em **Table Editor**, confira que as sete tabelas existem. Não coloque a URI, a senha do banco, `service_role` ou qualquer chave secreta em `VITE_*`.

## 2. Publicar a API no Cloudflare Workers

### 2.1. Escolher os endereços e preparar os segredos

1. Escolha o nome que usará no Pages, por exemplo `ergon-web`. A origem prevista do frontend será `https://ergon-web.pages.dev`. O Worker já se chama `ergon-api` em [`back-end/wrangler.jsonc`](back-end/wrangler.jsonc); o endereço real dele aparecerá ao final do deploy, geralmente `https://ergon-api.<seu-subdominio>.workers.dev`. **Não copie literalmente `<seu-subdominio>`**: ele será atribuído pela sua conta Cloudflare.
2. Abra o PowerShell na raiz `D:\Dev - Falculdade\ergon`. Entre na pasta da API, crie o arquivo privado e abra-o no Bloco de Notas:

   ```powershell
   Set-Location 'D:\Dev - Falculdade\ergon\back-end'
   Copy-Item dev.vars.example .env.production
   notepad .env.production
   ```

3. Substitua todos os valores de exemplo do arquivo. Cada linha representa um segredo do Worker:

   | Nome | O que preencher |
   | --- | --- |
   | `DATABASE_URL` | URI **Transaction pooler** copiada no passo 1.4, com a senha do banco codificada para URL quando necessário. Por exemplo, `@` na senha vira `%40`. |
   | `JWT_SECRET` | Chave aleatória privada, com pelo menos 32 caracteres. Gere uma no PowerShell com o comando abaixo e copie o resultado. |
   | `FRONTEND_ORIGIN` | Origem prevista do Pages, por exemplo `https://ergon-web.pages.dev`, sem `/` final nem caminho. Controla o CORS. |
   | `PUBLIC_FRONTEND_URL` | Mesmo endereço do Pages. Ele aparece nos links de convite e recuperação enviados por email. |
   | `MAIL_SERVER` | Host SMTP informado pelo seu provedor de email. |
   | `MAIL_PORT` | `587`. |
   | `MAIL_USE_TLS` | `true`, para STARTTLS. |
   | `MAIL_USERNAME` e `MAIL_PASSWORD` | Credenciais SMTP do provedor, que podem ser diferentes da senha da sua caixa de email. |
   | `MAIL_DEFAULT_SENDER` | Endereço remetente autorizado no provedor SMTP. |

   ```powershell
   [Convert]::ToBase64String([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
   ```

   Mantenha as aspas do arquivo de exemplo. Se **uma senha SMTP** tiver `$`, escreva `\$` no arquivo para que o Wrangler não tente expandi-lo como variável de ambiente. Na URI do banco, use a codificação de URL: além de `@` → `%40`, `$` → `%24`. A porta 25 é bloqueada pelos Workers; configure o provedor para 587. Salve e feche o arquivo. Ele está ignorado pelo Git; não o envie em capturas de tela nem em mensagens.

### 2.2. Entrar na Cloudflare e enviar o Worker

4. **Nesta máquina, use Ubuntu/WSL para o `pywrangler`.** O projeto está na unidade `D:` e o empacotamento do Python Worker apresentou erro pelo Windows nativo. O Ubuntu/WSL, o `uv` e o Node necessários já estão instalados aqui. Continue no PowerShell, dentro de `back-end`, e confira:

   ```powershell
   wsl --distribution Ubuntu -- bash -lc 'uv --version && node --version'
   ```

5. Autentique a conta Cloudflare. O comando abrirá uma página no navegador ou mostrará um link para você abrir; autorize o Wrangler e volte ao terminal. Na primeira publicação, a Cloudflare pode pedir que você escolha a conta ou ative o subdomínio `workers.dev`; siga as instruções exibidas.

   ```powershell
   wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler login'
   ```

6. Publique a API com os segredos do arquivo privado. O primeiro comando verifica o empacotamento sem publicar; o segundo faz o envio real. Aguarde a URL final exibida no terminal e guarde-a.

   ```powershell
   wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler deploy --dry-run --secrets-file .env.production'
   wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler deploy --secrets-file .env.production'
   ```

   Os nomes obrigatórios estão em `secrets.required` no `wrangler.jsonc`. Se faltar algum, corrija `.env.production` e repita o deploy. O `pywrangler` lê [`back-end/pyproject.toml`](back-end/pyproject.toml) e empacota o Python e as dependências. Na publicação seguinte, execute **o mesmo comando de deploy** para atualizar código e segredos; o Pages não publica esta API por você.

7. Teste apenas a disponibilidade da API no PowerShell. Substitua a URL pela que o deploy exibiu:

   ```powershell
   Invoke-RestMethod 'https://ergon-api.<seu-subdominio>.workers.dev/api/health'
   ```

   Deve aparecer `status: ok`. Esse endpoint **não consulta o banco**; o acesso ao Supabase ainda será verificado no login. Se a URL não abrir, confira a saída do deploy e o Worker no painel **Workers & Pages**.

### 2.3. Criar o primeiro administrador no Supabase

8. Ainda no PowerShell, dentro de `back-end`, preencha as perguntas abaixo **uma única vez**. Cole a URI completa do pooler quando o primeiro `Read-Host` pedir. As variáveis são passadas temporariamente ao Ubuntu/WSL para executar `bootstrap_master.py` no seu computador; ele cria o usuário diretamente no Supabase e não é um endpoint público.

   ```powershell
   $WSLENVAnterior = $env:WSLENV
   $URIPrivada = Read-Host 'URI do banco Supabase (pooler)' -AsSecureString
   $env:DATABASE_URL = [System.Net.NetworkCredential]::new('', $URIPrivada).Password
   $env:ADMIN_MASTER_NAME = Read-Host 'Nome do Master'
   $env:ADMIN_MASTER_EMAIL = Read-Host 'Email do Master'
   $env:ADMIN_MASTER_CELULAR = Read-Host 'Celular do Master'
   $SenhaPrivada = Read-Host 'Senha inicial do Master' -AsSecureString
   $env:ADMIN_MASTER_PASSWORD = [System.Net.NetworkCredential]::new('', $SenhaPrivada).Password
   $env:WSLENV = 'DATABASE_URL:ADMIN_MASTER_NAME:ADMIN_MASTER_EMAIL:ADMIN_MASTER_CELULAR:ADMIN_MASTER_PASSWORD'
   try {
       wsl --distribution Ubuntu -- bash -lc 'uv run python bootstrap_master.py'
   } finally {
       Remove-Item Env:DATABASE_URL, Env:ADMIN_MASTER_NAME, Env:ADMIN_MASTER_EMAIL, Env:ADMIN_MASTER_CELULAR, Env:ADMIN_MASTER_PASSWORD -ErrorAction SilentlyContinue
       if ($null -eq $WSLENVAnterior) { Remove-Item Env:WSLENV -ErrorAction SilentlyContinue } else { $env:WSLENV = $WSLENVAnterior }
   }
   ```

   A senha inicial precisa ter 8 a 12 caracteres, com letra maiúscula, minúscula, número e caractere especial. A confirmação é `Administrador Master inicial criado`. Se já existir um administrador, o script recusa criar outro: não é necessário repetir esse passo a cada deploy. Se a rede do seu computador não alcançar o pooler, consulte em **Supabase → Connect** a conexão recomendada para a sua rede.

## 3. Publicar o frontend no Cloudflare Pages

1. **Envie o código ao GitHub antes de criar o projeto Pages.** Na raiz do repositório, confira a branch e os arquivos modificados:

   ```powershell
   Set-Location 'D:\Dev - Falculdade\ergon'
   git branch --show-current
   git status --short
   ```

   Prepare o commit com os arquivos já modificados e com os novos arquivos necessários para esta publicação:

   ```powershell
   git add -u
   git add DEPLOY.md back-end/.python-version back-end/config.py back-end/dev.vars.example back-end/uv.lock data-base/script/supabase-hardening.sql front-end/.env.example
   git diff --cached --name-only
   git diff --cached --check
   ```

   Confira a lista mostrada: **não** podem aparecer `.env.production`, `.dev.vars`, senhas ou `python_modules`. Se você tiver outros arquivos de código novos para publicar, adicione-os pelo nome e revise a lista novamente. Só então execute:

   ```powershell
   git commit -m "Preparar publicacao no Cloudflare e Supabase"
   git push -u origin HEAD
   ```

   No Pages, escolha **a mesma branch** como produção. Ela não precisa se chamar `main`.

2. Acesse o [painel Cloudflare](https://dash.cloudflare.com/) com a mesma conta usada no passo 2.5. Em **Workers & Pages → Create**, a tela atual mostra **Continue with GitHub** no centro e **Continue to Pages** no rodapé. Para este frontend, clique primeiro em **Continue to Pages**; na tela seguinte, escolha **Import an existing Git repository** ou **Connect to Git** e então GitHub. O botão central inicia o fluxo novo de criação de um Worker. Autorize o GitHub se solicitado, selecione `gabriel-felix-dev/ergon` e a branch que você acabou de enviar.
3. Escolha o nome do projeto, por exemplo `ergon-web`. Na configuração de build, preencha:

   | Campo | Valor |
   | --- | --- |
   | Framework preset | React (Vite) |
   | Root directory | `front-end` |
   | Build command | `npm run build` |
   | Build output directory | `dist` |
   | Production branch | a branch enviada no passo 3.1 |

   A pasta `front-end` é importante: este repositório contém também a API e o SQL. Não use `back-end` como diretório do Pages.

4. **Antes de iniciar o primeiro build**, abra a seção de variáveis de ambiente da configuração e adicione `VITE_API_URL` para **Production** com a URL HTTPS **exata** do Worker obtida no passo 2.6, por exemplo `https://ergon-api.seu-subdominio.workers.dev`. Não acrescente `/api` nem `/` final. Se a tela oferecer `NODE_VERSION`, use `22`. `VITE_API_URL` será visível no JavaScript público: ela deve conter somente a URL, sem senhas, tokens ou chaves. Se o build for iniciado sem ela, ele falhará; depois de adicioná-la em **Settings → Variables and Secrets**, inicie um novo deploy.
5. Clique em **Save and Deploy** ou equivalente. Aguarde o status de sucesso e abra a URL `https://<nome-do-projeto>.pages.dev` mostrada pelo Pages. Confira se a página de login carrega. Anote a URL **real**, pois o nome pode estar ocupado e o Pages atribuir outro endereço.
6. Se a URL real do Pages for diferente da prevista no passo 2.1, abra `back-end/.env.production`, altere `FRONTEND_ORIGIN` e `PUBLIC_FRONTEND_URL` para a URL real, sem `/` final, salve e repita o comando de deploy do passo 2.6. Esse ajuste é necessário antes do login e dos emails de convite. Se mudar a URL do Worker, altere `VITE_API_URL` no Pages e faça um novo deploy do Pages; as variáveis de build só entram no JavaScript no build seguinte.

## 4. Verificar o sistema publicado

1. Abra a URL **real** do Pages e entre com o email e a senha do Master criados no passo 2.8. Esse é o primeiro teste completo: navegador → Pages → Worker → Supabase. Se funcionar, crie um plano e confira que ele aparece na interface.
2. Faça um convite para um endereço de email seu. Confira o recebimento e abra o link: ele deve usar o domínio real do Pages. Depois teste a recuperação de senha. Isso verifica o SMTP com uma mensagem real; o status `ok` do `/api/health` não valida email nem banco.
3. No Supabase, abra **Table Editor** e confira que o Master, o plano e os registros de teste foram gravados. Não execute os testes automatizados de integração contra o banco de produção, pois eles limpam tabelas do banco de teste.
4. Se algo falhar, abra as ferramentas do navegador (`F12` → **Network/Rede**) e observe a chamada que deu erro. Ela deve ir para `https://<worker>/api/...`:

   | Sintoma | Onde conferir primeiro |
   | --- | --- |
   | Página não carrega ou build falhou | **Pages → Deployments → build log**; confirme `front-end`, `dist` e `VITE_API_URL`. |
   | Erro de CORS | `FRONTEND_ORIGIN` no Worker deve ser exatamente a origem da página: `https`, subdomínio correto e sem barra final. Refaça o deploy do Worker após corrigir. |
   | `503` ou erro ao entrar | `DATABASE_URL`, senha codificada para URL, banco ativo e **Worker → Logs**. O `/api/health` sozinho pode continuar funcionando. |
   | Convite ou recuperação falha | `MAIL_*`, porta 587, remetente autorizado e logs do Worker. |
   | Erro `1102` de limite de CPU | O Workers Free permite 10 ms de CPU por requisição. A autenticação usa PBKDF2 e pode ultrapassar esse limite; confira os logs e, se ocorrer, avalie o plano Workers Paid antes da apresentação. |

   Só considere a publicação pronta quando login, gravação no banco e envio de email tiverem passado. O empacotamento local foi verificado; o funcionamento na sua conta Cloudflare depende destes testes após o deploy.

## 5. Manter o sistema online enquanto você desenvolve

- O computador pode ser desligado após a publicação. Pages, Worker e Supabase hospedam o sistema. Para publicar mudanças do **frontend**, faça commit e `git push` na branch de produção; o Pages fará outro build automaticamente. Para mudanças do **backend**, rode novamente o comando `pywrangler deploy --secrets-file .env.production` do passo 2.6. Se você alterou ambos, publique ambos e repita o teste de login.
- Mudanças de esquema exigem uma nova migração SQL revisada e uma exportação/backup antes da aplicação. O plano Free do Supabase não oferece backups automáticos para download; planeje uma exportação do PostgreSQL, por exemplo com `pg_dump`, ou use um plano com backups. **Não execute novamente `script-ergon.sql` em produção.** As alterações de código podem ser feitas com o sistema online; uma publicação pode causar uma breve troca de versão. Teste antes da apresentação.
- O plano gratuito do Supabase pode pausar um projeto por inatividade. Acesse e valide o sistema antes do dia da apresentação; mantenha anotados os endereços do Pages e do Worker e o acesso aos painéis.
- A emissão mensal de cobranças é acionada pela API após o dia 15 quando um administrador abre Início, Cobranças ou Dashboard. `generate_charges.py` não vira um agendamento de Worker automaticamente. Se precisar de emissão sem acessos ao sistema, configure e teste um agendador separado.
- Para usar domínio próprio no futuro, adicione o frontend em **Pages → Custom domains** e a API em **Worker → Settings → Domains & Routes → Custom Domains**. Atualize `VITE_API_URL` no Pages e `FRONTEND_ORIGIN`/`PUBLIC_FRONTEND_URL` no Worker, depois publique os dois novamente. Configure também o remetente no provedor SMTP.
- Um **preview deployment** do Pages usa uma origem diferente da produção. Para testar o preview com a API, use um Worker e um banco de teste próprios com `FRONTEND_ORIGIN` correspondente.

## Referências oficiais

- [Cloudflare Pages: configuração de build](https://developers.cloudflare.com/pages/configuration/build-configuration/) e [variáveis de build](https://developers.cloudflare.com/pages/configuration/build-image/)
- [Cloudflare Python Workers com Flask](https://developers.cloudflare.com/workers/languages/python/packages/flask/) e [deploy com pywrangler](https://developers.cloudflare.com/workers/languages/python/packages/)
- [Cloudflare Workers: secrets](https://developers.cloudflare.com/workers/configuration/secrets/) e [limitação da porta SMTP 25](https://developers.cloudflare.com/workers/runtime-apis/tcp-sockets/)
- [Supabase: escolha da conexão PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres) e [proteção da Data API](https://supabase.com/docs/guides/api/securing-your-api)
- [Cloudflare: integração Git do Pages](https://developers.cloudflare.com/pages/configuration/git-integration/) e [limites do Workers](https://developers.cloudflare.com/workers/platform/limits/)
- [Supabase: pausa de projetos Free](https://supabase.com/docs/guides/platform/free-project-pausing) e [checklist de produção](https://supabase.com/docs/guides/deployment/going-into-prod)
