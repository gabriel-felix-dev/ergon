# Escopo atual do Ergon: visão dos administradores

Atualizado em 29/11/2026 por solicitação do responsável. Esta etapa substitui o protótipo local anterior focado na operação da assistência. A referência funcional é `idealizacao-sistema/idealizacao-ergon-multi-tenant.md` na branch `documentacao`; as regras técnicas e de banco desta pasta continuam aplicáveis.

## Entrega atual

- Área web de Administradores Master e Comum em React, Flask e PostgreSQL.
- Login, recuperação de senha por email, cadastro de administradores e gerentes por convite.
- Cadastro de assistência concluído pelo gerente convidado, com plano de assinatura.
- Gestão de assistências, cobrança mensal, pagamentos registrados manualmente, dashboard e relatórios CSV.
- Permissões específicas: Master gerencia administradores e planos e desativa assistências; Comum não acessa essas operações. Ambos podem convidar assistências, ver indicadores e gerenciar cobranças.
- Desativação lógica de assistências e administradores, preservando histórico. Bloqueio de desativação de assistência com cobrança em aberto.

## Limites desta etapa

Gerentes, técnicos e clientes são citados no documento de idealização como usuários do lado da assistência. O cadastro inicial do gerente existe nesta entrega, mas as telas operacionais desses três perfis não estão incluídas na área administrativa.

## Decisões de implementação

- Planos têm nome e valor mensal configurados por Master. A cobrança copia o valor do plano no momento da emissão. Alterações de plano afetam apenas emissões futuras.
- O primeiro Master é criado por comando local com dados em variáveis de ambiente. Não existe registro público de administrador.
- Convites são de uso único e sem prazo de expiração; reenvio invalida o anterior. Recuperação de senha tem prazo de 30 minutos e uso único.
- A emissão idempotente ocorre a partir do dia 15, ao acessar as telas administrativas e por comando que deve ser agendado diariamente para funcionamento independente de acessos.
- A equipe registra a quitação manualmente; o Ergon não processa pagamentos.

## Validação

A jornada de integração usa um PostgreSQL descartável e simula o envio de email para verificar convites, permissões, cobrança, desativação e recuperação. A compilação React verifica a sintaxe da interface. A validação manual de navegador e SMTP real depende da configuração do ambiente de demonstração.
