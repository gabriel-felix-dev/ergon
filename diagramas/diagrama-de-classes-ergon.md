# Diagrama de classes do Ergon

Consolidação de [idealizacao-ergon-multi-tenant.md](../idealizacao-sistema/idealizacao-ergon-multi-tenant.md) e [idealizacao-de-classes.md](../idealizacao-classes/idealizacao-de-classes.md). A parte superior representa a administração global do Ergon; as demais classes representam dados de cada assistência técnica. Telas e relatórios não são entidades persistentes, portanto aparecem apenas nas operações e regras relevantes.

```mermaid
classDiagram
    direction TB

    class Administrador {
        +Id
        +Nome
        +Email
        +Celular
        +SenhaHash
        +bool Master
        +TipoAdministrador Tipo
        +bool Ativo
        +convidarAssistencia()
        +convidarAdministrador()
        +desativarAssistencia()
    }

    class TipoAdministrador {
        <<enumeration>>
        Master
        Comum
    }

    class ConviteCadastro {
        +Id
        +EmailDestino
        +TipoConvite Tipo
        +Token
        +DataEnvio
    }

    class TipoConvite {
        <<enumeration>>
        GerenteAssistencia
        AdministradorMaster
        AdministradorComum
    }

    class PlanoAssinatura {
        +Id
        +Nome
    }

    class Assinatura {
        +Id
        +IdAssistenciaTecnica
        +IdPlanoAssinatura
    }

    class CobrancaAssinatura {
        +Id
        +IdAssinatura
        +Mes
        +Ano
        +Valor
        +bool Paga
    }

    class AssistenciaTecnica {
        +Id
        +Nome
        +Documento
        +Email
        +Telefone
        +Endereco
        +bool Ativo
    }

    class Funcionario {
        +Id
        +IdAssistenciaTecnica
        +Nome
        +Documento
        +Email
        +Telefone
        +SenhaHash
        +bool Gerente
        +bool Ativo
        +criarOS()
        +registrarPagamento()
        +solicitarPeca()
        +emitirRelatorio()
    }

    class Cliente {
        +Id
        +IdAssistenciaTecnica
        +Nome
        +Documento
        +Email
        +Telefone
        +Endereco
        +SenhaHash
        +bool Ativo
        +acompanharOS()
    }

    class Dispositivo {
        +Id
        +IdCliente
        +Marca
        +Modelo
        +TipoDispositivo
    }

    class OrdemServico {
        +Id
        +IdAssistenciaTecnica
        +IdCliente
        +IdFuncionario
        +IdDispositivo
        +StatusOS Status
        +Diagnostico
        +ValorMaoDeObra
        +ValorPecas
        +PrazoConclusao
        +PrazoRealConclusao
    }

    class StatusOS {
        <<enumeration>>
        AguardandoInicioReparo
        EmReparo
        Finalizada
        Paga
    }

    class Pagamento {
        +Id
        +IdOrdemServico
        +IdFormaPagamento
        +Valor
        +Data
        +Status
    }

    class FormaPagamento {
        +Id
        +IdAssistenciaTecnica
        +Nome
    }

    class Receita {
        +Id
        +IdAssistenciaTecnica
        +Tipo
        +Valor
        +Data
        +Descricao
    }

    class Despesa {
        +Id
        +IdAssistenciaTecnica
        +Tipo
        +Valor
        +Data
        +Descricao
    }

    class Fornecedor {
        +Id
        +IdAssistenciaTecnica
        +Nome
        +Documento
        +Email
        +Telefone
    }

    class Peca {
        +Id
        +IdAssistenciaTecnica
        +IdFornecedor
        +Nome
        +Marca
        +Modelo
        +Quantidade
    }

    class SolicitacaoPeca {
        +Id
        +IdFuncionario
        +IdGerente
        +IdPeca
        +Status
        +DataSolicitacao
        +DataResposta
        +Descricao
        +Quantidade
    }

    class MovimentacaoEstoque {
        +Id
        +IdPeca
        +IdFuncionario
        +IdOrdemServico
        +TipoMovimentacao
        +Data
        +Quantidade
    }

    Administrador --> TipoAdministrador : possui tipo
    ConviteCadastro --> TipoConvite : possui tipo
    Administrador "1" -- "0..*" ConviteCadastro : envia
    Administrador "0..*" .. "0..*" AssistenciaTecnica : administra
    PlanoAssinatura "1" -- "0..*" Assinatura : contratado em
    AssistenciaTecnica "1" -- "0..*" Assinatura : contrata
    Assinatura "1" -- "0..*" CobrancaAssinatura : gera mensalmente

    AssistenciaTecnica "1" -- "1..*" Funcionario : possui
    AssistenciaTecnica "1" -- "0..*" Cliente : atende
    AssistenciaTecnica "1" -- "0..*" OrdemServico : registra
    AssistenciaTecnica "1" -- "0..*" FormaPagamento : oferece
    AssistenciaTecnica "1" -- "0..*" Receita : registra
    AssistenciaTecnica "1" -- "0..*" Despesa : registra
    AssistenciaTecnica "1" -- "0..*" Fornecedor : cadastra
    AssistenciaTecnica "1" -- "0..*" Peca : armazena

    Cliente "1" -- "1..*" Dispositivo : possui
    Cliente "1" -- "0..*" OrdemServico : solicita
    Dispositivo "1" -- "1..*" OrdemServico : atendido em
    Funcionario "1" -- "0..*" OrdemServico : responsavel por
    OrdemServico --> StatusOS : possui status

    OrdemServico "1" -- "0..1" Pagamento : recebe
    FormaPagamento "1" -- "0..*" Pagamento : utilizada em
    Fornecedor "1" -- "0..*" Peca : fornece

    Funcionario "1" -- "0..*" SolicitacaoPeca : solicita
    Funcionario "1" -- "0..*" SolicitacaoPeca : recebe como gerente
    Peca "1" -- "0..*" SolicitacaoPeca : solicitada

    Funcionario "1" -- "0..*" MovimentacaoEstoque : realiza
    Peca "1" -- "0..*" MovimentacaoEstoque : movimentada
    OrdemServico "1" -- "0..*" MovimentacaoEstoque : utiliza peca por meio de
```

## Decisões de modelagem

- **Administrador** é global. `Master = true` corresponde a `Tipo = Master`; somente esse perfil convida outros administradores e desativa assistências. `ConviteCadastro` representa os links de convite descritos na visão global.
- **Técnico e gerente** compartilham a classe `Funcionario`, conforme a idealização de classes. `Gerente = false` representa o técnico; `Gerente = true` habilita as operações gerenciais. O cliente tem classe e acesso próprios.
- **Assinatura e cobrança** foram incluídas para ligar assistência, plano contratado e cobranças mensais da visão global. Seus campos além dos vínculos básicos ainda precisam ser detalhados pelas regras de negócio. `CobrancaAssinatura` é distinta do `Pagamento` de uma OS.
- **Pagamento de OS** tem cardinalidade `0..1` enquanto uma OS ainda não foi paga, embora o texto da classe diga que cada OS tem um pagamento. Da mesma forma, uma peça nova pode ter `0..*` movimentações antes do primeiro uso.
- **Solicitação de peça** aponta para um solicitante, um gerente destinatário e uma peça, pois os atributos `IdFuncionario`, `IdGerente` e `IdPeca` são singulares. A frase sobre “um ou mais” em cada solicitação foi interpretada como cardinalidade inversa: cada funcionário ou gerente pode participar de várias solicitações.
- **Isolamento entre assistências:** cliente, funcionário, OS, fornecedor, peça, receita, despesa e forma de pagamento estão associados a uma única assistência. Dispositivo, pagamento, solicitação e movimentação herdam esse contexto por seus vínculos. Todas as referências de uma OS ou movimentação devem apontar para registros da mesma assistência.
- **Estoque:** a associação entre peça e OS é representada por `MovimentacaoEstoque`, que registra peça, funcionário, OS e quantidade. Os documentos especificam a retirada para uma OS; entradas e ajustes sem OS não foram detalhados neles.
