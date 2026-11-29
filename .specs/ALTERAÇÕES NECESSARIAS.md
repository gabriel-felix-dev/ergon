# Pendências da área administrativa do Ergon

Atualizado em 29/11/2026. A implementação corrente segue o escopo de `.specs/IDEIA.md`. As pendências do antigo protótipo operacional foram substituídas por esta lista; o histórico permanece no Git.

## Para a demonstração local

- Configurar um PostgreSQL da demonstração com `data-base/script/script-ergon.sql` e guardar `DATABASE_URL` fora do Git.
- Configurar uma conta SMTP para entrega real de convites e recuperação e executar a jornada no navegador com os emails da apresentação.
- Definir valores dos planos de assinatura com o responsável e cadastrá-los como Master.
- Configurar um agendador diário para `back-end/generate_charges.py` se a emissão no dia 15 precisar acontecer sem nenhum administrador acessar o sistema.
- Validar a apresentação visual e os filtros em navegador real. A compilação do frontend e o teste de integração da API passaram, mas não substituem essa verificação.

## Evolução futura

A operação interna das assistências para gerente, técnico e cliente é outra etapa. O documento na branch `documentacao` encerra essa seção de modo incompleto, portanto suas regras precisarão ser concluídas antes da implementação.
