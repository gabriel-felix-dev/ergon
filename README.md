# Ergon — gestão de assistências técnicas

Para publicar no Supabase, Cloudflare Workers e Cloudflare Pages, siga o [guia de publicação](DEPLOY.md).

Sistema web multi-tenant baseado em `idealizacao-sistema/idealizacao-ergon-multi-tenant.md` da branch `documentacao`. O frontend usa React/Vite, a API usa Flask e os dados ficam em PostgreSQL. Inclui a administração Ergon e a operação de gerentes, técnicos e clientes. Na tela de login, selecione **Administração Ergon** ou **Assistência (gerente, técnico ou cliente)**.

## Funcionalidades

- Login, logout, cadastro por convite e recuperação de senha por email. Senhas e tokens de verificação são armazenados como hash; JWT expira em 12 horas e é invalidado no logout ou na troca de senha.
- Convite de gerente para cadastrar uma assistência, seleção de plano, lista e perfil das assistências, edição e desativação lógica. A desativação é bloqueada se houver cobrança em aberto.
- Planos de assinatura, emissão idempotente de cobranças mensais, registro ou correção manual do pagamento, painel e exportação CSV.
- Administrador Master: todas as funções, inclusive convidar, listar, editar e desativar administradores; gerenciar planos; desativar assistências. Administrador Comum: acesso às demais telas, sem essas permissões.
- Gerentes: clientes, equipe por convite, OSs, solicitações e respostas, peças, dados da assistência e perfil. Técnicos: suas próprias OSs, solicitações e respostas, consulta/edição de peças e perfil.
- Clientes: primeira senha por email, seleção da assistência quando houver múltiplos vínculos, consulta das próprias OSs e pagamentos, cadastro/edição/desativação dos próprios dispositivos e perfil.
- Plano Básico (R$ 300): até 1 gerente e 5 técnicos ativos. Premium (R$ 500): funcionários sem limite, fornecedores, receitas, despesas, dashboard, relatórios CSV e chat de consulta. Os preços iniciais são cadastrados pela migração; o Master pode alterá-los.
- Pagamento de OS concluída com valor calculado pelo servidor, receita automática e proteção contra pagamento duplicado, inclusive em requisições simultâneas. Mudanças de status notificam o cliente por email.
- Isolamento por assistência na sessão, nas consultas e nas chaves estrangeiras compostas. Recursos do plano e permissões são conferidos pela API a cada acesso.

## Executar localmente

Requisitos: Python 3.12+, Node.js 22+, PostgreSQL 16+ e um servidor SMTP para convites e recuperação.

1. Em um **banco vazio**, aplique [`data-base/script/script-ergon.sql`](data-base/script/script-ergon.sql), depois [`data-base/script/migracao-001-multi-tenant.sql`](data-base/script/migracao-001-multi-tenant.sql), [`migracao-002-os-pecas-conclusao.sql`](data-base/script/migracao-002-os-pecas-conclusao.sql), [`migracao-003-preco-unitario-os.sql`](data-base/script/migracao-003-preco-unitario-os.sql), [`migracao-004-preco-cadastro-peca.sql`](data-base/script/migracao-004-preco-cadastro-peca.sql), [`migracao-005-cobranca-soft-delete.sql`](data-base/script/migracao-005-cobranca-soft-delete.sql), [`migracao-006-servicos.sql`](data-base/script/migracao-006-servicos.sql), [`migracao-007-exclusao-periodo-cobrancas.sql`](data-base/script/migracao-007-exclusao-periodo-cobrancas.sql), [`migracao-008-exclusao-cobrancas-selecionadas.sql`](data-base/script/migracao-008-exclusao-cobrancas-selecionadas.sql), [`migracao-009-cobrancas-avulsas-complemento.sql`](data-base/script/migracao-009-cobrancas-avulsas-complemento.sql), [`migracao-010-reemissao-periodo-cobrancas.sql`](data-base/script/migracao-010-reemissao-periodo-cobrancas.sql) e [`migracao-011-descricao-planos.sql`](data-base/script/migracao-011-descricao-planos.sql). Em banco que já contém a área administrativa, faça backup e aplique somente as migrações ainda pendentes, na ordem 001 → 002 → 003 → 004 → 005 → 006 → 007 → 008 → 009 → 010 → 011, uma vez cada. No Supabase, aplique também [`supabase-hardening.sql`](data-base/script/supabase-hardening.sql). Não recrie as tabelas existentes.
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

   Acesse `http://localhost:5173`. O Vite encaminha `/api` para `http://127.0.0.1:5000`. A migração cria os planos Básico e Premium. O Master pode revisá-los antes de convidar a primeira assistência. O gerente conclui o convite com CPF, dados comerciais e endereço estruturado; depois entra pela opção **Assistência**.

Para ensaiar sem envio externo, rode `back-end/.venv/bin/python back-end/tests/smtp_capture.py` em outro terminal e mantenha `MAIL_SERVER=127.0.0.1`, `MAIL_PORT=1025`, `MAIL_USE_TLS=false` e sem credenciais de SMTP. Abra `http://127.0.0.1:8025/` para ver os emails recebidos e acessar os links de convite e recuperação.

## População demonstrativa

O gerador [`back-end/seed_demo.py`](back-end/seed_demo.py) acrescenta 60 assistências (20 Básico e 40 Premium), mais de 1.700 clientes com 1 a 5 dispositivos cada, equipes variadas, OSs, solicitações com respostas, peças e serviços. Cada assistência recebe entre 10 e 100 OSs e solicitações. Fornecedores, despesas e receitas manuais são cadastrados somente nas Premium; pagamentos de OS geram receitas em ambos os planos, conforme a aplicação. O Básico mantém 1 gerente e até 5 técnicos; as Premium incluem equipes maiores.

Os nomes, descrições, endereços e modelos são realistas, mas as pessoas, empresas, documentos e transações são fictícios. Emails usam o domínio reservado `.example`. O gerador não envia mensagens, não altera os planos nem apaga os dados existentes. Os preços dos produtos são demonstrativos; as mensalidades usam os preços dos planos ativos do banco.

No PowerShell, com as dependências da API instaladas:

```powershell
# Simular e validar sem conectar ao banco:
& back-end/.venv-dev-windows/Scripts/python.exe back-end/seed_demo.py

# Acrescentar os dados no banco configurado no arquivo privado:
& back-end/.venv-dev-windows/Scripts/python.exe back-end/seed_demo.py --apply --env-file back-end/.env.production --report output/populacao/2026-12-08.json

# Conferir novamente o lote persistido, sem inserir:
& back-end/.venv-dev-windows/Scripts/python.exe back-end/seed_demo.py --verify-only --env-file back-end/.env.production
```

A gravação ocorre em uma transação, com reserva de IDs pelas sequências existentes e conferência de todos os campos gerados antes do commit. Repetir a execução reconhece o lote e não duplica registros. Se os registros tiverem sido editados ou removidos depois, a conferência informa divergência e encerra sem alterar dados. Para repetir a conferência, preserve a mesma data de referência (`--as-of`, padrão `2026-12-08`) e distribuição (`--distribution`, padrão `mixed`).

A senha aleatória e os emails de exemplo de gerente, técnico e cliente de cada assistência ficam em `temp/private-deploy/populacao-acessos.json`, ignorado pelo Git. Entre pela área **Assistência**. A senha não aparece no relatório público; `SEED_PASSWORD` permite definir outra senha inicial que atenda à política da aplicação. O arquivo privado precisa ser guardado para consultar os acessos; uma nova execução não redefine as senhas.

Para verificar o gerador sem banco: defina `PYTHONPATH` para `back-end` e execute `python -m unittest discover -s back-end/tests -p test_seed_demo.py -v`.

### Reconstrução completa

Para **substituir integralmente** a população, use `back-end/reseed_demo.py`. A simulação padrão não conecta ao banco. A aplicação exige `--apply --confirm RESET_ERGON --env-file back-end/.env.production --report output/populacao/2026-12-10.json`: faz backup privado com `pg_dump`, limpa as 24 tabelas em uma transação e confere todos os registros antes do commit. Recria o Master mantendo suas credenciais e preserva as configurações dos planos Básico/Premium. Todos os demais dados e acessos são substituídos; IDs antigos não são reutilizados e sessões anteriores são invalidadas. O backup e os novos acessos completos ficam em `temp/private-deploy/`, ignorado pelo Git.

A reconstrução inclui Wayne Tech (Premium) e Kent Assistência Técnica (Básico), com 100 OSs e solicitações cada, todos os estados, formas de pagamento, tipos de dispositivo, cobranças mensais/avulsas e cadastros ativos/inativos. Recursos exclusivos do Premium permanecem restritos a esse plano. Execute `test_reseed_demo.py` para conferir as variantes. `test_reseed_database.py` é opt-in com `RESEED_LOCAL_TEST=1`, aceita somente `127.0.0.1:55439/ergon_seed_reset_test` com esquema até 011 e testa a substituição e o rollback de falhas.

## QA administrativo

Para reproduzir o QA de navegador, use banco LOCAL descartável `ergon_admin_test` com esquema até 011. Na pasta `back-end`, inicie `PYTHONPATH=. python tests/serve_admin_qa.py` com `DATABASE_URL` local e `JWT_SECRET` de teste; o servidor recria fixtures locais e atende em `127.0.0.1:5019`. No Vite, defina `ERGON_DEV_API_TARGET=http://127.0.0.1:5019`, deixe `VITE_API_URL` vazio e use porta 5189. Execute `node front-end/tests/admin-qa.cjs` com Playwright disponível (`PLAYWRIGHT_MODULE` e `CHROME_PATH` são opcionais). Ele verifica ambos os perfis, edição pela lista e histórico, bloqueio de cobranças pagas, exclusão, pesquisa além das 10 opções iniciais, simulação sem emissão e navegação dezembro/janeiro, com capturas desktop/mobile em `temp/tenant-verification/admin-qa`.

Execute `test_admin_charge_migration.py` separadamente em um banco LOCAL **vazio** chamado `ergon_admin_migration_test`; esse teste aplica o esquema legado e a migração 005 duas vezes para verificar preservação e idempotência. Execute também `test_admin_charges.py` no banco `ergon_admin_test`.

## Cobranças, simulação e Financeiro

O período de arrecadação é o próprio mês de vencimento: **12/2026 vence em 15/12/2026** e **01/2027 vence em 15/01/2027**. O complemento automático usa o mesmo mês, como `Mensalidade - dezembro/2026`. Referências automáticas da versão anterior são ajustadas na leitura; complementos personalizados e vazios são preservados. Os registros armazenados, valores, competências e pagamentos não são regravados por esta atualização.

O Cron Trigger diário `0 12 * * *` (9h de Brasília) emite o **próximo período** no último dia do mês anterior. Por exemplo, em 31/12/2026 emite as mensalidades de janeiro/2027 que ainda não existirem. Cron, comando local e emissão manual usam a mesma geração idempotente e respeitam as exclusões de cobranças selecionadas. Períodos excluídos por inteiro podem ser emitidos novamente. Assistências que já tenham mensalidade naquele período não recebem outra.

Em **Cobranças → Gerar cobranças**, o administrador revisa período, vencimento, complemento, quantidade, valor total e a lista das novas mensalidades antes de confirmar. Cancelar não emite cobranças. Planos e elegibilidade são conferidos novamente na confirmação. **Simular arrecadação** baixa um PDF do período com assistência, vencimento, mensalidade, quantidade e total; inclui mensalidades já emitidas e previstas, sem criar registros e sem incluir avulsas históricas.

No menu do gerente, **Financeiro** substitui o acesso chamado Mensalidades da assinatura. A lista filtra mês/ano pela API e mantém o isolamento da assistência e as permissões de pagamento. Os filtros de período da administração, dos relatórios, dashboards e do financeiro usam um componente comum com setas próximas ao mês/ano. Os seletores de filtros e formulários usam o mesmo padrão visual do menu do usuário, com navegação por teclado, Escape, seleção e validação de campos obrigatórios, inclusive em modais.

A criação de **Nova cobrança avulsa** foi removida da interface e da API (`410` para administradores autenticados). Avulsas existentes continuam no histórico, nas consultas, nos relatórios e no registro de pagamento; seus vencimentos personalizados são preservados. A estrutura 009 continua necessária para os dados históricos; a migração 010 libera os períodos anteriormente bloqueados, preservando cobranças e pagamentos.

A situação é calculada pelo calendário de São Paulo: **Em aberto** até o vencimento, **Vencido** no dia seguinte, **Paga** quando quitada até o vencimento e **Paga em atraso** depois dele. A edição de complemento continua disponível nas cobranças em aberto.

`test_billing_schedule.py`, `test_admin_charges.py` e `test_tenant_system.py` verificam calendário, virada de ano, emissão parcial, concorrência, projeção detalhada, preservação de registros, remoção de avulsas e filtro com isolamento por assistência. O roteiro `front-end/tests/qa-period-finance.cjs` valida Master, Comum e Gerente nas larguras 1440, 390 e 320, confirma ausência de emissão antes da confirmação, baixa PDFs, verifica menus/teclado e valida formulários obrigatórios. Use Vite local em `127.0.0.1:5193`; `ERGON_TEST_URL`, `PLAYWRIGHT_MODULE` e `CHROME_PATH` são opcionais. As capturas e PDFs ficam em `temp/tenant-verification/qa-period-finance`.

## Exclusão de cobranças selecionadas

Na **Lista de pagamentos**, o Master seleciona cobranças em aberto pelos checkboxes da primeira coluna e usa **Excluir selecionadas**. O checkbox do cabeçalho seleciona somente as cobranças em aberto exibidas pelo período e filtro de assistência atuais. Trocar a competência, o filtro ou a tela limpa a seleção. Cobranças pagas não podem ser marcadas.

A confirmação mostra as assistências, a quantidade e o valor total e exige a competência `MM/AAAA`. O servidor bloqueia toda a seleção se algum item tiver sido pago, removido, ocultado ou movido para outro período. As cobranças selecionadas são removidas fisicamente; as pagas e as demais linhas permanecem. A migração **008**, aplicada antes da API, cria apenas o controle `CobrancaAssistenciaExcluida` para impedir a recriação dos itens removidos naquela assistência/competência, inclusive por geração ou edição de outra cobrança. As simulações também respeitam esse controle. A exclusão total do período limpa os controles dessa competência para permitir sua reemissão completa. Outros períodos e assistências continuam funcionando normalmente.

O botão **Excluir cobranças do período** permanece na tela **Cobranças**, mantendo a exclusão total e o bloqueio quando existir qualquer pagamento. `test_admin_charges.py` valida as duas operações no PostgreSQL local; `front-end/tests/billing-selection-delete.cjs` verifica checkboxes, seleção de todas, filtros, confirmação, preservação das pagas, concorrência e computador/celular com respostas simuladas (mesmas variáveis dos demais roteiros de cobrança).

## Exclusão definitiva das cobranças de um período

Na tela **Cobranças**, o Master usa **Excluir cobranças do período** e confirma digitando a competência `MM/AAAA`. O resumo inclui registros ativos e ocultos. A exclusão remove fisicamente todas as cobranças daquela competência, em todas as assistências. Não é executada automaticamente ao publicar nem ao aplicar a migração.

Se houver qualquer cobrança paga, mesmo oculta, a operação inteira é bloqueada e nenhum registro é excluído. O servidor confere novamente essa condição na transação de exclusão, com bloqueio das linhas para tratar pagamentos simultâneos. Pagamentos reais permanecem registrados; o sistema não realiza estornos bancários.

Depois da exclusão total, o período pode receber novas cobranças por emissão manual, agendamento automático ou mudança de competência. O botão Gerar cobranças abre a revisão normalmente, e o Master pode repetir o ciclo de excluir e gerar. Mensalidades existentes continuam únicas por assistência/competência. A exclusão individual mantém seu comportamento de ocultação.

A migração **010** limpa os marcadores da antiga regra em `PeriodoCobrancaExcluido` e as exclusões selecionadas vinculadas a esses períodos. Ela não altera cobranças nem pagamentos e pode ser reaplicada. A API deixa de gravar ou consultar bloqueios globais; os campos legados `Excluido` e `PeriodoExcluido` retornam `false` para compatibilidade com interfaces anteriores.

Valide com `test_admin_charges.py` em PostgreSQL local com esquema até 011. O roteiro `front-end/tests/billing-period-delete.cjs` usa Vite local em `127.0.0.1:5193` e aceita `ERGON_TEST_URL`, `PLAYWRIGHT_MODULE` e `CHROME_PATH`; verifica a permissão de Master, a ausência da exclusão para Comum, confirmação, proteção de pagamentos, falha por pagamento simultâneo e seis ciclos de excluir/regenerar nas larguras 1440, 390 e 320 com respostas simuladas.

## Verificação

Para a integração administrativa, use um banco descartável chamado `ergon_admin_test`; para a operação, use um PostgreSQL **local** chamado `ergon_tenant_test`. Aplique o esquema base e as migrações 001, 002, 003, 004, 005, 006, 007, 008, 009, 010 e 011 em ambos. O teste operacional recusa hosts remotos. Os testes limpam as tabelas dos bancos de teste:

```sh
JWT_SECRET='segredo-local-com-mais-de-trinta-e-dois-caracteres' \
DATABASE_URL='postgresql://usuario:senha@localhost:5432/ergon_admin_test' \
back-end/.venv/bin/python -m unittest discover -s back-end/tests -p 'test_admin_system.py' -v

back-end/.venv/bin/python -m unittest discover -s back-end/tests -p 'test_auth.py' -v
back-end/.venv/bin/python -m unittest discover -s back-end/tests -p 'test_chatbot.py' -v
# Defina DATABASE_URL para o PostgreSQL LOCAL ergon_tenant_test antes de executar:
back-end/.venv/bin/python -m unittest discover -s back-end/tests -p 'test_tenant_system.py' -v
cd front-end && npm run build
```

O roteiro de navegador está em `front-end/tests/tenant-flow.cjs`. Ele usa `back-end/tests/serve_local_ui.py`, que só inicia com `ergon_tenant_test` local e substitui o SMTP por captura em memória. Inicie esse servidor na pasta `back-end` com `PYTHONPATH=.` e as variáveis do banco de teste; no Vite, defina `ERGON_DEV_API_TARGET=http://127.0.0.1:5011` e use a porta 5176. Execute o roteiro com Playwright disponível no Node (`PLAYWRIGHT_MODULE` pode apontar para `playwright/test`; `CHROME_PATH` seleciona o Chrome instalado). A captura `/_test/emails` existe somente nesse servidor de testes, ausente do pacote do Worker.

Após esse roteiro, `front-end/tests/navigation-performance.cjs` verifica paginação, pesquisa, reutilização das leituras, atualização após cadastro e isolamento do cache entre sessões. Execute também `node --test front-end/tests/read-cache.test.mjs` para verificar expiração e invalidação das leituras pendentes.

Também após `tenant-flow.cjs`, `front-end/tests/modal-layout.cjs` verifica os modais administrativos, operacionais e auxiliares em computador e celular: cantos arredondados, rolagem restrita ao conteúdo, cabeçalho e ações sempre visíveis, validação dos formulários e resposta pelo rodapé. As capturas ficam em `temp/tenant-verification/`. Os modais compartilham `front-end/src/Modal.jsx` para manter o mesmo comportamento.

Execute `front-end/tests/qa-forms.cjs` após `tenant-flow.cjs` para conferir os formulários de solicitação de peça nas duas telas de OS, a identificação do próprio usuário, solicitações encerradas, ações por ícones, campos financeiros e navegação mensal do dashboard. Em seguida, `front-end/tests/reports-assistant-home.cjs` verifica os painéis iniciais de gerente e técnico, downloads reais de PDF/CSV, permissões dos relatórios, navegação entre dezembro e janeiro e recusa de assuntos externos pelo assistente. Esses roteiros gravam somente no banco local descartável e capturam as telas em computador e celular.

Também após `tenant-flow.cjs`, execute `front-end/tests/qa-current.cjs` para verificar o menu de usuário clicável, solicitações recentes, pendências e atalhos da tela inicial, envio de respostas com Enter, destaques na listagem, registro da mensalidade pelo gerente com reflexo na administração, PDFs administrativos e formulários de dispositivos do cliente. O roteiro usa somente dados locais e mantém capturas e PDFs em `temp/tenant-verification/`. A opção `--client-only` repete apenas as verificações da área do cliente.

O clique fora fecha preservando um rascunho em memória, separado por formulário e registro, recuperado na reabertura. X, Cancelar e Fechar descartam as alterações daquele formulário; salvar com sucesso também limpa o rascunho. Fechar um auxiliar preserva o formulário principal. Os rascunhos são apagados ao sair ou recarregar a página. Execute `node --test front-end/tests/modal-drafts.test.mjs` e, após `tenant-flow.cjs`, `front-end/tests/modal-dismissal.cjs` para validar preservação, descarte, isolamento, conclusão assíncrona e encerramento de sessão.

As listagens operacionais da interface usam páginas de 50 registros e pesquisa no servidor. Na API, `pagina`, `limite` (até 100) e `busca` habilitam a resposta `{itens, total, pagina, limite}`; chamadas sem `pagina` preservam a lista completa, inclusive nos relatórios. A navegação mantém leituras em memória por 30 segundos e opções de cadastro por 60 segundos, separadas por sessão. Alterações invalidam o cache; o botão Atualizar força nova leitura. Ao retornar a uma tela ou focar a janela, leituras vencidas são atualizadas. Formulários de perfil não usam esse cache.

Depois que a tela atual termina de carregar, a assistência antecipa as páginas padrão do menu em segundo plano, uma por vez. Passar o ponteiro ou focar um item também antecipa sua leitura. O clique aproveita os dados já preparados na mesma sessão; filtros e pesquisas continuam consultando o servidor. Nenhuma gravação é antecipada.

Leituras operacionais e a validação de sessão usam consultas autônomas, sem `BEGIN` e `COMMIT` extras. O adaptador `ReadConnection` em `db.py` envia Parse/Bind/Describe/Execute/Sync juntos, mantendo os valores parametrizados. Ele usa interfaces internas do pg8000, por isso a dependência está fixada em 1.31.7 e há teste real que compara uma viagem de rede com as três do driver original, incluindo tipos, erros e recuperação. Atualizar o driver exige rever esse adaptador e executar as integrações. Gravações preservam suas transações e rollbacks.

As respostas da API incluem `Server-Timing` com duração da aplicação, conexão e consultas, sem conteúdo das consultas. Para repetir medições online somente de leitura, use `python back-end/tests/benchmark_read_api.py --url URL_DA_API --token-file ARQUIVO_PRIVADO --output /tmp/ergon-tempos.json`. O arquivo privado pode conter o JWT ou o JSON da sessão. O medidor não registra o token nem os dados dos registros no resultado. Ele requer `curl` e uma sessão válida de gerente; inclui o dashboard quando o JSON identifica o plano Premium.

O [comparativo de desempenho de 06/12/2026](output/performance/2026-12-06.json) registra as medições antes e depois da publicação, a metodologia, as amostras e o teste local com 1.000 registros.

Para medir o clique até a apresentação dos dados no navegador, use `front-end/tests/measure-navigation.cjs` com Playwright e as variáveis `ERGON_MEASURE_URL`, `ERGON_MEASURE_SESSION_FILE` (JSON privado da sessão) e `ERGON_MEASURE_OUTPUT`. O relatório separa preparação inicial, tempo de apresentação, tempo da automação e chamadas à API. Dados antecipados ou em cache não equivalem a uma requisição nova abaixo de 100 ms; rede, TLS e inicialização do Worker continuam no tempo total HTTP.

A [avaliação da meta de 100 ms](output/performance/2026-12-06-latencia-100ms.json) registra a segunda rodada de otimizações. As 30 trocas de telas preparadas ficaram abaixo da meta no evento de clique até a exibição, enquanto as requisições HTTP novas continuaram acima de 100 ms. O arquivo mantém também as amostras da metodologia anterior, incluindo resultados acima da meta.

Para validar o envio real, ensaie convites, recuperação e atualização de OS no ambiente de homologação com SMTP configurado. O empacotamento sem publicação é `uv run pywrangler deploy --dry-run --secrets-file .env.production`, dentro de `back-end`. O build prepara `.wrangler/runtime` com os módulos da API; ambientes virtuais, scripts privados e testes ficam fora do pacote.

## Decisões desta entrega

Gerentes podem editar OSs pagas, incluindo cliente, dispositivo, responsável, diagnóstico, prazos e conclusão. O status permanece `Paga` e o valor do pagamento é preservado. Peças, quantidades, serviços e mão de obra podem ser ajustados desde que a soma em centavos seja exatamente igual ao pagamento registrado. A API valida essa igualdade na mesma transação, antes de ajustar o estoque; pagamento e receita não são regravados. Técnicos e clientes continuam consultando OSs pagas sem edição. O roteiro `front-end/tests/paid-order-edit.cjs`, executado com o servidor local e seu banco descartável recém-inicializados, verifica a edição pelo gerente, os campos protegidos, redistribuição de valores, estoque, receita, perfis e celular.

**Serviços** fica abaixo de Peças no menu da equipe. Gerentes cadastram e alteram nome, descrição e preço; técnicos consultam o catálogo e selecionam serviços nas suas OSs. Cada serviço entra uma vez na OS, sem quantidade. Seu preço é copiado do catálogo ao incluir o item e preservado depois disso. O total dos serviços é somado às peças e à mão de obra, inclusive no pagamento, na receita, no lembrete e no relatório da OS. A migração 006 adiciona as tabelas `Servico` e `OrdemServicoServico` e `OrdemServico.ValorServico`, inicialmente zero nas OSs existentes.

O status da solicitação fica ao lado do assunto no cabeçalho da conversa e é salvo ao selecionar uma opção, respeitando as permissões de gerente/autor. Painel, lista e conversa acompanham alterações automaticamente por consulta de revisão a cada 1,5 segundo, sem recarregar a página. A revisão usa somente os registros permitidos ao perfil; o conteúdo é buscado apenas quando muda. A sincronização pausa fora das telas de solicitações/início e em abas ocultas, preserva o texto digitado, cancela chamadas ao encerrar a sessão e aumenta o intervalo diante de falhas de rede.

Execute `front-end/tests/services-live.cjs` com o servidor local para conferir cadastro e seleção de serviços, soma adicional à mão de obra, preços históricos, edição equilibrada da OS paga, status no cabeçalho e mensagens bidirecionais entre dois navegadores, incluindo preservação de rascunho e ausência de recarga da página.

Convites administrativos mantêm seu comportamento anterior, sem vencimento temporal. Convites operacionais expiram em 24 horas; links de primeira senha, recuperação e confirmação de novo email de cliente expiram em 30 minutos. Todos são de uso único. O cliente usa uma conta por email, com dados e permissões separados em cada assistência; confirmar um novo email transfere somente o vínculo da assistência selecionada. A alteração de plano afeta cobranças futuras; as já geradas preservam valor e plano. O downgrade para Básico é recusado quando a equipe excede os limites. O primeiro Master é criado por comando local; o último Master e o último gerente ativo são protegidos contra desativação/rebaixamento.

Os status das OSs são: Em aberto, Em andamento, Aguardando peças, Concluída - aguardando pagamento, Cancelada e Paga. O valor interno de conclusão permanece `Concluída`; a data é registrada pelo servidor no fuso de São Paulo e preservada após o pagamento. Reabrir a OS limpa a data de conclusão. Conclusões anteriores à migração 002 ficam sem data histórica, pois ela não era registrada. Solicitações usam Em aberto, Em andamento, Concluída e Cancelada. O preço unitário é definido no cadastro da peça. Cada OS pode reservar várias peças: o usuário seleciona o item e informa a quantidade; o servidor copia o preço do cadastro ao incluir a peça. O preço registrado na OS é preservado ao alterar o cadastro ou a quantidade dessa mesma peça. O servidor calcula o total das peças com aritmética decimal; esse total e a mão de obra definem o pagamento. A migração 003 mantém preços históricos desconhecidos como nulos; a migração 004 aproveita no cadastro os preços históricos sem divergência. Peças sem preço definido precisam ser atualizadas antes de entrar em novas OSs. OSs antigas sem preço por item mantêm o total; ao alterar seus itens, os preços pendentes vêm do cadastro; trocar/remover peças ou cancelar a OS ajusta o estoque na mesma transação. Novas OSs só permitem valor de peças com uma peça selecionada; valores antigos sem vínculo são preservados. Dados do atendimento ficam em uma ação própria na lista de OSs. Pagamentos e receitas originados de OS paga são preservados para impedir divergências financeiras.

Solicitações abrem com todos os status selecionados. As respostas ficam em uma ação própria na listagem, em balões de conversa, com identificação do autor e data. O histórico continua disponível após o encerramento; solicitações encerradas não aceitam novas respostas. Formulários e filtros financeiros seguem os mesmos espaçamentos e alinhamentos. As seleções de funcionário identificam o usuário autenticado com `(você)`; ações das listas usam ícones com nomes acessíveis.

Enter envia a resposta e Shift+Enter insere uma quebra de linha. Solicitações novas (sem resposta, de outro autor) e atualizadas (última resposta de outra pessoa em uma conversa do usuário) recebem rótulos e cores na lista enquanto estiverem abertas. A tela inicial mostra as três solicitações ativas mais recentes, com assunto, autor e status; o destaque de resposta pendente considera o autor da última mensagem e o destinatário, apresentando a mais antiga e seu tempo de espera. Os atalhos abrem o cadastro ou a lista de pendentes. Esse destaque representa a vez de responder, sem controle de leitura das mensagens.

O menu de usuário é um único retângulo clicável. Gerentes acessam nele **Mensalidades da assinatura**, inclusive no plano Básico: consultam somente as cobranças da própria assistência e podem registrar a data de um pagamento já realizado. A mesma baixa aparece na administração; administradores continuam podendo registrar e corrigir pagamentos. A emissão automática/manual foi preservada, e não há processamento bancário nem checkout. Os relatórios administrativos de assistências e cobranças agora oferecem PDF além de CSV.

Os seletores da administração e da assistência compartilham bordas, setas, espaçamentos e foco verde. Os menus de usuário, filtro de assistência e status compartilham o acabamento das opções; as cores de status são preservadas. O filtro da lista de pagamentos mantém pesquisa por nome e seleção por teclado, fecha com Esc ou clique fora e indica a opção selecionada. Execute `front-end/tests/dropdowns.cjs` com Vite local e Playwright para conferir esses fluxos nos quatro perfis e em telas de 320, 390 e 1440 px, usando respostas simuladas, sem gravar dados. O roteiro aceita `PLAYWRIGHT_MODULE`, `CHROME_PATH` e `ERGON_TEST_URL` e salva capturas em `temp/tenant-verification/dropdowns`.

A tela inicial da equipe apresenta dois painéis lado a lado no computador e empilhados no celular, com os cartões, cores e tipografia do Ergon. No painel de ordens de serviço, gerentes veem a distribuição das OSs em aberto por responsável; técnicos veem o total sob sua responsabilidade. O painel de solicitações reúne os contadores de novas e atualizações. Cada painel tem acesso à respectiva lista. Dashboard e relatórios têm período centralizado e setas para mudar de mês. Os relatórios operacionais podem ser exportados em CSV e PDF, respeitando as permissões existentes; receitas e despesas usam o período escolhido. O PDF é gerado no navegador e suas bibliotecas são carregadas apenas ao solicitar esse formato.

O chat Premium responde consultas sobre OSs, solicitações e estoque. Gerentes também consultam o financeiro. Perguntas reconhecidas como externas ao Ergon são recusadas antes de carregar o contexto ou chamar IA; a resposta oferece sugestões adequadas ao perfil. Sem chave externa, usa consultas determinísticas. Para habilitar IA generativa, configure `CHATBOT_API_KEY` e `CHATBOT_MODEL` como segredos da API. O adaptador usa a API Responses da OpenAI, recebe somente um resumo autorizado, restringe o assunto ao Ergon e não oferece ações de escrita. A chamada real ao provedor precisa ser validada com a conta configurada. Veja o [guia de publicação](DEPLOY.md).


## Descrição dos planos, revisão em lotes e troca de senha

O Master pode cadastrar uma **Descrição do plano** de até 4.000 caracteres, com quebras de linha, no formulário de criação/edição. Categoria e permissões continuam controlando os recursos efetivos do plano. A migração **011** acrescenta `PlanoAssinatura.Descricao` e preenche os planos existentes com informações da categoria. Reaplicar a migração preserva descrições editadas e vazias, preços e cobranças. Requisições antigas sem o campo não apagam uma descrição já cadastrada.

Em **Minha assistência**, o gerente encontra os dados cadastrais e o painel **Plano contratado** lado a lado no computador, empilhados no celular. O painel mostra nome, valor mensal, categoria e descrição retornados pelo plano efetivamente vinculado à assistência autenticada. A coluna Plano do Financeiro exibe somente o nome do plano.

A revisão de geração de cobranças começa com **25 assistências**. Use **Carregar mais 25** ou **Carregar todas** no fim da lista. Os totais e a confirmação sempre abrangem todas as novas cobranças do período; abrir novamente reinicia a lista nas primeiras 25.

Todos os perfis (Master, Comum, gerente, técnico e cliente) têm **Alterar senha** no menu do usuário. A tela exige senha atual, nova senha e confirmação. A API `PUT /api/auth/senha` valida a sessão, a senha atual e a regra existente de 8 a 12 caracteres, maiúscula, minúscula, número e caractere especial. A troca atualiza somente a conta autenticada, invalida suas sessões anteriores e links de recuperação pendentes, e pede novo login. Para clientes com múltiplos vínculos, a senha pertence à mesma conta compartilhada. Os campos de senha não são gravados em rascunhos ou armazenamento do navegador.

`test_qa_plans_password.py` verifica permissões, migração, isolamento dos planos, todos os perfis, confirmação, política de senha, revogação de sessões/links e trocas simultâneas no banco local `ergon_admin_test`. `front-end/tests/qa-plans-password.cjs` usa Vite local em 5193, com respostas simuladas, para testar os cinco perfis nas larguras 1440, 390 e 320, descrição persistida, painel, carregamento 25/50/todas e troca de senha. Os mesmos parâmetros opcionais dos demais roteiros são aceitos.
