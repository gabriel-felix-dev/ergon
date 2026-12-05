# Ergon — estado do projeto

Atualizado em 05/12/2026 com base em `idealizacao-sistema/idealizacao-ergon-multi-tenant.md` da branch `documentacao` (commit `f2ee8b7220dba507faf1368a439578043a30e045`). A aplicação mantém React/Vite, Flask e PostgreSQL e amplia a administração existente com as áreas de gerente, técnico e cliente.

A operação contempla clientes, dispositivos, funcionários por convite, OSs, solicitações e respostas, peças, fornecedores, receitas, despesas, dashboard e relatórios. A API confere as permissões e o plano a cada acesso e aplica o tenant da sessão às consultas e aos relacionamentos. O cliente com mais de uma assistência escolhe o vínculo após autenticar.

O pagamento de OS concluída usa o total calculado pelo servidor, gera uma receita e não pode ser duplicado. Mudanças de status notificam o cliente por email. As desativações são lógicas, respeitam os vínculos pendentes e preservam o último gerente e o último Master ativos. Um Cron Trigger foi acrescentado para a emissão mensal de assinaturas a partir do dia 15.

O chat Premium consulta os dados autorizados do perfil. A integração opcional com a API Responses permite IA generativa após configurar uma chave e um modelo; sem essas configurações, funciona por consultas diretas. O provedor externo ainda precisa de ensaio real com a conta configurada.

Os resultados da validação estão em `.specs/VERSION.md`; o escopo e as pendências ficam em `.specs/IDEIA.md` e `.specs/ALTERAÇÕES NECESSARIAS.md`. A ordem de publicação está em [DEPLOY.md](DEPLOY.md). A migração `data-base/script/migracao-001-multi-tenant.sql` deve ser aplicada uma vez antes de publicar a API e o frontend novos. Os dados de produção não foram alterados nesta atualização local.
