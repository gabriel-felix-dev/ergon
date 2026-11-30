# Aplicação do ambiente de nuvem no Projeto Integrador Ergon

## Situação do projeto

O Ergon é um sistema web para administrar assistências técnicas. O sistema Ergon é uma área para os administradores do tipo Master e Comum, com interface React/Vite, API Flask em Python e banco PostgreSQL. Ela permite gerenciar assistências e planos, enviar convites, recuperar senhas, acompanhar cobranças e registrar pagamentos manualmente.

Os projeto tem uma **arquitetura de implantação em nuvem** com Cloudflare Pages para a interface, Cloudflare Workers para a API e Supabase para o PostgreSQL.

## Serviços e responsabilidades

| Componente | Aplicação no Ergon |
| --- | --- |
| Navegador do usuário | Baixa os arquivos da interface por HTTPS, executa o React e envia requisições à API. |
| Cloudflare Pages | Hospeda os arquivos estáticos gerados por `npm run build` no front-end. |
| Cloudflare Workers | Executa a API Flask por meio do adaptador WSGI definido em `back-end/worker.py`. O arquivo `back-end/wrangler.jsonc` contém a configuração inicial desse Worker. |
| Supabase PostgreSQL | GUarda os dados persistentes de administradores, assistências, planos, convites e cobranças. A API acessa o banco por SQL usando a `DATABASE_URL`; o navegador não se conecta diretamente a ele. |
| Serviço SMTP | Envia os links de convite e recuperação de senha gerados pela API. O provedor e suas credenciais precisam ser configurados no ambiente de implantação. |

## Diagrama de implantação previsto

```mermaid
flowchart LR
    U["Usuário<br/>Navegador com React"]

    subgraph CF[Cloudflare]
        P["Pages<br/>Arquivos HTML, CSS e JavaScript"]
        W["Workers<br/>Python + adaptador WSGI + API Flask"]
    end

    subgraph SB[Supabase]
        DB[("PostgreSQL<br/>Dados do Ergon")]
    end

    M["Provedor SMTP<br/>Convites e recuperação de senha"]

    U -->|"HTTPS: carrega a interface"| P
    U -->|"HTTPS: /api, JSON e JWT"| W
    W -->|"SQL sobre conexão PostgreSQL com TLS"| DB
    W -->|"SMTP configurado na API"| M
    M -->|"Email com link para a interface"| U
```

O fluxo começa com o acesso do usuário à interface hospedada no Pages. O código React roda no navegador e chama as rotas `/api` do Flask. A API valida a autenticação e as permissões, consulta ou altera os dados no PostgreSQL e devolve a resposta em JSON. Convites e recuperação de senha acionam o envio de email pelo serviço SMTP. O frontend aceita `VITE_API_URL` para apontar para a API publicada; a API restringe a origem permitida por `FRONTEND_ORIGIN`.

