# Publicar o Ergon pela primeira vez

Este roteiro foi escrito para quem **nunca publicou um sistema**. Siga a ordem e pare em cada conferência antes de avançar. Os nomes dos botões da Cloudflare e do Supabase podem mudar um pouco; procure o texto equivalente indicado aqui.

## Atualizar o sistema já publicado para a versão multi-tenant

Este é o caminho para a atualização de 05/12/2026. O código passa a incluir as áreas de gerente, técnico e cliente. **O Supabase precisa receber a migração antes da publicação desta API e deste frontend.** A migração conserva as tabelas administrativas e seus registros; não execute novamente o script de criação em um banco existente.

1. Faça uma exportação/backup do banco atual e confira se consegue restaurá-la em um banco de teste. O sistema online continuará com os dados atuais até que você publique a atualização.
2. No computador, abra `data-base/script/migracao-001-multi-tenant.sql`. No projeto correto do Supabase, entre em **SQL Editor → New query**, cole o arquivo inteiro e clique em **Run**, uma única vez. O arquivo usa uma transação: se houver erro, investigue antes de continuar. Ele acrescenta os dados operacionais, protege as tabelas novas com RLS e cadastra os planos Básico (R$ 300) e Premium (R$ 500).
3. Confira no **Table Editor** as novas tabelas: `ClienteConta`, `ClienteAssistencia`, `Dispositivo`, `Fornecedor`, `Peca`, `OrdemServico`, `PagamentoOS`, `Lancamento`, `Solicitacao`, `RespostaSolicitacao` e `TokenAssistencia`. Em `PlanoAssinatura`, confira a coluna `Categoria`: `Basico` ou `Premium`. Os planos anteriores ficam como `Basico`, exceto os que já têm “premium” no nome. Revise as categorias com o Master antes de usar as permissões em produção.
4. No PowerShell, entre na pasta da API e confira o empacotamento:

   ```powershell
   Set-Location 'D:\Dev - Falculdade\ergon\back-end'
   wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler deploy --dry-run --secrets-file .env.production'
   ```

   Esse comando prepara `.wrangler/runtime` automaticamente, incluindo somente os módulos usados pela API e as dependências. Scripts de manutenção, testes, configurações privadas e ambientes virtuais ficam fora do pacote. `--dry-run` não publica.

5. Para disponibilizar a API atualizada, execute:

   ```powershell
   wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler deploy --secrets-file .env.production'
   ```

6. Depois do sucesso da API, envie o frontend para a branch de produção configurada no Pages. Mantenha `VITE_API_URL` apontando para o Worker. Aguarde o novo build terminar. Fazer merge entre branches é necessário somente se o Pages acompanha uma branch diferente daquela que contém estas mudanças.
7. Abra o site atualizado. Para administradores, selecione **Administração Ergon**. Para gerentes, técnicos e clientes, selecione **Assistência (gerente, técnico ou cliente)**. O gerente já cadastrado mantém seu email e senha. Se aparecer mais de um vínculo, escolha a assistência desejada.
8. Entre como Master, confira os planos e faça um convite de teste de assistência. Depois, como gerente, convide um técnico, crie uma OS, configure a primeira senha do cliente pelo email, altere o status, conclua a OS e registre o pagamento. Confira a notificação ao cliente e a receita automática. No Básico, fornecedores, lançamentos financeiros, relatórios analíticos e chat devem permanecer bloqueados; no Premium, ficam disponíveis conforme o perfil.
9. Na Cloudflare, abra **ergon-api → Settings → Triggers / Cron Triggers** e confira `0 12 * * *`. O Worker verifica diariamente às 12h UTC (9h de Brasília) se chegou o dia 15 e emite as cobranças ainda não geradas. Confira a execução em **Observability / Logs** e a lista de cobranças; o empacotamento local não valida a execução do Cron na Cloudflare. A configuração segue os [Cron Triggers da Cloudflare](https://developers.cloudflare.com/workers/configuration/cron-triggers/).

### Habilitar IA generativa no chat Premium

O chat já funciona sem serviço externo para consultas diretas sobre OSs, solicitações, estoque e, para gerentes, financeiro do mês. A interface informa quando a resposta vem de consulta direta.

Para habilitar respostas geradas por IA, use uma conta da API OpenAI com faturamento e um modelo autorizado nessa conta. Acrescente ao arquivo privado `back-end/.env.production`:

```dotenv
CHATBOT_API_KEY="SUA_CHAVE_PRIVADA_DA_API_OPENAI"
CHATBOT_MODEL="ID_DO_MODELO_HABILITADO_NA_SUA_CONTA"
```

Substitua os dois valores. Mantenha essas informações no backend, nunca em variáveis `VITE_`. Publique novamente `ergon-api` usando `--secrets-file .env.production`. A chave não deve ser enviada ao chat ou ao GitHub. A integração usa a [API Responses](https://developers.openai.com/api/reference/resources/responses/methods/create), com `store: false`, e envia apenas a pergunta e um resumo dos dados autorizados para o perfil. O técnico não recebe o resumo financeiro. O assistente consulta informações e não altera registros. As chamadas de IA têm cobrança pelo provedor e precisam ser ensaiadas com a chave configurada.

Sem as duas configurações, o chat permanece no modo de consulta direta. A integração externa foi verificada com respostas simuladas; uma resposta real do provedor depende da conta e da chave configuradas.

## Entenda o que será publicado

O Ergon tem três partes, em três lugares:

| Parte | O que faz | Onde fica depois da publicação | Como você envia |
| --- | --- | --- | --- |
| Banco de dados | Guarda administradores, planos, assistências e cobranças | Supabase | Pelo **SQL Editor** no site do Supabase |
| Back-end ou API | Recebe login e pedidos do site; acessa o banco e envia emails | Cloudflare **Workers** | Por um **comando no PowerShell do seu computador** |
| Front-end | Mostra as telas do sistema no navegador | Cloudflare **Pages** | Pelo **site da Cloudflare**, conectado ao GitHub |

```text
Pessoa abre o endereço do Pages
    → o navegador mostra as telas e chama a API no Worker
    → o Worker lê ou grava dados no Supabase
```

**O comando de publicação do back-end é executado no seu computador, mas envia o programa para a Cloudflare.** Quando o comando terminar, a API estará hospedada no Workers. Seu computador poderá ser desligado. Nesta primeira publicação, você não precisa criar um Worker vazio pelo botão **Create** no painel: o comando cria/publica o Worker `ergon-api`.

Para uma instalação nova, use os passos abaixo. Se o Pages, a API e o banco já estão publicados, siga a seção de atualização acima. Verifique a branch configurada no Pages e os arquivos privados que já existem antes de copiar exemplos sobre eles.

### O que deixar aberto

1. Uma aba do navegador com seu projeto no [Supabase](https://supabase.com/dashboard).
2. Uma aba com o [painel Cloudflare](https://dash.cloudflare.com/).
3. Uma janela de **PowerShell** no Windows. Para abri-la, pressione a tecla Windows, digite `PowerShell` e pressione Enter. Sempre que aparecer um bloco marcado `powershell`, copie o comando, cole nessa janela e pressione Enter.

**Nunca envie a senha do banco, a URI completa do banco, `JWT_SECRET` ou a senha SMTP para o GitHub, para o Pages ou em capturas de tela.** Guarde-os em um gerenciador de senhas. `VITE_API_URL` é pública e conterá apenas o endereço da API.

## 1. Confirmar as tabelas e obter o endereço do banco no Supabase

### 1.1. Ver se o projeto e as tabelas estão prontos

1. No navegador, entre no projeto `ergon` no Supabase. Na página inicial, procure **Status: Healthy**. Isso indica que os serviços do projeto iniciaram; ainda não comprova que as tabelas do Ergon foram criadas.
2. No menu esquerdo, abra **Table Editor**. Veja se existem estas sete tabelas: `Administrador`, `PlanoAssinatura`, `AssistenciaTecnica`, `GerenteAssistencia`, `ConviteCadastro`, `RecuperacaoSenha` e `CobrancaAssinatura`.
3. **Se as sete já estiverem lá**, não execute novamente `script-ergon.sql`: vá direto ao passo 1.1b para aplicar ou reaplicar `supabase-hardening.sql` e depois ao passo 1.2. **Se elas ainda não existirem**, faça os dois comandos SQL a seguir, nessa ordem.

### 1.1a. Criar as tabelas, somente se ainda não existirem

1. No PowerShell, abra o primeiro arquivo SQL:

   ```powershell
   notepad 'D:\Dev - Falculdade\ergon\data-base\script\script-ergon.sql'
   ```

2. No Bloco de Notas, pressione `Ctrl+A` para selecionar tudo e `Ctrl+C` para copiar.
3. No navegador, no projeto Supabase, clique em **SQL Editor** no menu esquerdo e depois em **New query** (nova consulta). Clique dentro da área de texto, pressione `Ctrl+V` e confira se o script inteiro foi colado.
4. Clique em **Run**. Espere a execução terminar. Se aparecer erro em vermelho, não continue: copie **apenas o texto do erro**, sem senhas, para investigar. Se terminar sem erro, volte ao **Table Editor** e confirme as sete tabelas.

5. Em um banco novo, execute depois `data-base/script/migracao-001-multi-tenant.sql`, também pelo SQL Editor, uma única vez. Ele acrescenta as tabelas operacionais descritas na seção de atualização. O código atual depende dessa migração.

### 1.1b. Aplicar a proteção das tabelas

Este segundo script deve ser executado **depois** de as tabelas existirem. Se você já o executou antes com sucesso neste projeto, não precisa repeti-lo; se não tiver certeza, pode executá-lo novamente. Os comandos `ENABLE ROW LEVEL SECURITY` e `REVOKE` desse arquivo podem ser reaplicados.

1. No PowerShell, abra o segundo arquivo:

   ```powershell
   notepad 'D:\Dev - Falculdade\ergon\data-base\script\supabase-hardening.sql'
   ```

2. Copie todo o conteúdo com `Ctrl+A` e `Ctrl+C`.
3. No Supabase, volte a **SQL Editor**, abra **New query**, cole e clique em **Run**. Aguarde terminar sem erro. Esse script ativa RLS nas tabelas existentes e remove o acesso delas pela Data API. A API do Ergon acessa o PostgreSQL pela conexão de banco.

### 1.2. Copiar a conexão correta

1. Ainda no Supabase, clique em **Connect**, perto do nome do projeto.
2. Procure **Connection string** e selecione **Transaction pooler**. Copie a **URI** que a tela mostrar. Ela deve começar com `postgresql://`, usar um host `*.pooler.supabase.com` e terminar em `:6543/postgres`. [O Supabase recomenda esse modo para conexões de curta duração](https://supabase.com/docs/guides/database/connecting-to-postgres).
3. A URI contém `[YOUR-DATABASE-PASSWORD]`. Substitua esse trecho pela **senha do banco definida ao criar o projeto**. Não é a senha usada para entrar na sua conta Supabase. Mantenha todo o restante da URI exatamente como veio do painel; o nome do usuário costuma ser `postgres.REFERENCIA_DO_PROJETO`.
4. Se a senha do banco tiver caracteres especiais, codifique **somente a senha** para URL. Exemplo fictício: `G@b4545` vira `G%40b4545` na URI, porque `@` vira `%40`. Outros exemplos: `:` vira `%3A`, `/` vira `%2F`, `#` vira `%23`, `$` vira `%24` e `%` vira `%25`. Não codifique os dois-pontos e barras que separam as partes da própria URI.
5. Guarde essa URI completa em local privado. Você a colocará em `DATABASE_URL` no arquivo privado `.env.production`; o script de criação do primeiro administrador lerá a mesma URI desse arquivo. **Não a coloque no Pages nem no GitHub.**

O script local de criação do Master usa essa URI do pooler e verifica o certificado TLS com a **CA pública do Supabase**, incluída no código. O Worker publicado usa o **Hyperdrive da Cloudflare** para consultar o banco; a URI do pooler continua em `.env.production` para o script local. A CA pública não é uma senha. [O Supabase explica a verificação da CA e do nome do servidor](https://supabase.com/docs/guides/database/connecting-to-postgres#ssl).

**Conferência da etapa 1:** as sete tabelas existem; o segundo script terminou sem erro; você tem a URI do **Transaction pooler** com a senha do banco no lugar do marcador.

## 2. Preparar a API no seu computador

### 2.1. Entender os dois endereços

O Worker da API se chama `ergon-api`, definido em [`back-end/wrangler.jsonc`](back-end/wrangler.jsonc). Depois da publicação, a Cloudflare mostrará seu endereço real, parecido com `https://ergon-api.algum-subdominio.workers.dev`.

O projeto do frontend no Pages poderá se chamar `ergon-web`, com endereço previsto `https://ergon-web.pages.dev`. Use esse nome quando criar o Pages. Se ele não estiver disponível e você escolher outro, corrigirá o endereço no arquivo da API após criar o Pages.

### 2.2. Criar o arquivo privado de configuração

1. Volte ao PowerShell. Cole este comando para entrar na pasta do back-end:

   ```powershell
   Set-Location 'D:\Dev - Falculdade\ergon\back-end'
   ```

2. Digite `Get-Location` e pressione Enter. O resultado deve terminar em `ergon\back-end`. Se aparecer outra pasta, repita o comando anterior.
3. **Somente na primeira vez**, copie o modelo para um arquivo privado e abra-o:

   ```powershell
   Copy-Item dev.vars.example .env.production
   notepad .env.production
   ```

   Quando for atualizar a publicação mais tarde, abra `.env.production` diretamente; não repita `Copy-Item`, pois ele poderia sobrescrever seus valores.

4. No Bloco de Notas, há uma linha por configuração. Substitua o texto **entre aspas** de cada linha. Preserve o nome à esquerda do `=` e as aspas:

   | Linha | Valor que você deve colocar |
   | --- | --- |
   | `DATABASE_URL` | A URI privada do Supabase obtida no passo 1.2. |
   | `JWT_SECRET` | Uma chave aleatória; veja o comando no passo seguinte. Não use uma palavra conhecida. |
   | `FRONTEND_ORIGIN` | `https://ergon-web.pages.dev` se esse for o nome escolhido para o Pages; sem barra final. |
   | `PUBLIC_FRONTEND_URL` | O mesmo endereço do Pages; usado nos links enviados por email. |
   | `MAIL_SERVER` | Host SMTP fornecido pelo seu serviço de envio de email. |
   | `MAIL_PORT` | `587`. |
   | `MAIL_USE_TLS` | `true`. |
   | `MAIL_USERNAME` | Usuário SMTP informado pelo provedor. |
   | `MAIL_PASSWORD` | Senha ou chave SMTP informada pelo provedor. |
   | `MAIL_DEFAULT_SENDER` | Email remetente permitido pelo provedor. |

5. Para gerar `JWT_SECRET`, volte ao PowerShell, cole o comando e pressione Enter:

   ```powershell
   $bytes = New-Object byte[] 48
   $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
   try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
   [Convert]::ToBase64String($bytes)
   ```

   Copie a sequência produzida e coloque-a entre as aspas de `JWT_SECRET`. Ela terá 64 caracteres. Não a publique.
6. **SMTP** é o serviço que envia os convites e links de recuperação. Ele não é preenchido automaticamente pela Cloudflare nem pelo Supabase. Pegue host, usuário, senha e remetente no painel do **seu provedor de email**. A senha SMTP pode ser diferente da senha normal do email. O Worker usa porta 587 com STARTTLS; a porta 25 é bloqueada pela Cloudflare. Se ainda não tiver esse serviço, você pode entender os próximos passos, mas precisará dele para completar e testar o sistema. Não trate valores de exemplo como uma configuração funcional.

   **Exemplo usando Gmail:** as configurações `smtp.gmail.com`, porta `587` e TLS são reais; o endereço e a senha abaixo são marcadores que você deve substituir pelos seus:

   ```text
   MAIL_SERVER="smtp.gmail.com"
   MAIL_PORT="587"
   MAIL_USE_TLS="true"
   MAIL_USERNAME="seu-email@gmail.com"
   MAIL_PASSWORD="COLE_AQUI_SUA_SENHA_DE_APLICATIVO"
   MAIL_DEFAULT_SENDER="seu-email@gmail.com"
   ```

   Em `MAIL_USERNAME` e `MAIL_DEFAULT_SENDER`, use o **mesmo endereço Gmail que você controla**. Em `MAIL_PASSWORD`, use uma **senha de aplicativo do Google de 16 caracteres, sem espaços**, não a senha normal da sua conta. Para criar essa senha, ative a verificação em duas etapas e abra [Senhas de app](https://myaccount.google.com/apppasswords) na sua conta Google. Se perdeu ou digitou algum caractere errado, gere outra senha de aplicativo; não é possível consultar a senha anterior. Algumas contas, especialmente de trabalho ou escola, podem não disponibilizar essa opção. Se usar outro provedor, **não copie o host do Gmail**: pegue os dados SMTP no painel dele. [Configuração SMTP do Gmail](https://support.google.com/mail/answer/7104828) · [Requisitos das senhas de app](https://support.google.com/accounts/answer/185833).
7. Se uma senha SMTP contiver `$`, escreva `\$` no arquivo para evitar que o Wrangler interprete o símbolo como variável. Na senha **dentro da URI do banco**, use a codificação de URL do passo 1.2; `$` vira `%24`.
8. No Bloco de Notas, pressione `Ctrl+S` para salvar e feche a janela. O arquivo `.env.production` não deve ser enviado ao GitHub.

**Conferência da etapa 2:** `Test-Path .env.production` no PowerShell deve responder `True`. O arquivo não pode conter `PROJECT_REF`, `POOLER_HOST`, `smtp.exemplo.com`, `localhost:5173` nem outros valores do modelo.

## 3. Enviar a API para Cloudflare Workers

Você executará os comandos abaixo **no PowerShell**, ainda dentro de `D:\Dev - Falculdade\ergon\back-end`. Eles chamam o Ubuntu/WSL, que já está instalado neste computador. Isso é necessário porque o empacotamento do Python Worker apresentou erro no Windows nativo com o projeto na unidade `D:`. `uv` prepara o ambiente Python; `pywrangler` envia a API à Cloudflare.

### 3.1. Verificar as ferramentas

Cole no PowerShell:

```powershell
wsl --distribution Ubuntu -- bash -lc 'uv --version && node --version'
```

Você deve ver uma versão de `uv` e outra de Node.js. Nesta máquina o comando foi testado e funcionou. Se a janela disser que `wsl` ou `Ubuntu` não existe, pare e verifique a instalação do WSL antes de continuar.

### 3.2. Autorizar seu computador na Cloudflare

Cole este comando no PowerShell:

```powershell
wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler login'
```

Espere. O comando poderá abrir o navegador ou imprimir um link. Se imprimir um link, abra-o no navegador. Entre na **mesma conta Cloudflare** em que você quer hospedar o Ergon e aceite a autorização do Wrangler. Volte ao PowerShell e aguarde a confirmação de login. Isso autoriza o programa a publicar na sua conta; ainda não publica o Ergon.

### 3.2.1. Conexão do Worker com o Supabase

Nesta conta Cloudflare, a configuração **Hyperdrive `ergon-db` já foi criada** e ligada ao Worker em [`back-end/wrangler.jsonc`](back-end/wrangler.jsonc). Ela usa a conexão direta do Supabase, TLS com verificação do certificado e consultas sem cache. **Não precisa criar outra configuração nem alterar o identificador para repetir o deploy nesta conta.** O `DATABASE_URL` em `.env.production` continua necessário para criar o Master no seu computador.

Se publicar este repositório em **outra conta Cloudflare**, o identificador atual do Hyperdrive não funcionará lá. Crie uma configuração Hyperdrive nessa conta com a conexão **Direct connection** do Supabase e a CA do banco, desative o cache de consultas, e substitua o `id` em `wrangler.jsonc` antes do deploy. [Guia oficial da Cloudflare para Supabase e Hyperdrive](https://developers.cloudflare.com/hyperdrive/examples/connect-to-postgres/postgres-database-providers/supabase/). O [plano gratuito inclui até 100.000 consultas Hyperdrive por dia](https://developers.cloudflare.com/hyperdrive/platform/pricing/).

### 3.2.2. Publicar o Worker privado de email

O Ergon usa um segundo Worker, **`ergon-mailer`**, para enviar emails pelo Gmail. Ele **não tem endereço público**: a API `ergon-api` o chama por uma ligação interna da Cloudflare. Nesta conta, ele já está publicado. Em uma instalação nova ou depois de alterar a senha de aplicativo do Gmail, recrie seu arquivo privado e publique-o pelo PowerShell, ainda em `back-end`:

```powershell
$linhas = Get-Content -LiteralPath '.env.production'
$nomes = @('MAIL_SERVER', 'MAIL_USERNAME', 'MAIL_PASSWORD', 'MAIL_DEFAULT_SENDER')
$configEmail = foreach ($nome in $nomes) {
    $linha = $linhas | Where-Object { $_ -like "$nome=*" } | Select-Object -First 1
    if (-not $linha) { throw "Configuração ausente: $nome" }
    $linha
}
$configEmail += 'MAIL_PORT="587"'
$destino = Join-Path (Get-Location).Path 'mailer-worker\.env.production'
[System.IO.File]::WriteAllText($destino, (($configEmail -join "`n") + "`n"), [System.Text.UTF8Encoding]::new($false))
Set-Location mailer-worker
wsl --distribution Ubuntu -- bash -lc 'npx --yes wrangler deploy --secrets-file .env.production'
Set-Location ..
```

O comando copia **somente** as cinco configurações de email para o arquivo privado do `ergon-mailer`, ignorado pelo Git. Não mostre esses arquivos em capturas de tela. Procure `Uploaded ergon-mailer` no final; `No targets deployed` é esperado porque o Worker é acessível apenas pela ligação interna. [A Cloudflare explica as ligações internas entre Workers](https://developers.cloudflare.com/workers/runtime-apis/bindings/service-bindings/).

### 3.3. Conferir o pacote e publicar

Primeiro, mande preparar o pacote **sem enviar** para a Cloudflare:

```powershell
wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler deploy --dry-run --secrets-file .env.production'
```

A primeira execução pode demorar porque instala componentes Python. Espere a conclusão. Se aparecer erro, não execute o próximo comando: leia as últimas linhas. Se o empacotamento terminar, faça a publicação real:

```powershell
wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler deploy --secrets-file .env.production'
```

Esse segundo comando envia **o código Python e os valores privados de `.env.production`** e liga o Hyperdrive e o `ergon-mailer` configurados em `wrangler.jsonc`. Publique o `ergon-mailer` primeiro, conforme o passo 3.2.2. Se for perguntado sobre criar/ativar o subdomínio `workers.dev`, siga a instrução mostrada. No final, procure a URL HTTPS do Worker, parecida com `https://ergon-api.algum-subdominio.workers.dev`, e **guarde-a**. Não invente o subdomínio: copie o que apareceu. O nome `ergon-api` vem da configuração do projeto. Você poderá ver o Worker depois no painel **Workers & Pages** da Cloudflare, mas não precisa clicar em **Create** para criá-lo manualmente.

### 3.4. Ver se a API respondeu

No PowerShell, copie e execute **esta única linha**, sem alterar nada e sem acrescentar `\` ou `:` no final:

```powershell
Invoke-RestMethod 'https://ergon-api.gabrielfelix099.workers.dev/api/health'
```

O resultado esperado é `status: ok`. Esse endereço é o que apareceu no seu deploy do Worker. Isso prova que a API está acessível, mas **ainda não prova** que o banco e o envio de email funcionam. Se não responder, confira o resultado do deploy e os logs do Worker no painel Cloudflare.

**Conferência da etapa 3:** você anotou a URL real do Worker e `/api/health` respondeu `status: ok`.

## 4. Criar o primeiro usuário Master no banco

O sistema não tem uma página pública para criar o primeiro administrador. Por isso, um pequeno programa do projeto cria esse usuário **uma única vez** diretamente no Supabase. Esse programa roda no seu computador; o usuário criado fica salvo no banco online.

No PowerShell, ainda em `back-end`, cole o bloco inteiro abaixo. Ele lê `DATABASE_URL` do mesmo `.env.production` usado no deploy do Worker, **sem mostrar a URI na tela**. Você só precisará digitar nome, email, celular e uma senha inicial de **8 a 12 caracteres** com maiúscula, minúscula, número e caractere especial. Ao final, o bloco limpa as variáveis temporárias do terminal.

```powershell
$WSLENVAnterior = $env:WSLENV
$linhaDB = Get-Content -LiteralPath '.env.production' | Where-Object { $_ -like 'DATABASE_URL=*' } | Select-Object -First 1
if (-not $linhaDB) { throw 'DATABASE_URL não foi encontrada em .env.production.' }
$valorDB = $linhaDB.Substring('DATABASE_URL='.Length).Trim().Trim('"')
if (-not $valorDB.StartsWith('postgresql://') -or $valorDB.Contains('PROJECT_REF') -or $valorDB.Contains('POOLER_HOST')) { throw 'Revise DATABASE_URL em .env.production; a URI do Supabase está ausente ou ainda é um exemplo.' }
$env:DATABASE_URL = $valorDB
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
    Remove-Variable linhaDB, valorDB -ErrorAction SilentlyContinue
    if ($null -eq $WSLENVAnterior) { Remove-Item Env:WSLENV -ErrorAction SilentlyContinue } else { $env:WSLENV = $WSLENVAnterior }
}
```

Procure a mensagem `Administrador Master inicial criado`. Se o programa disser que **já existe um administrador**, não repita a criação: esse passo já foi feito. Se aparecer erro de conexão, confirme a URI do banco em `.env.production` e consulte em **Supabase → Connect** a conexão indicada para a sua rede. Não copie a URI para mensagens ou capturas de tela. Guarde o email e a senha do Master: serão usados no teste final.

Se o Master já existe, mas você perdeu a senha e o envio de email ainda não funciona, pode redefini-la **no seu computador** com:

```powershell
wsl --distribution Ubuntu -- bash -lc 'uv run python reset_master_password.py'
```

O programa lê a URI privada de `.env.production`, pede o **email cadastrado do Master** e a nova senha duas vezes, sem mostrá-la no terminal. Use de 8 a 12 caracteres com maiúscula, minúscula, número e caractere especial. Ele atualiza apenas o Master ativo desse email e encerra as sessões anteriores. Procure `Senha do Master atualizada`; depois entre de novo no Pages. Não coloque a senha na linha de comando.

Se o Master foi criado com a versão antiga do projeto e a senha correta não entra no Worker, faça **uma redefinição de senha** pelo email ou pelo comando local acima. A versão antiga criava hashes com 600.000 iterações, que o WebCrypto do Worker não consegue verificar; a versão atual usa 100.000. Depois da redefinição, a nova senha funciona no Worker. Não é necessário criar outro Master.

## 5. Publicar as telas no Cloudflare Pages

Agora a API já tem uma URL. O Pages precisa dessa URL para que os botões da interface chamem a API correta.

### 5.1. Conferir o GitHub

O código do projeto **já está** na branch `prototipo-local-sistema-ergon` do repositório `gabriel-felix-dev/ergon` no GitHub. Você **não precisa fazer merge com `main`** para esta publicação. Escolha `prototipo-local-sistema-ergon` como branch de produção no Pages. A `main` ainda não contém a versão atual do sistema.

Se você fizer novas alterações no código antes de configurar o Pages, envie-as ao GitHub com commit e push. Mudanças que estão apenas no seu computador não serão lidas pelo Pages.

### 5.2. Criar o projeto Pages pelo site da Cloudflare

1. No navegador, abra o [painel Cloudflare](https://dash.cloudflare.com/) e escolha a mesma conta usada no login do Wrangler.
2. No menu da esquerda, clique em **Workers & Pages**. Essa área contém os dois produtos.
3. Clique em **Create** ou **Create application**.
4. Na tela mostrada anteriormente, há um botão grande **Continue with GitHub** no centro e um link menor **Continue to Pages** no rodapé. **Clique em `Continue to Pages`** para criar o frontend no Pages. O botão central inicia outro fluxo de criação de app/Worker.
5. Na tela seguinte, escolha **Import an existing Git repository** ou **Connect to Git**. Escolha **GitHub**. Se a Cloudflare pedir autorização, entre no GitHub e permita acesso ao repositório `gabriel-felix-dev/ergon`.
6. Selecione o repositório **`gabriel-felix-dev/ergon`**. Se não aparecer, verifique a conta GitHub escolhida e a permissão concedida à integração. Clique em **Begin setup** ou equivalente.

### 5.3. Preencher a configuração do build

Na tela de configuração, preencha os campos assim:

| Campo no Pages | Digite ou selecione |
| --- | --- |
| **Project name** | `ergon-web`, se estiver livre. Anote o nome realmente aceito. |
| **Production branch** | `prototipo-local-sistema-ergon` |
| **Framework preset** | `React (Vite)` |
| **Root directory / Path** | `front-end` |
| **Build command** | `npm run build` |
| **Build output directory** | `dist` |

`Root directory` diz ao Pages onde está o frontend dentro do repositório. `Build command` prepara os arquivos do site. `Build output directory` aponta para a pasta criada pelo build. A [documentação do Pages](https://developers.cloudflare.com/pages/get-started/git-integration/) explica esses campos.

**Antes de clicar em Save and Deploy**, procure **Environment variables**, **Variables and Secrets** ou a seção avançada equivalente. Adicione a variável abaixo ao ambiente **Production**:

```text
Nome:  VITE_API_URL
Valor: URL real do Worker anotada no passo 3.3
```

Por exemplo, se o deploy mostrou `https://ergon-api.exemplo.workers.dev`, coloque exatamente isso em **Valor**. Não coloque `/api` no final, não coloque barra final e **não coloque a URI do Supabase**. Se houver uma opção de versão do Node ou se o build reclamar do Node, adicione também `NODE_VERSION` com valor `22`. O build deste projeto falha de propósito se `VITE_API_URL` estiver ausente.

### 5.4. Iniciar e conferir o Pages

1. Clique em **Save and Deploy**. O Pages instalará as dependências do frontend, executará `npm run build` e publicará os arquivos de `dist`. Espere aparecer um status de sucesso. Se falhar, abra o **build log** e leia as últimas linhas.
2. Copie a URL exibida pelo Pages, parecida com `https://ergon-web.pages.dev`, e abra-a em outra aba. A página de login deve aparecer. **Guarde a URL real do Pages.**
3. Se o nome aceito pelo Pages foi diferente de `ergon-web`, a API ainda espera a origem antiga. No PowerShell, volte à pasta `back-end` se necessário:

   ```powershell
   Set-Location 'D:\Dev - Falculdade\ergon\back-end'
   notepad .env.production
   ```

   Troque `FRONTEND_ORIGIN` e `PUBLIC_FRONTEND_URL` pela **URL real** do Pages, sem barra final. Salve com `Ctrl+S`, feche o Bloco de Notas e publique o Worker novamente:

   ```powershell
   wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler deploy --secrets-file .env.production'
   ```

   Esse segundo deploy sincroniza as URLs usadas pelo CORS e pelos links de email.

**Conferência da etapa 5:** o deploy do Pages terminou com sucesso, a página de login abre e `VITE_API_URL` contém a URL do Worker.

## 6. Verificar se o sistema inteiro funciona

1. Na página de login do Pages, use o email e a senha do Master criados no passo 4. Se conseguir entrar, o navegador chamou o Worker, o Worker validou o usuário no Supabase e o CORS permitiu a chamada.
2. Crie um plano de teste pela interface. Atualize a página e confira que o plano continua lá: isso testa a gravação no banco.
3. Faça um convite de teste para um email **seu**. Abra a caixa de entrada e a pasta de spam. O link recebido deve começar com a URL real do Pages. Teste também a recuperação de senha: use a nova senha e confirme que consegue entrar. Cada novo pedido invalida os links anteriores; use sempre o email mais recente dentro de 30 minutos. **Não compartilhe capturas que mostrem a URL inteira do link**, pois ela contém o token. Isso verifica o serviço SMTP; o endpoint `/api/health` não testa email.
4. No Supabase, abra **Table Editor** e confirme que os registros criados aparecem nas tabelas correspondentes. Não rode os testes automatizados de integração contra esse banco: eles limpam tabelas do banco de teste.

### Se algo der errado

| O que você vê | O que conferir |
| --- | --- |
| O build do Pages falha | **Pages → Deployments → build log**. Confira `front-end`, `npm run build`, `dist` e `VITE_API_URL`. |
| A página abre, mas o login não funciona | Pressione `F12` no navegador, abra **Network/Rede** e veja se a chamada vai para a URL do Worker. Confira `VITE_API_URL` no Pages e faça novo deploy após mudar a variável. Se o Master foi criado antes da correção de PBKDF2, redefina a senha uma vez pelo email ou pelo comando local do passo 4. |
| Erro de **CORS** | `FRONTEND_ORIGIN` no `.env.production` deve ser exatamente o início da URL aberta no navegador: `https://` e o mesmo subdomínio, sem barra final. Salve e publique novamente o Worker. |
| Erro `500` ou `503` ao consultar dados | Confira o estado do banco no Supabase, a configuração **Hyperdrive `ergon-db`** e os **logs do Worker** na Cloudflare. No computador, confira também a URI `DATABASE_URL` se a criação do Master falhar. `/api/health` pode continuar respondendo mesmo com o banco desconectado. |
| Emails não chegam | Confira `MAIL_SERVER`, usuário, senha de aplicativo do Gmail com **16 caracteres sem espaços**, porta `587` e remetente permitido. Refaça o passo **3.2.2** para publicar a senha nova no `ergon-mailer`. Confira os logs dos Workers `ergon-api` e `ergon-mailer`; só salvar `.env.production` não atualiza os segredos online. |
| Erro `1102` ou limite de CPU | O [Workers Free permite 10 ms de CPU por requisição](https://developers.cloudflare.com/workers/platform/limits/). A autenticação usa PBKDF2 e pode exceder o limite. Confira os logs; se acontecer, avalie Workers Paid antes de depender do sistema na apresentação. |

**O sistema só está validado quando login, gravação no banco e envio de email funcionarem.** `/api/health` e o empacotamento local não verificam essas integrações; faça os testes reais descritos acima.

## 7. Continuar desenvolvendo com o sistema online

- **Alterou apenas o frontend?** Faça commit e `git push` para a branch de produção escolhida no Pages. O Pages fará um novo build automaticamente. Você pode mudar a branch de produção depois em **Pages → Settings → Build → Branch control**; a troca não faz merge de código.
- **Alterou o back-end?** No PowerShell, entre em `back-end` e repita `wsl --distribution Ubuntu -- bash -lc 'uv run pywrangler deploy --secrets-file .env.production'`. Fazer apenas `git push` não atualiza esse Worker no fluxo deste guia.
- **Alterou o envio de email ou a senha de aplicativo?** Na pasta `back-end`, repita o passo **3.2.2** para atualizar o Worker privado `ergon-mailer`. Se mudar o remetente ou a URL do frontend, publique também `ergon-api`.
- **Alterou os dois?** Aplique primeiro qualquer migração necessária, publique a API e depois envie o frontend à branch do Pages. Se mudar a URL do Worker, atualize `VITE_API_URL` no Pages e faça um novo deploy do Pages.
- **Alterou o esquema do banco?** Prepare uma migração SQL específica e uma exportação/backup antes de aplicá-la. **Não execute `script-ergon.sql` novamente em produção.** O plano Free do Supabase não fornece backups automáticos para download; uma exportação com `pg_dump` ou um plano com backups precisa ser planejado antes de mudanças estruturais.
- O projeto Free do Supabase [pode pausar após baixa atividade](https://supabase.com/docs/guides/platform/free-project-pausing). Entre no sistema e faça um teste completo antes da apresentação de **10/12**; se estiver pausado, abra o projeto no painel Supabase e use **Resume project**.
- A emissão mensal usa o Cron Trigger diário do Worker, a partir do dia 15, e também pode ser acionada ao abrir as telas administrativas. Confira a presença do gatilho e seus logs depois da publicação. O comando local `generate_charges.py` continua disponível para manutenção.
- Os links de **preview** do Pages usam outro subdomínio. Para testar previews com a API sem afetar a produção, crie Worker e banco de teste próprios e configure a origem correspondente.

## Resumo dos endereços que você deve guardar

| Endereço ou informação | De onde vem | É público? |
| --- | --- | --- |
| URI do banco (`DATABASE_URL`) | Supabase → Connect → Transaction pooler, com senha do banco | **Não** |
| URL do Worker | Resultado de `pywrangler deploy` | Sim |
| URL do Pages | Resultado do primeiro deploy do Pages | Sim |
| Email e senha do Master | Informados no passo 4 | **Não** |

## Documentação oficial para consultar se uma tela mudar

- [Supabase: conexões PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres) e [proteção da Data API](https://supabase.com/docs/guides/api/securing-your-api)
- [Cloudflare: Python Workers e `pywrangler`](https://developers.cloudflare.com/workers/languages/python/packages/) e [secrets do Worker](https://developers.cloudflare.com/workers/configuration/secrets/)
- [Cloudflare Pages: conectar GitHub](https://developers.cloudflare.com/pages/configuration/git-integration/github-integration/) e [configurar o build](https://developers.cloudflare.com/pages/get-started/git-integration/)
