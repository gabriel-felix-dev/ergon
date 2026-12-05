# Pendências para disponibilizar a atualização multi-tenant

Atualizado em 05/12/2026. O escopo implementado está em `IDEIA.md` e os resultados de verificação em `VERSION.md`.

## Ambiente publicado

- Conferir backup/restauração e aplicar `data-base/script/migracao-001-multi-tenant.sql`, uma vez, no banco publicado.
- Revisar a categoria dos planos existentes e os valores antes da demonstração; o documento define Básico R$ 300 e Premium R$ 500.
- Publicar a API e depois o frontend, seguindo `DEPLOY.md`, e confirmar o Cron Trigger e uma execução nos logs da Cloudflare.
- Ensaiar convites, primeira senha, recuperação e notificações de status com SMTP real no ambiente atualizado. Os testes desta alteração usam captura local.
- Para IA generativa, escolher/configurar `CHATBOT_MODEL` e `CHATBOT_API_KEY` no backend e testar a conta do provedor. O chat por consulta direta já independe dessas configurações.
- Retestar com os dados da apresentação antes de 10/12. A versão final numerada será definida ao término das alterações solicitadas pelo responsável.

## Decisões que dependem do responsável

O uso do chat para consultas por gerente e técnico foi confirmado. A escolha da conta, modelo e limite de gastos do provedor de IA ainda depende de configuração pelo responsável; nenhuma chave deve ser enviada ao chat ou ao repositório.
