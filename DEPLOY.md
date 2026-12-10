# Ergon: executar e publicar pelo Manjaro Linux

Este guia usa o terminal do Manjaro, com Bash ou Zsh, e o caminho deste projeto na sua máquina. Os comandos de publicação são executados no Linux e enviam o sistema para Supabase e Cloudflare; depois da publicação, seu computador pode ser desligado.

- Para **publicar na internet**, siga as seções 1 a 8.
- Para **usar apenas na sua máquina**, siga a seção 1 e depois a seção 9.
- Para **atualizar uma publicação existente**, prepare as ferramentas da seção 1 e siga a seção 8. Preserve os arquivos privados e os recursos que já existem na sua conta.

Execute um bloco por vez e confira o resultado antes de continuar. Os comandos `sudo pacman` instalam pacotes e atualizam o Manjaro; os comandos `deploy` alteram os serviços online. Este documento não executa essas ações automaticamente.

## 1. Preparar o Manjaro

### 1.1. Instalar as ferramentas

Abra o terminal e execute:

```bash
sudo pacman -Syu --needed git curl nano python uv nodejs-lts-jod npm
```

Isso instala Python, uv e Node.js 22 LTS com npm. Se o Pacman informar conflito com outro pacote Node.js, confira a versão instalada antes de aceitar uma substituição. O [Vite](https://vite.dev/guide/) exige Node.js 20.19+ ou 22.12+; este roteiro usa **22.12 ou superior da linha 22**. Python deve ser **3.12 ou superior**.

Confira:

```bash
python --version
uv --version
node --version
npm --version
```

A instalação com `-Syu` acompanha a atualização completa recomendada para evitar atualizações parciais no [Manjaro](https://wiki.manjaro.org/index.php?title=Pacman_Overview/en). Não use `sudo pip install` para instalar as dependências do projeto: o uv prepara um ambiente virtual.

### 1.2. Entrar no repositório

```bash
cd '/home/gabriel-felix/Repositórios/Repositorios-Faculdade/ergon'
pwd
git status --short
git branch --show-current
```

Se você mover o projeto, ajuste esse caminho nos próximos comandos. As aspas permitem caminhos com espaços e acentos. Confira a branch que contém a versão que pretende publicar; o Pages deverá acompanhar essa mesma versão no GitHub.

### 1.3. Preparar as dependências

```bash
cd '/home/gabriel-felix/Repositórios/Repositorios-Faculdade/ergon/back-end'
uv sync --locked
cd ../front-end
npm ci
npm run build
cd ..
```

O uv usa `back-end/pyproject.toml` e `back-end/uv.lock`; o npm usa `front-end/package-lock.json`. A primeira execução precisa de internet. Se um arquivo de lock for recusado, confira a mensagem e a branch utilizada antes de tentar regenerá-lo. O build acima verifica a compilação das telas; ainda não testa banco ou email.

## 2. Entender a publicação

| Componente | Hospedagem | Configuração neste repositório |
| --- | --- | --- |
| PostgreSQL | Supabase | `data-base/script/` |
| API Flask em Python | Cloudflare Worker `ergon-api` | `back-end/wrangler.jsonc` |
| Envio SMTP | Worker privado `ergon-mailer` | `back-end/mailer-worker/wrangler.jsonc` |
| Interface React/Vite | Cloudflare Pages | `front-end/` |

O navegador abre o Pages, chama a API e a API acessa o Supabase por **Hyperdrive**. Os emails saem pelo Worker privado, chamado pelo binding `MAILER`.

Abra no navegador o [Supabase](https://supabase.com/dashboard) e o [painel Cloudflare](https://dash.cloudflare.com/). Use a conta que contém seus recursos existentes, se já publicou o projeto.

Nunca envie `.env.production`, a URI do banco, senha SMTP, chave de IA ou senha do Master ao GitHub. Os arquivos `.env*` privados já são ignorados pelo `.gitignore`. Variáveis `VITE_` ficam visíveis no navegador e devem conter apenas valores públicos.

## 3. Preparar o banco no Supabase

### 3.1. Criar ou atualizar o esquema

No projeto correto do Supabase, abra **SQL Editor**. Você pode abrir os arquivos pelo editor gráfico da sua máquina ou consultá-los no terminal com `less`, a partir da raiz do repositório:

```bash
less data-base/script/script-ergon.sql
less data-base/script/migracao-001-multi-tenant.sql
less data-base/script/supabase-hardening.sql
```

Pressione `q` para sair do `less`. No editor gráfico, copie o conteúdo inteiro do arquivo para uma consulta no SQL Editor e execute **um arquivo por vez**.

| Estado do banco | O que executar, nesta ordem |
| --- | --- |
| Banco novo e vazio | `script-ergon.sql`, `migracao-001-multi-tenant.sql`, `migracao-002-os-pecas-conclusao.sql`, `migracao-003-preco-unitario-os.sql`, `migracao-004-preco-cadastro-peca.sql`, `migracao-005-cobranca-soft-delete.sql`, `migracao-006-servicos.sql`, `migracao-007-exclusao-periodo-cobrancas.sql`, `migracao-008-exclusao-cobrancas-selecionadas.sql`, `migracao-009-cobrancas-avulsas-complemento.sql`, `migracao-010-reemissao-periodo-cobrancas.sql`, `migracao-011-descricao-planos.sql`, `supabase-hardening.sql` |
| Já tem as tabelas administrativas, sem a operação multi-tenant | Faça backup e aplique as migrações 001, 002, 003, 004, 005, 006, 007, 008, 009, 010 e 011 uma única vez cada, nessa ordem; aplique também o hardening se ainda não foi aplicado. |
| Já tem a migração 001 | Faça backup e aplique `migracao-002-os-pecas-conclusao.sql` uma vez, antes de publicar a API atual. Se a tabela `OrdemServicoPeca` já existe, a migração 002 já foi aplicada. Aplique então a migração 003, uma vez, para adicionar `ValorUnitario`. Aplique a migração 004 se o cadastro `Peca` ainda não tiver `ValorUnitario`. Aplique em seguida a migração 005, se `CobrancaAssinatura.Ativo` ainda não existir, antes da API nova. |

Aplique `migracao-006-servicos.sql` uma vez, após a 005 e antes desta API. Ela cria o catálogo e os vínculos de serviços, adiciona `OrdemServico.ValorServico` com zero nos registros existentes e mantém valores antigos, pagamentos, receitas e estoques. Os novos serviços serão cobrados além das peças e da mão de obra.

Aplique também `migracao-007-exclusao-periodo-cobrancas.sql` antes da API que permite excluir cobranças por período. Ela é idempotente, cria somente o controle de competências excluídas e suas restrições de acesso; não modifica nem exclui cobranças existentes. A exclusão definitiva só ocorre quando o Master confirma a competência na interface, e é bloqueada se qualquer cobrança do período estiver paga.

Antes desta API, aplique `migracao-008-exclusao-cobrancas-selecionadas.sql`. Ela é idempotente, cria somente o controle das cobranças removidas por assistência/competência e não altera cobranças existentes. Faça backup antes da migração. A nova seleção na Lista de pagamentos é exclusiva do Master; preserva as pagas e não substitui a exclusão total por período.

A migração `migracao-009-cobrancas-avulsas-complemento.sql` acrescenta os campos de cobrança, o controle de requisições avulsas e a unicidade parcial das mensalidades. Faça backup e publique a API compatível com esse índice junto da migração; valores, pagamentos e competências existentes são preservados. A criação de avulsas foi removida; os dados históricos permanecem consultáveis.

**Não execute `script-ergon.sql` em banco existente.** A migração 001 usa uma transação e não deve ser repetida depois do sucesso. O hardening pode ser reaplicado no Supabase. Faça backup antes de modificar um banco com dados.

Confira as tabelas administrativas, como `Administrador`, `PlanoAssinatura` e `AssistenciaTecnica`, e operacionais, como `ClienteConta`, `ClienteAssistencia`, `Dispositivo`, `Peca`, `OrdemServico`, `PagamentoOS` e `Lancamento` e `OrdemServicoPeca`. A migração também cadastra os planos Básico e Premium. Revise preços e categorias pela conta Master.

### 3.2. Obter a conexão para os scripts locais

No Supabase, abra **Connect → Transaction pooler** e copie a URI PostgreSQL exibida. Ela costuma usar porta `6543` e usuário `postgres.REFERENCIA_DO_PROJETO`. Substitua o marcador da senha pela senha **do banco**.

Codifique caracteres especiais somente na senha da URI: `@` vira `%40`, `$` vira `%24`, `#` vira `%23` e `%` vira `%25`. Preserve o host e o usuário fornecidos pelo painel. Guarde a URI no arquivo privado da próxima seção.

Essa URI será usada no computador para criar ou recuperar o Master. No Worker, o código dá preferência ao binding Hyperdrive. Veja as [formas de conexão do Supabase](https://supabase.com/docs/guides/database/connecting-to-postgres).

## 4. Configurar os segredos da API

Entre na pasta da API e copie o modelo **somente se o arquivo privado ainda não existir**:

```bash
cd '/home/gabriel-felix/Repositórios/Repositorios-Faculdade/ergon/back-end'
cp -n dev.vars.example .env.production
chmod 600 .env.production
nano .env.production
```

`cp -n` preserva um arquivo existente. No nano, salve com `Ctrl+O`, confirme com Enter e saia com `Ctrl+X`. Na próxima atualização, abra diretamente `nano .env.production`.

Preencha os valores:

| Variável | Valor de produção |
| --- | --- |
| `DATABASE_URL` | URI privada do Transaction pooler do Supabase. |
| `JWT_SECRET` | Chave aleatória de pelo menos 32 caracteres. |
| `FRONTEND_ORIGIN` | URL HTTPS real ou prevista do Pages, sem barra final. |
| `PUBLIC_FRONTEND_URL` | A mesma URL do Pages, usada nos links de email. |
| `MAIL_SERVER` | Host do provedor SMTP. |
| `MAIL_PORT` | `587` para o Worker de email atual. |
| `MAIL_USE_TLS` | `true`. |
| `MAIL_USERNAME` | Usuário SMTP. |
| `MAIL_PASSWORD` | Senha ou senha de aplicativo do provedor. |
| `MAIL_DEFAULT_SENDER` | Remetente autorizado pelo provedor. |

Gere a chave e copie o resultado para `JWT_SECRET` no arquivo:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Exemplo de URLs, se o projeto Pages escolhido for `ergon-web`:

```dotenv
FRONTEND_ORIGIN="https://ergon-web.pages.dev"
PUBLIC_FRONTEND_URL="https://ergon-web.pages.dev"
```

Para Gmail, use `smtp.gmail.com`, porta `587`, seu email como usuário e remetente e uma **senha de aplicativo**, obtida com verificação em duas etapas habilitada. Confira os [requisitos do Google](https://support.google.com/accounts/answer/185833). Não use a senha normal da conta.

Preserve uma configuração dotenv por linha, sem prefixo `export`. Se uma senha SMTP contiver `$`, escape como `\$` dentro das aspas duplas para o leitor de dotenv. Na URI do banco, use a codificação percentual descrita anteriormente. Não execute `source .env.production`: os comandos deste guia leem o arquivo sem tratá-lo como programa de shell.

O chat Premium já funciona com consultas diretas. Para habilitar a integração de IA existente, acrescente `CHATBOT_API_KEY` e `CHATBOT_MODEL` com valores válidos da sua conta e publique novamente a API. Mantenha a chave no backend. A chamada real e seu faturamento dependem do provedor configurado.

## 5. Publicar os Workers

### 5.1. Entrar na Cloudflare

Na pasta `back-end`:

```bash
uv run pywrangler login
uv run pywrangler whoami
```

Autorize pelo navegador e confira a conta retornada. O [pywrangler](https://developers.cloudflare.com/workers/languages/python/packages/) usa o ambiente do projeto para empacotar os módulos Python.

### 5.2. Conferir o Hyperdrive

Abra a configuração local:

```bash
nano wrangler.jsonc
```

Ela contém um binding `HYPERDRIVE` com um identificador já preenchido. No painel Cloudflare, confira se esse recurso existe **na conta em que você acabou de entrar** e aponta para seu Supabase. O identificador no repositório não comprova a existência do recurso na conta atual.

Se estiver usando a conta e o recurso originais, preserve o ID. Em outra conta, crie uma configuração Hyperdrive pelo painel, usando a **Direct connection** do Supabase, configure TLS com verificação do certificado/CA e desative o cache de consultas para os dados transacionais. Substitua somente o `id` do binding pelo identificador criado. Siga o [guia Supabase com Hyperdrive](https://developers.cloudflare.com/hyperdrive/examples/connect-to-postgres/postgres-database-providers/supabase/) para as opções atuais do painel.

Mantenha o nome do binding `HYPERDRIVE`, usado em `back-end/db.py`. Não cole senhas no `wrangler.jsonc`.

A configuração `placement.region` em `wrangler.jsonc` usa `aws:ca-central-1`, a região do Supabase identificada no host do pooler de produção. Ela orienta a Cloudflare a executar a API perto do banco. Ao trocar a região do banco do Hyperdrive, atualize também esse campo. O cache de consultas do Hyperdrive permanece desativado; a reutilização temporária de dados da navegação acontece na memória de cada sessão do navegador.

### 5.3. Publicar primeiro o Worker privado de email

Ainda em `back-end`, execute este bloco inteiro. Ele copia somente os cinco valores SMTP, sem imprimi-los:

```bash
python - <<'PY'
from pathlib import Path
import os

keys = ('MAIL_SERVER', 'MAIL_PORT', 'MAIL_USERNAME', 'MAIL_PASSWORD', 'MAIL_DEFAULT_SENDER')
values = {}
for line in Path('.env.production').read_text(encoding='utf-8').splitlines():
    name, separator, value = line.partition('=')
    if separator and name in keys:
        values[name] = value
missing = [key for key in keys if not values.get(key)]
if missing:
    raise SystemExit('Configurações ausentes: ' + ', '.join(missing))
target = Path('mailer-worker/.env.production')
# Abre com permissão privada desde a criação.
fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w', encoding='utf-8') as output:
    output.write('\n'.join(f'{key}={values[key]}' for key in keys) + '\n')
target.chmod(0o600)
print('Arquivo privado de email preparado.')
PY
```

Se terminou sem erro, publique:

```bash
cd mailer-worker
npx --yes wrangler deploy --secrets-file .env.production
cd ..
```

O comando pode baixar o Wrangler na primeira execução. Confira o sucesso de `ergon-mailer`. Ele não possui URL pública, conforme `workers_dev: false`; é chamado internamente pela API. Essa comunicação usa um [service binding](https://developers.cloudflare.com/workers/runtime-apis/bindings/service-bindings/).

### 5.4. Conferir o pacote e publicar a API

Dentro de `back-end`, primeiro prepare o pacote sem publicar:

```bash
uv run pywrangler deploy --dry-run --secrets-file .env.production
```

Se terminar com sucesso, publique:

```bash
uv run pywrangler deploy --secrets-file .env.production
```

O build executa `prepare_worker.py` e prepara `.wrangler/runtime`. Os testes e arquivos privados não fazem parte dos módulos da aplicação empacotados. O deploy envia os segredos indicados em `.env.production` para o Worker e associa os bindings de `wrangler.jsonc`.

Copie a URL HTTPS real mostrada no resultado. Para conferir a resposta, substitua o endereço de exemplo abaixo:

```bash
curl --fail --show-error 'https://ergon-api.SEUSUBDOMINIO.workers.dev/api/health'
```

A resposta esperada é `{"status":"ok"}`. Esse endpoint verifica a resposta da API; a integração com banco e email será conferida pela interface.

## 6. Criar ou recuperar o Master

### 6.1. Criar o primeiro administrador

Execute somente se o banco ainda não tiver um administrador. Na pasta `back-end`, o bloco lê a URI do arquivo privado e pede os dados sem incluir a senha no histórico do terminal:

```bash
uv run python -c '
import os
from getpass import getpass
from reset_master_password import database_url_from_private_file
from bootstrap_master import main

os.environ["DATABASE_URL"] = database_url_from_private_file()
os.environ["ADMIN_MASTER_NAME"] = input("Nome do Master: ").strip()
os.environ["ADMIN_MASTER_EMAIL"] = input("Email do Master: ").strip()
os.environ["ADMIN_MASTER_CELULAR"] = input("Celular do Master: ").strip()
os.environ["ADMIN_MASTER_PASSWORD"] = getpass("Senha inicial do Master: ")
main()
'
```

A senha deve ter **8 a 12 caracteres**, com maiúscula, minúscula, número e caractere especial. Confira `Administrador Master inicial criado`. Se o programa informar que já existe um administrador, use a conta existente.

### 6.2. Recuperar um Master existente

Se perdeu a senha e ainda não consegue receber emails:

```bash
uv run python reset_master_password.py
```

O programa lê `.env.production`, pede o email do Master ativo e a nova senha duas vezes. Ele invalida as sessões anteriores. Se a conta foi criada por uma versão antiga cujo hash não funciona no Worker, redefina a senha uma vez pelo comando ou pelo email.

## 7. Publicar o frontend e validar

### 7.1. Configurar o Cloudflare Pages

O Pages lê o código enviado ao GitHub. Confira se a branch escolhida contém a versão desejada; alterações apenas locais precisam de commit e push para entrar no build online.

No painel Cloudflare, abra **Workers & Pages**, escolha a criação de um projeto **Pages** e conecte o repositório GitHub do Ergon. Selecione:

| Campo | Valor |
| --- | --- |
| Nome do projeto | `ergon-web`, se disponível, ou outro nome escolhido. |
| Branch de produção | A branch do GitHub que contém a versão a publicar. |
| Framework | React / Vite. |
| Diretório raiz | `front-end` |
| Comando de build | `npm run build` |
| Diretório de saída | `dist` |
| Variável `VITE_API_URL` no ambiente Production | URL HTTPS real de `ergon-api`, sem `/api` e sem barra final. |
| Variável `NODE_VERSION` | `22` |

Confira a [configuração de build do Pages](https://developers.cloudflare.com/pages/get-started/git-integration/). Inicie o deploy e aguarde o sucesso. Anote a URL real do Pages.

Se a URL for diferente da configurada na seção 4, edite `FRONTEND_ORIGIN` e `PUBLIC_FRONTEND_URL` em `back-end/.env.production` e publique a API novamente:

```bash
cd '/home/gabriel-felix/Repositórios/Repositorios-Faculdade/ergon/back-end'
nano .env.production
uv run pywrangler deploy --secrets-file .env.production
```

Alterar `VITE_API_URL` exige um novo build do Pages. Alterar os segredos do backend exige novo deploy do Worker.

### 7.2. Conferir o fluxo completo

1. Abra o Pages, selecione **Administração Ergon** e entre como Master.
2. Confira os planos Básico e Premium. Crie ou edite um registro de teste e atualize a página para confirmar a persistência.
3. Convide uma assistência usando um email seu e conclua o cadastro pelo link recebido. O link deve começar pela URL real do Pages.
4. Entre como gerente pela opção **Assistência**, convide um técnico, cadastre um cliente e um dispositivo e crie uma OS. Confira o email de primeira senha do cliente e as notificações de status.
5. Conclua uma OS, registre o pagamento e confira a receita. Confira as permissões de Básico e Premium, inclusive o acesso ao financeiro e ao chat.
6. Teste a recuperação de senha usando o email mais recente. Links de recuperação vencem em 30 minutos; não divulgue seus tokens.
7. No Worker `ergon-api`, confira **Triggers / Cron Triggers**: deve existir `0 12 * * *`. Ele verifica as cobranças às 12h UTC, **9h na Bahia**, e emite as pendentes no último dia do mês, com vencimento no dia 15 do mês seguinte. Confira a execução nos logs conforme os [Cron Triggers](https://developers.cloudflare.com/workers/configuration/cron-triggers/).

O empacotamento e `/api/health` não comprovam esses fluxos. Não rode testes automatizados que limpam tabelas contra o banco de produção.

## 8. Atualizar uma publicação existente

Preserve `.env.production`, a chave JWT, a conta Cloudflare e os identificadores existentes. Se a instalação era feita em outro computador, transfira os arquivos privados por um meio seguro: eles não vêm no clone do Git.

1. Confira a branch e as alterações locais com `git status`; obtenha a versão desejada sem sobrescrever trabalho pendente.
2. Faça backup do banco antes de mudanças de esquema. Aplique as migrações ainda pendentes (001, 002, 003, 004, 005 e 006), na ordem, uma vez cada, antes da API nova. A migração 002 preserva os vínculos e os estoques existentes e unifica `Aguardando pagamento` em `Concluída`; a data das conclusões antigas permanece vazia. A migração 003 adiciona preços unitários sem modificar os valores históricos de OS, pagamentos ou estoque. A migração 004 leva preços históricos sem divergência ao cadastro da peça; preços ausentes ou divergentes ficam pendentes de preenchimento. Preços já registrados nas OSs não mudam ao editar o cadastro. A migração 005 adiciona `CobrancaAssinatura.Ativo` com `TRUE` nos registros existentes e preserva valores, pagamentos, vínculos, unicidade e RLS. Aplique-a antes da API que oferece exclusão lógica; depois publique o frontend. Cobranças excluídas continuam reservando o período e não serão recriadas.
3. Confira as dependências e a compilação:

   ```bash
   cd '/home/gabriel-felix/Repositórios/Repositorios-Faculdade/ergon/back-end'
   uv sync --locked
   cd ../front-end
   npm ci
   npm run build
   cd ../back-end
   ```

4. Se o código ou as credenciais de email mudaram, repita a seção 5.3 para publicar `ergon-mailer`.
5. Prepare e publique a API:

   ```bash
   uv run pywrangler deploy --dry-run --secrets-file .env.production
   ```

   Após o sucesso:

   ```bash
   uv run pywrangler deploy --secrets-file .env.production
   ```

6. Envie as alterações do frontend à branch acompanhada pelo Pages e confira o novo build. Se alterou somente o frontend, não precisa republicar a API.
7. Repita a validação da seção 7.2 e confira os logs do Cron. Recursos online só são confirmados pelo painel e pelos testes reais.

## 9. Executar somente na sua máquina

Este ambiente usa banco e emails locais. Não precisa de conta Cloudflare, Hyperdrive ou Supabase. Mantenha a configuração local em `.env.local`, separada da produção.

### 9.1. Instalar e iniciar PostgreSQL

```bash
sudo pacman -Syu --needed postgresql
sudo ls -la /var/lib/postgres/data
```

**Somente se ainda não existir um cluster inicializado nesse diretório**, execute:

```bash
sudo -iu postgres initdb --locale=C.UTF-8 --encoding=UTF8 -D /var/lib/postgres/data
```

Se já houver `PG_VERSION` e arquivos do banco, preserve-os e pule o `initdb`. Se o serviço reclamar de uma versão antiga do cluster, siga o procedimento de atualização do PostgreSQL antes de continuar.

```bash
sudo systemctl enable --now postgresql
sudo systemctl status postgresql --no-pager
```

### 9.2. Criar um usuário e um banco de desenvolvimento

Abra o console:

```bash
sudo -iu postgres psql
```

Dentro dele, execute uma vez:

```sql
CREATE ROLE ergon_local LOGIN;
\password ergon_local
CREATE DATABASE ergon_local OWNER ergon_local;
\q
```

O comando `\password` pede a senha sem colocá-la no histórico SQL. Anote-a para configurar a API. Se usuário ou banco já existirem, preserve-os e não repita sua criação.

A partir da raiz do projeto, aplique os scripts **somente no banco local vazio**, nessa ordem. Se o primeiro falhar, corrija antes de executar o segundo:

```bash
cd '/home/gabriel-felix/Repositórios/Repositorios-Faculdade/ergon'
psql -h 127.0.0.1 -U ergon_local -d ergon_local -v ON_ERROR_STOP=1 -f data-base/script/script-ergon.sql
psql -h 127.0.0.1 -U ergon_local -d ergon_local -v ON_ERROR_STOP=1 -f data-base/script/migracao-001-multi-tenant.sql
psql -h 127.0.0.1 -U ergon_local -d ergon_local -v ON_ERROR_STOP=1 -f data-base/script/migracao-002-os-pecas-conclusao.sql
psql -h 127.0.0.1 -U ergon_local -d ergon_local -v ON_ERROR_STOP=1 -f data-base/script/migracao-003-preco-unitario-os.sql
psql -h 127.0.0.1 -U ergon_local -d ergon_local -v ON_ERROR_STOP=1 -f data-base/script/migracao-004-preco-cadastro-peca.sql
psql -h 127.0.0.1 -U ergon_local -d ergon_local -v ON_ERROR_STOP=1 -f data-base/script/migracao-005-cobranca-soft-delete.sql
```

Não aplique `supabase-hardening.sql` no PostgreSQL local: ele referencia papéis específicos do Supabase.

### 9.3. Configurar a API local

```bash
cd back-end
nano .env.local
```

Preencha o arquivo abaixo, substituindo a senha do banco e a chave JWT. Codifique caracteres especiais da senha na URI, como na seção 3.2.

```dotenv
DATABASE_URL="postgresql://ergon_local:SENHA_CODIFICADA@127.0.0.1:5432/ergon_local"
JWT_SECRET="SUBSTITUA_PELA_CHAVE_ALEATORIA_GERADA_NA_SECAO_4"
FRONTEND_ORIGIN="http://localhost:5173"
PUBLIC_FRONTEND_URL="http://localhost:5173"
MAIL_SERVER="127.0.0.1"
MAIL_PORT="1025"
MAIL_USE_TLS="false"
MAIL_DEFAULT_SENDER="ergon@local.test"
```

Não defina `MAIL_USERNAME` nem `MAIL_PASSWORD` para a captura local. Use um terminal sem variáveis de produção exportadas: o [uv dá preferência às variáveis do processo](https://docs.astral.sh/uv/concepts/configuration-files/) sobre os valores do arquivo.

```bash
chmod 600 .env.local
uv sync --locked
```

Crie o Master do banco local com os dados pedidos no terminal:

```bash
uv run --env-file .env.local python -c '
import os
from getpass import getpass
from bootstrap_master import main

os.environ["ADMIN_MASTER_NAME"] = input("Nome do Master: ").strip()
os.environ["ADMIN_MASTER_EMAIL"] = input("Email do Master: ").strip()
os.environ["ADMIN_MASTER_CELULAR"] = input("Celular do Master: ").strip()
os.environ["ADMIN_MASTER_PASSWORD"] = getpass("Senha inicial do Master: ")
main()
'
```

### 9.4. Iniciar os três processos

Mantenha três terminais abertos. Em cada um, entre no caminho indicado.

**Terminal 1: emails de teste**

```bash
cd '/home/gabriel-felix/Repositórios/Repositorios-Faculdade/ergon/back-end'
uv run python tests/smtp_capture.py
```

**Terminal 2: API**

```bash
cd '/home/gabriel-felix/Repositórios/Repositorios-Faculdade/ergon/back-end'
uv run --env-file .env.local python app.py
```

**Terminal 3: interface**

```bash
cd '/home/gabriel-felix/Repositórios/Repositorios-Faculdade/ergon/front-end'
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Para este modo, mantenha `VITE_API_URL` ausente ou vazia nos arquivos `.env*` do frontend e no ambiente do terminal. Não copie o endereço de produção de `.env.example`: sem essa variável, o Vite encaminha `/api` à API em `127.0.0.1:5000`.

Abra:

| Endereço | Uso |
| --- | --- |
| `http://localhost:5173` | Sistema; entre pela opção Administração Ergon com o Master local. |
| `http://127.0.0.1:8025` | Caixa de emails capturados, incluindo convites e recuperação. |
| `http://127.0.0.1:5000/api/health` | Conferência da resposta da API. |

Os emails ficam somente na máquina e não são enviados aos destinatários reais. Use `Ctrl+C` em cada terminal para encerrar. O PostgreSQL continua como serviço; para interrompê-lo quando não precisar, execute `sudo systemctl stop postgresql`.

O Cron da Cloudflare não existe no Flask local. Para acionar manualmente a emissão de cobranças, em `back-end`, execute `uv run --env-file .env.local python generate_charges.py`; a regra de emissão continua sendo a do sistema. O servidor Flask e o Vite deste roteiro são para desenvolvimento local; para acesso público, use a publicação das seções anteriores.

## 10. Resolver problemas comuns

| Sintoma | O que conferir |
| --- | --- |
| `uv`, `node` ou `npm`: comando não encontrado | Repita a conferência da seção 1; abra um novo terminal após instalar as ferramentas. |
| `npm ci` ou `uv sync --locked` falha | Confira rede, versões e os arquivos de lock da branch. Não apague locks para contornar o erro. |
| Falha de autorização no deploy | Confira `uv run pywrangler whoami`, a conta e as permissões sobre os Workers e Hyperdrive. |
| Hyperdrive não encontrado | O ID em `wrangler.jsonc` precisa existir na conta autenticada. |
| Login online falha ou CORS bloqueia | Confira `VITE_API_URL`, `FRONTEND_ORIGIN` e a URL aberta. Refaça os deploys dos componentes cuja configuração mudou. |
| Convite retorna `CPF inválido` sem exibir o campo CPF | O frontend publicado está desatualizado em relação à API. Publique no Pages a branch atual conforme a seção 7 e confira o commit do deploy de produção. O cadastro de assistência e o convite de gerente devem exibir `CPF do gerente`; o de administrador não exige CPF. A assistência também exige CNPJ, confirmação do email comercial e endereço com campos separados. |
| API responde health, mas retorna 500/503 ao consultar dados | Confira banco ativo, migração 001, Hyperdrive e logs. Para scripts locais, confira `DATABASE_URL`. |
| Emails online não chegam | Confira SMTP, porta 587, remetente e senha de aplicativo. Republique `ergon-mailer` após mudar suas credenciais. |
| Emails locais não aparecem | Confira se a captura está ativa, porta 1025, TLS false e ausência de credenciais SMTP. |
| Interface local chama a API online | Remova o valor de `VITE_API_URL` do ambiente e dos arquivos privados do frontend; reinicie o Vite. |
| Porta 5000, 5173, 5432, 1025 ou 8025 ocupada | Identifique o processo com `ss -ltnp` antes de iniciar uma segunda instância. |
| PostgreSQL local recusa conexão | Confira `systemctl status postgresql`, usuário, senha e as regras de autenticação em `pg_hba.conf`. |
| Worker apresenta erro 1102 | Confira os logs e os limites de CPU do plano Cloudflare usado, especialmente durante a autenticação. |

Antes de apresentar o sistema, confira login, gravação e email no ambiente escolhido. Se o Supabase estiver pausado, retome o projeto pelo painel e repita a conferência.


## Atualização do QA de períodos e Financeiro (09/12/2026)

Esta atualização mantém o esquema até 009 e não exige migração adicional. Preserve valores, pagamentos e competências existentes. Publique primeiro a API, depois o frontend com `VITE_API_URL` apontando para a API de produção. Confirme o cron `0 12 * * *`, agora responsável por gerar o próximo período no último dia do mês anterior.

Valide o mês selecionado e vencimento no dia 15 do mesmo mês, o modal de revisão da emissão, o PDF da simulação, a ausência de criação de avulsas e o menu Financeiro do gerente com filtro mensal. Use `front-end/tests/qa-period-finance.cjs` somente com servidor local; a conferência em produção deve consultar dados, baixar o PDF e abrir/cancelar o modal sem emitir cobranças de teste. A API de projeção retorna os detalhes em `Cobrancas`, com `Emitida` indicando mensalidades existentes.


## Reemissão após exclusão de período (09/12/2026)

A exclusão total é permitida somente ao Administrador Master e não cancela mais a competência. Depois de excluir as cobranças em aberto de um período, o usuário pode revisar e emitir novas mensalidades, mantendo a unicidade por assistência/mês e os preços dos planos vigentes. A proteção para qualquer cobrança paga do período continua ativa, inclusive pagamentos simultâneos e registros ocultos.

Publique a API atualizada, faça backup e aplique `migracao-010-reemissao-periodo-cobrancas.sql`, depois publique o frontend. A API nova ignora os antigos bloqueios globais; a migração remove os marcadores legados e as exclusões selecionadas associadas a esses mesmos períodos. Cobranças e pagamentos existentes não são alterados. Exclusões selecionadas de outras competências são preservadas. Na nova exclusão total, a API limpa também os controles de exclusão selecionada daquele período.

Valide com `test_admin_charges.py` e `test_billing_schedule.py` no PostgreSQL local descartável. Rode `front-end/tests/billing-period-delete.cjs` para excluir/regenerar duas vezes por largura (1440, 390 e 320), verificar Master/Comum e proteção dos pagamentos. Em produção, confirme que janeiro/2027 aparece na simulação e permite abrir a revisão; não emita cobranças nem exclua dados financeiros apenas para testar a publicação.


## QA de planos e senha (09/12/2026)

Faça backup e aplique `migracao-011-descricao-planos.sql` **antes** da API nova. A alteração é aditiva e compatível com a API anterior; não modifica valores, categorias, permissões, contas ou cobranças. A migração preenche a descrição dos planos existentes uma única vez. Depois publique a API e a interface com a URL de produção.

Confira as descrições no formulário de planos e no painel Plano contratado do gerente, a revisão de cobrança com 25 itens e as duas opções de carregamento, a coluna Plano do Financeiro e o menu Alterar senha em ambas as áreas. Em produção, abra e cancele formulários para validar a interface; mudanças reais de senha são testadas somente nas contas descartáveis locais. Confira que as credenciais e os registros financeiros de produção foram preservados após a migração.
