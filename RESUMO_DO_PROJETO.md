# Ergon — estado do projeto

Em 29/11/2026, o sistema desta branch foi substituído pela **área administrativa global** solicitada com base em `idealizacao-ergon-multi-tenant.md` da branch `documentacao`. A aplicação atual usa React/Vite, Flask e PostgreSQL.

A interface cobre login, recuperação de senha, cadastro por convite, visão geral, dashboard, assistência e seu perfil, cobranças e pagamentos, relatórios CSV, planos, administradores e perfil do usuário. A API aplica as permissões de Master e Comum, mantém exclusão lógica e emite cobranças mensais sem duplicação. O cadastro de assistência é concluído pelo gerente convidado. As telas operacionais de gerente, técnico e cliente pertencem a uma etapa futura.

A validação realizada inclui compilação Python, importação e verificação das rotas Flask, testes unitários de autenticação, teste integrado da API com PostgreSQL temporário e build React/Vite. SMTP real e jornada visual em navegador ainda precisam ser ensaiados no ambiente da demonstração. Para configurar e executar, siga o [README](README.md). O escopo corrente e as pendências estão em `.specs/IDEIA.md` e `.specs/ALTERAÇÕES NECESSARIAS.md`.
