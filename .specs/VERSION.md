# Atualização multi-tenant — 05/12/2026

Referência: `idealizacao-sistema/idealizacao-ergon-multi-tenant.md`, branch `documentacao`, commit `f2ee8b7220dba507faf1368a439578043a30e045`. O número de versão do aplicativo permanece em `0.1.0` até o encerramento das alterações solicitado pelo responsável.

Implementadas as áreas de gerente, técnico e cliente, o isolamento por assistência e os recursos dos planos Básico/Premium. Inclui equipe por convite, clientes/dispositivos, OSs com reserva de peças, solicitações/respostas, pagamento idempotente com receita, fornecedores/financeiro, relatórios e chat com contexto autorizado. A integração opcional de IA usa API Responses; sem configuração externa, o chat faz consultas diretas. Acrescentados Cron Trigger de assinaturas e empacotamento restrito aos módulos da API.

Verificação local: **26 testes Python aprovados** (18 operacionais, 1 jornada administrativa, 5 de autenticação/agendamento e 2 do adaptador de IA); jornadas por Chrome de gerente, técnico, cliente e Master, incluindo celular, OS, solicitação de peça sem perder o formulário, pagamento, receita, primeira senha, chat e isolamento; build React/Vite e empacotamento do Worker em modo `--dry-run` aprovados. No runtime local do Cloudflare Workers, `/api/health`, login de gerente via PostgreSQL local e disparo manual do evento agendado retornaram sucesso. O pacote final fica próximo de 1 MB compactado, excluindo scripts locais e testes.

Os testes cobrem acessos entre tenants, perfis, limites de plano, revogação de sessão, confirmação de email, transações, pagamento simultâneo, reserva/devolução de estoque e preservação da receita. O contrato de IA usa respostas simuladas, sem chamada ou cobrança externa. A migração foi aplicada em bancos locais descartáveis antes das jornadas.

Limites: banco e serviços de produção não foram modificados. Aplicar a migração, publicar e verificar Cron/SMTP/IA real continua sendo uma etapa do ambiente, detalhada em `DEPLOY.md`. O roteiro local não comprova entrega de email ou execução de Cron na Cloudflare.

## Histórico anterior

# Versão administrativa — 29/11/2026

Implementada a área global de administradores em React, Flask e PostgreSQL, substituindo o protótipo local anterior. API, esquema, interface, autenticação, convites, planos, cobranças, relatórios e testes de integração estão no repositório. Teste integrado com PostgreSQL descartável: aprovado. Testes unitários de autenticação: aprovados. Build React/Vite: aprovado. Na demonstração local, frontend, API e caixa de emails responderam por HTTP; login, convites enviados ao SMTP local, cadastro de assistências, geração de cobranças e registro de um pagamento funcionaram. A jornada completa por cliques no navegador e SMTP externo ainda não foram validados.

## Histórico do protótipo anterior

# Versão do Ergon

## Estado atual

Em 14/10/2026, a branch `prototipo-local` contém a implementação do recorte de demonstração local: solicitação iniciada pelo cliente, resposta da equipe, decisão por link, OS automática e registro manual do pagamento. A sintaxe Python, importação Flask, rota de saúde, quatro testes de autenticação, validação sintática do esquema SQL, build Vite e envio para capturador SMTP local passaram nesta sessão. **Ainda não foi executada a jornada integrada com PostgreSQL**, pois este computador não tem banco configurado. Entrega por conta SMTP real também não foi testada. Publicação em Cloudflare está fora do critério desta versão.

## Funcionalidades

- Cadastro inicial da assistência com primeiro gerente; consulta, edição e desativação pela equipe autorizada.
- Convite de funcionário por email; ele completa cadastro e cria a senha. CRUD lógico de funcionário, cliente e aparelho.
- Login JWT de equipe e cliente; recuperação de senha por código enviado por email.
- Solicitação online em formulário único, com cadastro de cliente, aparelho e orçamento na mesma transação.
- Resposta da equipe, correção antes da decisão, link individual por email e vencimento após 48 horas.
- OS criada somente após aprovação, listada pelo cliente, com etapas de recebimento, reparo, previsão, conclusão, entrega, cancelamento/desistência e pagamento manual.

## Modelo de dados do recorte local

- `Funcionario.SenhaHash`, `Cliente.SenhaHash` e `VersaoSessao` para contas com JWT.
- `ConviteFuncionario` e `RecuperacaoSenha` para links e códigos de uso único.
- `Orcamento.AcessoTokenHash` para o link único do cliente.
- `Cliente.Documento` e `Aparelho.TipoAparelho` opcionais para viabilizar o formulário online de seis campos.
- Desativação lógica dos cadastros com histórico.
- Processamento do vencimento no acesso ao orçamento, sem agendador.

## Limites atuais

- O envio depende de SMTP configurado. A confirmação da solicitação, a resposta do orçamento e a criação da OS são enviadas na mesma transação do respectivo registro.
- O vencimento é processado na próxima consulta ou tentativa de decisão, sem tarefa em segundo plano.
- O smoke antigo em `back-end/tests/system_smoke.py` precisa ser adaptado ao contrato de convite e login do cliente antes de ser executado com banco de teste.
- `RESUMO_DO_PROJETO.md` descreve uma execução anterior e serve como histórico, não como estado atual de validação.
