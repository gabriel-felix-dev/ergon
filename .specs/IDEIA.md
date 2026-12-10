# Escopo atual do Ergon: administração e operação multi-tenant

Atualizado em 05/12/2026 por solicitação do responsável para implementar a idealização da branch `documentacao`. A referência funcional é `idealizacao-sistema/idealizacao-ergon-multi-tenant.md`; as regras técnicas e de banco desta pasta continuam aplicáveis. As fases operacionais passam a integrar a entrega atual.

## Entrega atual

- Área web de Administradores Master e Comum em React, Flask e PostgreSQL.
- Login, recuperação de senha por email, cadastro de administradores e gerentes por convite.
- Cadastro de assistência concluído pelo gerente convidado, com plano de assinatura.
- Gestão de assistências, cobrança mensal, pagamentos registrados manualmente, dashboard e relatórios CSV.
- Permissões específicas: Master gerencia administradores e planos e desativa assistências; Comum não acessa essas operações. Ambos podem convidar assistências, ver indicadores e gerenciar cobranças.
- Desativação lógica de assistências e administradores, preservando histórico. Bloqueio de desativação de assistência com cobrança em aberto.
- Áreas de gerente, técnico e cliente, com autenticação por email/senha e contexto de uma assistência por sessão.
- Clientes e dispositivos, equipe por convite, OSs com responsável, solicitações e respostas, peças e registro manual do pagamento de OS concluída com receita automática.
- Básico: R$ 300, 1 gerente e 5 técnicos ativos. Premium: R$ 500, funcionários sem limite, fornecedores, receitas, despesas, análises e relatórios.
- Chat Premium para informar gerentes e técnicos sobre os dados autorizados da assistência, conforme esclarecimento do responsável nesta solicitação. O técnico não consulta dados financeiros gerais.

## Limites desta etapa

Não há processamento bancário: pagamentos continuam sendo registros manuais. O chat consulta informações, sem executar alterações. IA generativa depende de um provedor configurado; consultas diretas funcionam sem ele. Publicação e migração em produção seguem o roteiro de `DEPLOY.md` e não ocorrem automaticamente ao editar o código.

## Decisões de implementação

- Planos têm nome e valor mensal configurados por Master. A cobrança copia o valor do plano no momento da emissão. Alterações de plano afetam apenas emissões futuras.
- O primeiro Master é criado por comando local com dados em variáveis de ambiente. Não existe registro público de administrador.
- Convites administrativos mantêm uso único sem vencimento. Convites operacionais têm prazo de 24 horas; recuperação, primeira senha e confirmação de email de cliente têm prazo de 30 minutos. Reenvio invalida o convite anterior.
- O período de arrecadação vence no dia 15 do próprio mês. A emissão automática idempotente prepara o próximo período no último dia do mês anterior, pelo Cron Trigger diário do Worker, ao acessar as telas administrativas ou por comando local. A emissão manual exige revisão e confirmação; a simulação baixa um PDF sem emitir cobranças.
- A equipe registra a quitação manualmente; o Ergon não processa pagamentos.
- Dados pessoais do cliente são separados por vínculo; a conta de acesso é identificada pelo email. Trocar o email requer confirmação no novo endereço e altera somente o vínculo selecionado.
- A troca para Básico exige que a equipe já respeite seus limites. O último gerente ativo não pode ser desativado ou rebaixado.
- A OS reserva uma unidade da peça selecionada; troca, remoção ou cancelamento ajustam o estoque. Pagamentos e receitas de OS paga são preservados.
- A adaptação conserva MVC: React apresenta as telas, as rotas Flask coordenam HTTP/JSON e os serviços concentram regras e SQL transacional. Não foi acrescentado um framework novo.

## Validação

A validação usa PostgreSQL local descartável, envio de email simulado, roteiro por navegador e empacotamento do Worker sem publicação. Resultados e limites da verificação ficam em `VERSION.md`.

- Exclusão total de cobranças de um período é exclusiva do Master, exige confirmação da competência e é bloqueada se houver pagamento. A competência pode ser emitida novamente após a exclusão; não existe cancelamento global permanente.
