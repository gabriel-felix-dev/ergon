# Sistema de Assistência Técnica Ergon

## Objetivo e separação dos dados

O Ergon atende várias assistências técnicas independentes. Cada assistência gerencia seus clientes, funcionários, dispositivos, ordens de serviço (OS), pagamentos, fornecedores, peças, estoque, receitas e despesas. Registros relacionados devem pertencer à mesma assistência; clientes e funcionários podem ter cadastros e acessos separados em assistências diferentes, inclusive com o mesmo e-mail.

O funcionário cadastra a OS diretamente após analisar o dispositivo e definir as informações do serviço.

## Assistências, funcionários e clientes

- A conta principal do sistema é a de um Adm Master, separada das contas de funcionário das assistências. Somente o administrador global pode cadastrar uma assistência. O Adm Master pode convidar funcionários comuns e novos gerentes para uma assistência.
- Cada assistência tem um ou mais funcionários. Existe uma única classe Funcionario; o atributo booleano Gerente determina as permissões do gerente.
- A criação de uma AssistenciaTecnica cria, no mesmo momento, seu funcionário gerente inicial, vinculado a ela e com Gerente igual a verdadeiro. Assim, a assistência já nasce com um gerente. Ela pode ter vários gerentes, mas deve manter pelo menos um gerente ativo. Ainda não foi definido como o gerente inicial cria sua senha.
- O gerente pode executar as funções do funcionário, exceto solicitar peça a outro gerente. Também cadastra fornecedores e peças, registra entradas e ajustes de estoque, gerencia receitas e despesas, responde a solicitações de peças e emite relatórios simples e avançados.
- O gerente cadastra o e-mail de um novo funcionário comum na própria assistência. O cadastro nasce com Gerente igual a falso e sem senha definida; o sistema envia a esse e-mail um link para concluir o cadastro.
- Pelo link, o funcionário completa seu cadastro e cria a senha de acesso àquela assistência. SenhaHash permanece vazio e o acesso fica inativo até essa conclusão. As regras de validade e reenvio do link do funcionário ainda não foram definidas.
- O funcionário pode criar e acompanhar OS, consultar estoque, registrar saídas e devoluções de peças, receber pagamentos, solicitar peças ao gerente e emitir relatórios simples.
- Um cliente novo só é cadastrado pelo funcionário durante a criação de sua primeira OS. Nesse ato, nome, e-mail e telefone são obrigatórios. O cliente e seu dispositivo ficam vinculados à assistência da OS.
- A criação da OS envia ao cliente um e-mail com a notificação e um link para completar o cadastro. Pelo link, ele informa documento e endereço, cria uma senha e ativa o acesso. Até a ativação, SenhaHash permanece vazio. A senha em texto legível não é armazenada.
- O link de ativação não expira por tempo, mas só pode ser usado uma vez. Um novo envio invalida o link anterior. Para clientes que já ativaram o acesso, novas OS geram apenas uma notificação, sem novo convite.
- Cada cliente acessa o sistema pelo endereço da assistência com a qual deseja interagir. O e-mail pode se repetir em assistências diferentes, mas cada cadastro de cliente possui sua própria senha e só dá acesso aos dados daquela assistência.
- O cliente pode consultar o status das próprias OS e alterar seus dados cadastrais. Ele não altera os dados das OS.
- Excluir a conta significa desativar o acesso, preservando cliente e histórico. A desativação é bloqueada enquanto houver OS em AguardandoInicioReparo, EmReparo ou Finalizada. Uma OS Paga ou Cancelada não bloqueia a desativação.

## Acesso por assistência

- Cada assistência possui um IdentificadorAcesso único e estável para compor seu endereço de entrada, por exemplo, /a/{identificador}/cliente/entrar e /a/{identificador}/funcionario/entrar. O endereço informa a assistência e o tipo de acesso antes da autenticação; não é necessário escolher a assistência a cada login.
- O link de ativação e as notificações de OS enviados ao cliente apontam para o endereço da respectiva assistência. O convite do novo funcionário também aponta para o endereço da assistência que o cadastrou. Em outra assistência, ele usa o endereço e o cadastro correspondentes àquele outro vínculo.
- Um funcionário pode ter registros separados em várias assistências, mesmo usando o mesmo e-mail. Cada registro Funcionario tem IdAssistenciaTecnica, SenhaHash e Ativo próprios; a autenticação de um vínculo não autoriza acesso ao outro. A senha em texto legível não é armazenada.
- O login procura uma conta ativa pelo conjunto assistência identificada no endereço, tipo de acesso e e-mail. Esse conjunto identifica no máximo uma conta. Quando a mesma pessoa for cliente e funcionária da mesma assistência, as páginas de entrada distintas identificam qual cadastro está sendo usado.
- Quem chegar apenas pelo endereço geral do Ergon precisará abrir o endereço da assistência desejada; o e-mail sozinho não identifica qual conta usar quando ele existir em mais de uma assistência.
- Depois da autenticação, a assistência validada fica vinculada à sessão. Em toda operação, o sistema verifica se a conta autenticada pode acessar os dados daquela assistência; alterar o identificador no endereço não concede acesso a outra assistência.

## Dispositivos

- Cada dispositivo pertence a um cliente e pode aparecer em várias OS ao longo do tempo. Na abertura da OS, o funcionário pode selecionar um cliente e um dispositivo já cadastrados ou cadastrar os novos.
- O cliente pode alterar os dados do dispositivo apenas se nenhuma OS ligada a ele estiver em AguardandoInicioReparo, EmReparo ou Finalizada. OS Paga e Cancelada não bloqueiam a alteração.
- Ao abrir uma OS, os dados de marca, modelo e tipo do dispositivo são copiados para ela. Assim, OS antigas continuam mostrando os dados da época da abertura, mesmo que o cadastro do dispositivo seja alterado depois.
- A exclusão de um dispositivo o retira do cadastro ativo, mas preserva o registro e os vínculos históricos. Ela obedece ao mesmo bloqueio por OS em andamento usado para a edição.

## Criação e ciclo da ordem de serviço

- O funcionário cria a OS diretamente, sem orçamento. A análise do dispositivo e a definição do serviço ocorrem antes de salvar a OS.
- Na abertura são obrigatórios: cliente com nome, e-mail e telefone; dispositivo com marca, tipo e modelo; descrição do serviço solicitado; diagnóstico; valor da mão de obra; valor das peças; prazo previsto de conclusão; e funcionário responsável pelo reparo.
- Cada OS pertence a uma assistência, um cliente, um dispositivo desse cliente e um funcionário responsável da mesma assistência. O responsável é definido na criação.
- O funcionário responsável por uma OS pode solicitar a um gerente da mesma assistência que seja substituído por outro funcionário daquela assistência. A solicitação não altera automaticamente o responsável. Ainda precisam ser definidos quem escolhe o substituto, como o gerente responde e quais dados da solicitação ficam registrados.
- Uma OS recém-criada recebe AguardandoInicioReparo. Os status são AguardandoInicioReparo, EmReparo, Finalizada, Paga e Cancelada.
- Finalizada indica que o reparo terminou; Paga indica que o pagamento integral foi registrado e que a OS foi encerrada pelo fluxo normal.
- O funcionário pode cancelar a OS antes de Finalizada. O gerente pode alterá-la ou cancelá-la a qualquer momento, inclusive após a finalização; suas mudanças não apagam o histórico.
- Os valores da mão de obra e das peças podem ser alterados antes do pagamento quando o serviço mudar. Toda alteração da OS registra autor, data, campo, valor anterior e novo valor.
- A data de recebimento do dispositivo registra quando ele foi recebido. O prazo previsto é definido na abertura. A data real de conclusão, a data de entrega e a data do pagamento só são registradas quando os respectivos eventos ocorrem.
- O dispositivo só pode ser entregue ao cliente depois que a OS estiver Paga. O cancelamento não apaga registros financeiros já existentes; eventuais correções de pagamento seguem a regra gerencial de correção.

## Pagamento e receita da OS

- Uma OS pode ter no máximo um Pagamento. O registro só é criado depois que a OS chega a Finalizada e o cliente efetua o pagamento.
- O pagamento quita integralmente ValorMaoDeObra + ValorPecas; não há pagamento parcial. Pagamento não possui atributo Status. Após o registro, a OS passa a Paga.
- Cada pagamento usa uma FormaPagamento cadastrada na assistência. A assistência recebe as mesmas opções iniciais das demais e pode acrescentar ou retirar opções para uso futuro. Retirar uma opção já utilizada não modifica pagamentos antigos.
- O registro do pagamento cria automaticamente uma Receita vinculada a ele, com o mesmo valor e data, classificada pelo tipo padrão Serviço de OS da assistência. Outras receitas podem ser cadastradas manualmente pelo gerente, sem vínculo com pagamento.
- Somente o gerente pode corrigir valor ou forma de um pagamento. A correção atualiza a receita vinculada quando necessário e registra autor, data, campo, valor anterior e novo valor.
- Um pagamento registrado não pode ser excluído.
- O sistema registra pagamentos; não executa cobrança nem processamento financeiro.

## Fornecedores, peças e estoque

- Cada fornecedor pertence a uma assistência. Uma peça só pode ser cadastrada depois que seu fornecedor existir e está vinculada a um único fornecedor. A assistência da peça é a do fornecedor; a peça não possui IdAssistenciaTecnica próprio.
- Peça, funcionário e OS envolvidos em uma movimentação devem pertencer ao contexto da mesma assistência.
- O gerente registra a entrada ao cadastrar ou repor peças e pode registrar ajustes de quantidade. Funcionário e gerente registram a saída para uso em OS e a devolução ao estoque.
- Cada entrada, saída, devolução e ajuste gera uma MovimentacaoEstoque com peça, funcionário, tipo, data e quantidade. A saída identifica a OS em que a peça foi usada; a devolução identifica a OS de origem. Entrada e ajuste não têm OS.
- TipoMovimentacao possui Entrada, SaidaParaOS, Devolucao e Ajuste. Toda peça usada numa OS deve ter uma saída registrada. Movimentações atualizam a quantidade em estoque e não podem deixá-la negativa.
- A relação entre peça e OS é rastreada pelas movimentações, sem duplicar o uso em uma associação independente.

## Solicitação de peça

- Um funcionário pode solicitar uma peça a um gerente específico da mesma assistência. O gerente não solicita peça a outro gerente.
- A solicitação registra solicitante, gerente destinatário, quantidade, descrição, data de solicitação, data de resposta e status.
- Uma solicitação pode apontar para uma peça cadastrada ou descrever uma peça ainda não cadastrada. Nesse segundo caso, IdPeca fica vazio e a descrição deve identificá-la.
- Os status são Pendente, Aprovada e Recusada. Aprovar registra a resposta do gerente; não compra nem adiciona a peça automaticamente ao estoque.

## Receitas, despesas, tipos e relatórios

- Receitas e despesas pertencem a uma assistência e registram tipo, valor, data e descrição.
- TipoReceita e TipoDespesa são classes cadastráveis, cada uma com Id, Nome e vínculo com a assistência. Toda assistência recebe listas iniciais próprias e pode personalizá-las. A remoção de um tipo já utilizado é bloqueada para preservar as referências.
- O gerente pode cadastrar receitas e despesas. As receitas provenientes de pagamento de OS são geradas automaticamente conforme a regra de pagamento.
- Funcionários emitem relatórios simples; gerentes emitem relatórios simples e avançados. O conteúdo específico desses relatórios será definido posteriormente.
- Os status de OS e solicitação e os tipos de movimentação são fixos e compartilhados entre assistências. Formas de pagamento e tipos de receita e despesa começam com opções comuns, mas são configurados por assistência.

## Diagrama de classes

```mermaid
classDiagram
    class AssistenciaTecnica {
        Id
        IdentificadorAcesso
        Nome
        Documento
        Email
        Telefone
        Endereco
    }

    class Cliente {
        Id
        IdAssistenciaTecnica
        Nome
        Documento
        Email
        Telefone
        Endereco
        SenhaHash
        Ativo
    }

    class Funcionario {
        Id
        IdAssistenciaTecnica
        Nome
        Documento
        Email
        Telefone
        Gerente
        SenhaHash
        Ativo
    }

    class Dispositivo {
        Id
        IdCliente
        Marca
        Modelo
        TipoDispositivo
        Ativo
    }

    class OrdemServico {
        Id
        IdAssistenciaTecnica
        IdCliente
        IdFuncionario
        IdDispositivo
        Status
        DescricaoServicoSolicitado
        Diagnostico
        ValorMaoDeObra
        ValorPecas
        PrazoConclusao
        DataDispositivoRecebido
        DataRealConclusao
        DataEntregaDispositivo
        MarcaDispositivoNaAbertura
        ModeloDispositivoNaAbertura
        TipoDispositivoNaAbertura
    }

    class AlteracaoOS {
        Id
        IdOrdemServico
        IdFuncionario
        Data
        Campo
        ValorAnterior
        ValorNovo
    }

    class Pagamento {
        Id
        IdOrdemServico
        IdFormaPagamento
        Valor
        Data
    }

    class CorrecaoPagamento {
        Id
        IdPagamento
        IdGerente
        Data
        Campo
        ValorAnterior
        ValorNovo
    }

    class FormaPagamento {
        Id
        IdAssistenciaTecnica
        Nome
        Ativo
    }

    class Receita {
        Id
        IdAssistenciaTecnica
        IdTipoReceita
        IdPagamento
        Valor
        Data
        Descricao
    }

    class TipoReceita {
        Id
        IdAssistenciaTecnica
        Nome
    }

    class Despesa {
        Id
        IdAssistenciaTecnica
        IdTipoDespesa
        Valor
        Data
        Descricao
    }

    class TipoDespesa {
        Id
        IdAssistenciaTecnica
        Nome
    }

    class Fornecedor {
        Id
        IdAssistenciaTecnica
        Nome
        Documento
        Email
        Telefone
    }

    class Peca {
        Id
        IdFornecedor
        Nome
        Marca
        Modelo
        Quantidade
    }

    class SolicitacaoPeca {
        Id
        IdFuncionario
        IdGerente
        IdPeca
        Status
        DataSolicitacao
        DataResposta
        Descricao
        Quantidade
    }

    class MovimentacaoEstoque {
        Id
        IdPeca
        IdFuncionario
        IdOrdemServico
        TipoMovimentacao
        Data
        Quantidade
    }

    class StatusOS {
        <<enumeration>>
        AguardandoInicioReparo
        EmReparo
        Finalizada
        Paga
        Cancelada
    }

    class StatusSolicitacaoPeca {
        <<enumeration>>
        Pendente
        Aprovada
        Recusada
    }

    class TipoMovimentacao {
        <<enumeration>>
        Entrada
        SaidaParaOS
        Devolucao
        Ajuste
    }

    AssistenciaTecnica "1" -- "0..N" Cliente : atende
    AssistenciaTecnica "1" -- "1..N" Funcionario : possui
    AssistenciaTecnica "1" -- "0..N" OrdemServico : registra
    AssistenciaTecnica "1" -- "0..N" Fornecedor : cadastra
    AssistenciaTecnica "1" -- "0..N" Receita : registra
    AssistenciaTecnica "1" -- "0..N" Despesa : registra
    AssistenciaTecnica "1" -- "0..N" TipoReceita : configura
    AssistenciaTecnica "1" -- "0..N" TipoDespesa : configura
    AssistenciaTecnica "1" -- "0..N" FormaPagamento : configura

    Cliente "1" -- "1..N" Dispositivo : possui
    Cliente "1" -- "1..N" OrdemServico : solicita
    Dispositivo "1" -- "1..N" OrdemServico : atendido em
    Funcionario "1" -- "0..N" OrdemServico : responsavel
    OrdemServico "1" -- "0..N" AlteracaoOS : tem
    Funcionario "1" -- "0..N" AlteracaoOS : registra

    OrdemServico "1" -- "0..1" Pagamento : recebe
    FormaPagamento "1" -- "0..N" Pagamento : utilizada em
    Pagamento "0..1" -- "1" Receita : gera
    Pagamento "1" -- "0..N" CorrecaoPagamento : tem
    Funcionario "1" -- "0..N" CorrecaoPagamento : realiza como gerente
    TipoReceita "1" -- "0..N" Receita : classifica
    TipoDespesa "1" -- "0..N" Despesa : classifica

    Fornecedor "1" -- "0..N" Peca : fornece
    Funcionario "1" -- "0..N" SolicitacaoPeca : solicita
    Funcionario "1" -- "0..N" SolicitacaoPeca : recebe como gerente
    Peca "0..1" -- "0..N" SolicitacaoPeca : solicitada

    Funcionario "1" -- "0..N" MovimentacaoEstoque : realiza
    OrdemServico "0..1" -- "0..N" MovimentacaoEstoque : vinculada
    Peca "1" -- "0..N" MovimentacaoEstoque : movimentada

    note for AssistenciaTecnica "Criacao inclui um Funcionario gerente inicial."
    note for Cliente "SenhaHash vazio ate a ativacao; Ativo controla acesso."
    note for Funcionario "Gerente cadastra o funcionario comum; SenhaHash fica vazio e acesso inativo ate concluir o convite da assistencia."
    note for Dispositivo "Exclusao logica; OS conserva os dados da abertura."
    note for Peca "Assistencia obtida pelo fornecedor; estoque nao pode ser negativo."
    note for MovimentacaoEstoque "OS obrigatoria para SaidaParaOS e Devolucao; ausente para Entrada e Ajuste."
    note for FormaPagamento "Retirada das opcoes preserva pagamentos anteriores."
```
