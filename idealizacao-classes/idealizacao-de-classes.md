**Sistema de Assistência Técnica Ergon**

O intuito do sistema é ser usado por assistências técnicas para gerenciar Clientes, Funcionários, Ordens de Serviço (OS), Fornecedores, Entradas e Saídas de dinheiro, Peças em estoque e emissão de relatórios.


Entidades:

- **Assistência Técnica**:	

  - Atributos:

    - Id

    - Nome

    - Documento

    - Email

    - Telefone

    - endereco

  - Cardinalidades

    - a Assistência Técnica tem um ou mais Funcionários;

    - a Assistência Técnica tem zero ou mais Receitas;

    - a Assistência Técnica tem zero ou mais Despesas;

    - a Assistência Técnica tem zero ou mais Peças;

    - a Assistência Técnica tem zero ou mais Fornecedor;

    - a Assistência Técnica tem zero ou mais OS;

- **Cliente**:

  - Atributos:

    - Id

    - IdAssistenciaTecnica

    - Nome

    - Documento

    - Email

    - Telefone

    - Endereco

    - Ativo (bool) 

  - Ações:

    - Acessar o sistema;

    - Acompanhar as suas Oss;

    - Se cadastrar no sistema;

  - Cardinalidades:

    - o Cliente tem um ou mais Dispositivos;

    - o Cliente tem zero ou mais OS;

    - o Cliente pertence a uma Assistência Técnica;

- **Funcionário (Gerente = False)**: 

  - Atributos:

    - Id

    - IdAssistenciaTecnica

    - Nome

    - Documento

    - Emial

    - Telefone

    - Gerente (bool) = False

    - Ativo (bool)

  - Ações:

    - criar uma OS;

    - receber um Pagamento;

    - emitir relatórios simples;

    - verificar Estoque – Consulta de Peças por de relatórios;

    - enviar a solicitação de uma Peça que está em falta ao Gerente;

    - movimentar Peças do estoque para serem usadas em uma OS;

    - ser responsável por zero ou mais OS;

  - Cardinalidades:

    - o Funcionário tem zero ou mais OS;

    - o Funcionário é de uma Assistência Técnica;

    - o Funcionário pode ter zero ou mais solicitação de Peça;

- **Funcionário (Gerente = True)**: 

  - Atributos:

    - Id

    - IdAssistenciaTecnica

    - Nome

    - Documento

    - Emial

    - Telefone

    - Gerente (bool) = True

    - Ativo (bool)

  - Ações:

    - emitir relatórios simples e avançados;

    - verificar Estoque – Consulta de Peças por de relatórios;

    - receber solicitações de Peças de Funcionários;

    - cadastrar Fornecedor (CRUD);

    - cadastrar Peça (CRUD);

    - cadastra Receitas e Despesas (CRUD);

  - Cardinalidades:

    - o Gerente é de uma Assistência Técnica;

    - o Gerente pode ter zero ou mais solicitação de Peça;

- **Dispositivo**: 

  - Atributos:

    - Id

    - Marca

    - Modelo

    - TipoDispositivo

  - Cardinalidade:

    - o Dispositivo é de uma ou mais OS;

    - o Dispositivo é de um Cliente;

- Ordem de Serviço (OS): 

  - **Atributos**: 

    - Id

    - IdAssistenciaTecnica

    - IdCliente

    - IdFuncionario

    - IdDispositivo

    - Status

    - Diagnostico

    - ValorMaoDeObra

    - ValorPecas

    - PrazoConclusao

    - PrazoRealConclusao

  - Cardinalidade:

    - a OS é de uma Cliente;

    - a OS é de um Funcionário;

    - a OS é de uma Assistência Técnica;

    - a OS tem um Dispositivo;

    - a OS tem zero ou mais Peças utilizadas;

    - a OS tem um Pagamento;

    - a OS tem zerou ou várias Movimentações de Peça;

- **Pagamento**:

  - Atributos:

    - Id

    - IdOrdemServico

    - IdFormaPagamento

    - Valor

    - Data

    - Status

  - Cardinalidades:

    - o Pagamento tem uma OS

    - o Pagamento tem uma de FormaPagamento

- **FormaPagamento**:

  - Atributos:

    - Id

    - Nome

  - Cardinalidades:

    - a FormaPagamento tem zero ou mais Pagamento

- **Receita**:

  - Atributos:

    - Id

    - Tipo

    - Valor

    - Data

    - Descricao

  - Cardinalidade:

    - a Receita é de uma Assistência Técnica;

- **Despesa**:

  - Atributos:

    - Id

    - Tipo

    - Valor

    - Data

    - Descricao

  - Cardinalidade:

    - a Despesa é de uma Assistência Técnica;

- **Peça**:

  - Atributos:

    - Id

    - IdFornecedor

    - Nome

    - Marca

    - Modelo

    - Quantidade

  - Cardinalidade:

    - a Peça é de uma Assistência Técnica;

    - a Peça é de uma ou mais OS;

    - a Peça é de um Fornecedor;

    - a Peça pode está em zero ou mais Solicitações de Peça

- **Fornecedor**:

  - Atributos:	

    - Id

    - Nome

    - Documento

    - Email

    - Telefone

  - Cardinalidade:

    - o Fornecedor tem zero ou mais Peças;

- **Solicitação de Peça**:

  - Atributos:

    - Id

    - IdFuncionario

    - IdGerente

    - IdPeça

    - Status

    - DataSolicitacao

    - DataResposta

    - Descricao

    - Quantidade

  - Cardinalidade

    - a Solicitação de Peça tem um ou mais Funcionário;

    - a Solicitação de Peça tem um ou mais Gerente;

- **Movimentação de Estoque**:

  - Atributo:

    - Id

    - IdPeça

    - IdFuncionario

    - IdOrdemServico

    - TipoMovimentacao

    - Data

    - Quantidade

  - Cardinalidade:

    - a Movimentação é feita por um Funcionário;

    - a Movimentação tem uma OS;

    - a Movimentação tem uma Peça;

  - Regras adicionais:

- **Cadastro de OS**: 

  - Registro direto de OS: O Funcionário poderá registrar diretamente as informações de um Cliente e de seu aparelho no sistema para cadastrar uma OS no sistema;

  - A OS cadastrada já terá passada pela analise do Funcionário e será iniciada com o status “Aguardando Início Reparo”;

- **Cadastro do Cliente e do Dispositivo**: os cadastros podem ocorrer de duas maneiras: 

  - Solicitação de OS: Quando o Funcionário registrar uma OS ele deverá informar obrigatoriamente o nome, e-mail e telefone do Clinete, bem como a Marca do Dispositivo, Tipo, Modelo e qual serviço deverá ser prestado no Aparelho;

- **Gerente**:

  - tem todas as funções do Funcionário (com exceção a opção de solicitação de Peça a um Gerente);

  - Haverá apenas uma entidade **Funcionário**, mas ela tem um **atributo **chamado **Gerente de tipo booliano. O Funcionário só será um Gerente se o atributo Gerente for True. Caso contrário, ele será um Funcionário simples. Os acessos são diferentes para cada Funcionário.**

- **Status de uma OS**: 

  - Aguardando Início Reparo: Após o Funcionário realizar o cadastro da OS com as informações do Cliente e do Dispositivo;

  - Em Reparo: Quando o Funcionário inicia o processo de reparo no Dispositivo;

  - Finalizada: Quando o Funcionário tiver concluído o serviço no Dispositivo;

  - Paga: Quando o Cliente tiver pago o pelo serviço;

  - A OS é finalizada quando o status Paga é alcançado.

- **Peça**:

  - a Peça é usada em um reparo de uma OS;

  - a Peça tem que ser rastreada no sistema para saber qual Funcionário usou ela e em qual OS é ela foi utilizada;

  - também deve ser possível rastrear a solicitação de uma Peça feita por um Funcionário ao Gerente;

- Fornecedor:

  - o Fornecedor é quem vende uma Peça para a Assistência Técnica;

  - a existência de um Fornecedor no sistema da Assistência é para que o Gerente tenha controle dos contatos e saiba a quem pedir determinada Peça;

- Solicitação de Peça:

  - Solicitada por um Funcionário para um Gerente.

  - Deve ser possível rastrear quem solicitou, a quem solicitou, quando solicitou, quando foi respondido, qual a quantidade e o que foi solicitado.

- Movimentação de estoque:

  - Ação realizada por um Funcionário quando retira uma Peça do estoque.

  - Deve ser possível rastrear quem retirou, quando retirou, o qual peça foi retirada, em qual serviço foi usado, a quantidade, a data e qual o tipo da movimentação;

- Pagamentos:

  - O sistema não terá funcionalidades de gestão de pagamentos, apenas fará o registro deles.

