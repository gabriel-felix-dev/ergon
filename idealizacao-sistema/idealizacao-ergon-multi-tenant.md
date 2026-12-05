**Ergon: Sistema para Gerenciamento de Assistências Técnicas**




O sistema Ergon usa de uma arquitetura Multi-Tenant e será usado na web. O sistema tem como ideia administrar Assistências Técnicas cadastradas controlando a quantidade e pagamentos das assinaturas dos planos contratados pelas assistências.


O sistema Ergon será usado apenas por **Administradores Masters e Comuns**. Cada um terá sua visão de sistema para com funções específicas. Os Administradores Masters terão acesso a todas as funções do sistema para administrar as Assistências. Os Administradores Comuns terão acesso a funções limitadas do sistema.


O sistema da Assistência Técnica será dividido entre os três usuários: **Gerente**, **Técnico** e **Cliente**. O Gerente terá acesso a todas funções para gerir a Assistência, o Técnico terá funções limitadas e o Cliente terá acesso apenas às suas informações ligadas uma determinada Assistência Técnica.


Cada Assistência Técnica no sistema Ergon terá informações separadas da outra. Cada Assistência terá seus próprios Clientes, Técnicos, Gerentes, Fornecedores, Receitas, Despesas, Peças, Pagamentos, Solicitações de Técnicos para Gerentes e Ordens de Serviço. Ademais cada Cliente terá seus próprios Dispositivos.


As Assistências Técnicas terão um plano de assinatura com o sistema Ergon:


- Plano básico: R$ 300,00

  - Limite de cadastro de funcionários - 5 Técnicos e 1 Gerente;

  - Sem acesso a cadastro de fornecedores, receitas, despesas;

  - Sem acesso a relatórios análiticos

  - Sem uso de IA  


- Plano premium: R$ 500,00

  - Sem limite de cadastro de funcionários;

  - Com acesso a cadastro de fornecedores, receitas, despesas;

  - Com acesso a relatórios análiticos;

  - Com uso de IA

O desenvolvimento do sistema deve ser divido em 4 partes:


1. Desenvolvimento da visão do sistema Ergon para Administradores Masters;

2. Desenvolvimento da visão do Gerente da Assistência;

3. Desenvolvimento da visão do Cliente;

4. Desenvolvimento da visão do Técnico da Assistência;

5. Desenvolvimento da visão do sistema Ergon para Administradores Comuns;


**Regras**: 


**Soft delete**: Os sistemas, tanto do lado da administração como do lado da assistência, não tem remoção de dados e sim o **soft delete**, isto é, as informações não serão excluídas do sistema e sim desativadas. Será feita a alteração do atributo “**Ativo” **de “**1**” para “**0**” nos casos de exclusão de informações do sistema. Dessa forma, os dados ficarão salvos no banco de dados para consultas futuras.

**Senha**: a senha dos usuário devem ter mínimo 8 caracteres, no máximo 12 caracteres, uma letra maiúscula, uma minúscula, um caractere especial e um número;



**Informações sobre o sistema Ergon**


**O sistema Ergon será usado por Administradores para gerenciar cadastros e os planos de assinaturas de Assistências Técnicas.**


**Será usado por **dois tipos** de usuários com suas diferentes funções.**


**Usuários:**


O sistema Ergon terá dois tipos de acesso de **Administradores:**


- **Administrador Master, um usuário que tenha o atributo “Master” igual à 1, e seja do tipo “Master”;**

- **Administrador Comum, um usuário que tenha o atributo “Master” igual à 0 e seja do tipo “Comum”;**


**Telas:**


~~***O sistema Ergon deve ter as seguintes telas:**

~~***TL1 – Login dos usuários: tela usada para acesso ao sistema. Ela terá o espaço para o usuário colocar o e-mail, senha, um botão para login e a opção para acessar a tela Envio de link de recuperação de senha para e-mail;**

~~***TL2 – Envio de link de recuperação de senha para e-mail: tela usada para enviar o link de recuperação de senha ao e-mail do usuário. O usuário deve informar o e-mail e apertar um botão para envio do link de recuperação ao e-mail. Após apertar o botão, será enviado o link e uma mensagem verde deve aparecer informando que o e-mail foi enviado com sucesso, mas se houver algum erro, uma mensagem vermelha deve aparecer. O link no e-mail enviado deverá redirecionar para a tela Alteração de senha. O sistema deverá validar se o e-mail está cadastrado e, caso não, informar que o e-mail não está cadastrado;**

~~***TL3 – Alteração de senha: tela que o usuário deverá alterar a senha. Ele deverá informar duas senhas, a primeira sendo a nova e a segunda a repetição da primeira para confirmação seguindo as regras: no mínimo 8 caracteres, no máximo 12 caracteres, uma letra maiúscula, uma minúscula, um caractere especial e um número. Depois de preencher os dois campos de senha, ele deverá clicar em um botão para alteração de senha. Caso a senha tiver sido alterada com sucesso, deverá aparecer uma mensagem na tela e depois redirecionar o usuário a tela Login dos usuários, mas se houver algum erro, deverá ser informado ao usuário o erro;**

~~***TL4 – Cadastro de usuários: tela para cadastro. Será acessada por meio do link que os usuários deverão receber por e-mail ao serem convidados. Os usuários deverão informar: nome, e-mail, confirmação de e-mail, senha, confirmação da senha e número de celular. Após o preenchimento de todos os campos, o usuário deverá apertar no botão “Cadastrar”. Se todos os dados estiverem preenchidos, o usuário será cadastrado e redirecionado para a tela Login dos usuários, mas se houver algum erro, o sistema deve informar ao usuário. Regras para a senha do usuário: mínimo 8 caracteres, no máximo 12 caracteres, uma letra maiúscula, uma minúscula, um caractere especial e um número;**

~~***TL5 – Tela inicial: tela principal do sistema. Ela será a primeira tela carregada após o login dos usuários e poderá ser acessada com o usuário clicando na logo do sistema. Esta tela terá como informações: a quantidade de Assistências cadastradas e informações sobre a arrecadação das cobranças geradas mostrando o último mês gerado, a quantidade de cobranças pagas versus a quantidade de cobranças não pagas;**

~~***TL6 – Convite de Assistências: tela para envio de um convite ao Gerente de uma Assistência. Esta tela deverá ter um campo para informar o e-mail do Gerente de uma Assistência Técnica. Ao informar o e-mail, o usuário deverá clicar no botão “Enviar convite” para ser enviado um link ao e-mail informado e o Gerente poder se cadastrar e cadastrar a Assistência Técnica. Deverá ser mostrada uma mensagem caso o envio do e-mail seja bem-sucedido ou se houver algum erro. O sistema deverá validar se o e-mail já está cadastrado;**

~~***TL7 – Dashboard: tela com painel que dará às informações analíticas das assistências cadastradas;**

~~***TL8 – Convite de novos administradores: tela para envio de convite ao novo usuário do sistema Ergon. Esta tela deverá ter um campo para informar o e-mail do novo usuário e uma dropbox para selecionar se o tipo de usuário, Administrador Master ou Administrador Comum. O valor padrão dessa dropbox será “Selecionar tipo do Administrador”. Ao informar o e-mail e selecionar o tipo do Administrador, o usuário deverá clicar no botão “Enviar convite” para ser enviado um link ao e-mail informado. Deverá ser mostrada uma mensagem caso o envio do e-mail seja bem-sucedido ou se houver algum erro. O sistema deverá validar se o e-mail já está cadastrado;**

~~***TL9 – Cobranças: tela que faz a emissão das cobranças de arrecadação para as Assistências em um determinado mês e ano. É possível acessar a tela Lista de pagamentos a partir desta tela quando já houver uma arrecadação gerada no mês e ano definidos. Quando o usuário clicar para ir à tela Lista de pagamentos, deverá ir junto o mês e ano que está selecionado no filtro. O mês e ano padrão desta tela será com base no mês e ano real, isto é, com base no mês e ano do calendário online. As arrecadações serão geradas automaticamente todo dia 15 se não tiverem sido geradas antes;**

~~***TL10 – Lista de pagamentos: tela com a lista de todas as Cobranças das Assistências e suas informações um determinado mês e ano;**

~~***TL11 – Lista de Assistências: tela com lista de todas as Assistências cadastradas. Quando essa tela for carregada, será exibido apenas as Assistências ativas por padrão. Será possível usar um filtro para selecionar as ativas e/ou inativas. Cada Assistência poderá ser selecionada ao clique. Ao clicar em uma Assistência, será direcionado para a tela Perfil da Assistência para mostrar em detalhes as informações da Assistência selecionada. Ademais, deverá haver um contador com informando a quantidade de Assistências cadastradas e na parte superior da tela um botão de redirecionamento para a tela Convite de Assistências;**

~~***TL12 – Perfil da Assistência: tela com informações cadastrais e lista de cobranças da Assistência. Deverá haver um botão para carregar um modal de alteração de dados cadastrais. Nesse modal, aparecerá as informações disponíveis para edição, um ícone para a opção de exclusão da Assitência, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. A exclusão só poderá ser realizada se a Assistência não tiver nenhuma cobrança em aberto. **Ademais~~***, a exclusão da Assistência é um *Soft Delete, *isto é, ela não é excluída de verdade, apenas o **atributo~~*** “Ativo” será definido como 0;**

~~***TL13 – Lista de usuários: tela que lista os administradores cadastrados no sistema. Ela deverá ser acessada por meio do Menu usuário. Está tela só poderá ser acessada por um Administrador Master. Quando essa tela for carregada, será exibido apenas os administradores ativos por padrão. Será possível usar um filtro para selecionar entre os tipos de administradores, Master e/ou Comum, e os ativos e/ou inativos. Será possível clicar em um administrador para carregar um modal. Nesse modal, será possível editar as informações do administrador, um ícone para a opção de exclusão do administrador, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. A exclusão do usuário poderá ser realizada a qualquer momento. **Ademais~~***, a exclusão do usuário é um *Soft Delete, *isto é, ele não é excluída de verdade, apenas o **atributo~~*** “Ativo” será definido como 0;**

~~***TL14 – Alteração ou desativação de dados~~* cadastrais do usuário logado: tela que mostrará a informações do usuário logado no sistema e permitirá que elas sejam alteradas ou que o usuário exclua seu perfil. Poderá ser acessado por meio do Menu usuário. Nessa tela haverão as informações cadastrais do usuário logado, o botão de salvar as alterações, o botão para cancelar as alterações e o botão para exclusão do usuário. Caso o usuário escolha o botão de exclusão, deverá ser carregado um modal. Esse modal, deverá solicitar a senha do usuário, ter um botão de para o usuário confirmar a exclusão e outro botão para ele cancelar a ação. Caso a exclusão seja bem sucedida, um mensagem de confirmação deverá aparecer na tela e depois redirecionar o usuário a tela de login, mas se houver um erro, deverá aparecer uma mensagem de erro informando o que houve;**

~~***TL15 – Relatórios: tela que mostrará todas as opções de relatório para informações do sistema;**


~~***Informações adicionais:**


~~***Barra lateral: A Barra lateral ficará disponível em todo sistema do lado esquerdo da tela na vertical. Ela terá no seu topo a logo do sistema que ao clicar o usuário será direcionado para a tela TL5 – Tela Inicial. Abaixo do ícone da logo do sistema, haverão os ícones que direcionaram o usuário para  as telas: TL11 – Lista de Assistências, TL9 – Cobranças, TL7 – Dashboard, TL15 – Relatórios. Cada ícone será do mesmo tamanho.**


~~***Menu usuário: o Menu Usuário ficará disponível em todo o sistema no canto superior direto com o formato de um **retângulo~~*** com as bordas arredondadas e possuíra o nome do usuário logado com o ícone padrão de usuário do lado direto do final do nome. O Menu usuário poderá ser clicado para mostrar em forma de dropbox as opções:**

- ~~***Alterar dados: ao clicar nessa opção, o usuário será direcionado para a tela TL14 – Alteração ou desativação de dados~~* cadastrais do usuário logado.**

- ~~***Usuários: ao clicar nessa opção, o usuário será direcionado para a tela TL13 – Lista de usuários.**

- ~~***Sair: ao clicar nessa opção, o usuário fará Log Out do sistema.**


**Acesso dos Usuários:**


**Os usuários Administradores Masters terão acesso a todas as telas.**


**Os usuários Administradores Comuns terão acesso apenas a algumas telas:**


- **TL1 – Acesso total;**

- **TL2 – Acesso total;**

- **TL3 – Acesso total;**

- **TL4 – Acesso total;**

- **TL5 – Acesso total;**

- **TL6 – Acesso total;**

- **TL7 – Acesso total;**

- **TL9 – Acesso total;**

- **TL10 – Acesso total;**

- **TL11 – Acesso total;**

- **TL12 – O usuário não ter acesso à exclusão da Assistência;**

- **TL14 – Acesso total;**

- **TL15 – Acesso total;**


 No **Menu Usuário**, ele não poderá ver a opção **Usuários**.

~~***Informações sobre o sistema das Assistências Técnicas**


O sistema que as Assistências terão acesso será parecido com o sistema usado pelos administradores do sistema Ergon, mas contará com as suas próprias funcionalidades.


**Usuários:**


As Assistências terão três tipos de usuário:


- **Gerente**, um Usuário que tenha o atributo “Master” igual à 1 e seja do tipo “Gerente”;

- **Técnico**, um Usuário que tenha o atributo “Master” igual à 0 e seja do tipo “Técnico”;

- **Cliente, um Usuário que seja apenas do tipo “Cliente”;**


**Cada usuário terá sua própria versão do sistema com telas e opções únicas.**


**Visão de Gerentes e Técnicos:**


~~***O sistema das Assistências deve ter as seguintes telas:**

~~***TL1 – Login dos usuários: tela usada para acesso ao sistema. Ela terá o espaço para o usuário colocar o e-mail, senha, um botão para login e a opção para acessar a tela Envio de link de recuperação de senha para e-mail;**

~~***TL2 – Envio de link de recuperação de senha para e-mail: tela usada para enviar o link de recuperação de senha ao e-mail do usuário. O usuário deve informar o e-mail e apertar um botão para envio do link de recuperação ao e-mail. Após apertar o botão, será enviado o link e uma mensagem verde deve aparecer informando que o e-mail foi enviado com sucesso, mas se houver algum erro, uma mensagem vermelha deve aparecer. O link no e-mail enviado deverá redirecionar para a tela Alteração de senha. O sistema deverá validar se o e-mail está cadastrado e, caso não, informar que o e-mail não está cadastrado;**

~~***TL3 – Alteração de senha: tela que o usuário deverá alterar a senha. Ele deverá informar duas senhas, a primeira sendo a nova e a segunda a repetição da primeira para confirmação seguindo as regras: no mínimo 8 caracteres, no máximo 12 caracteres, uma letra maiúscula, uma minúscula, um caractere especial e um número. Depois de preencher os dois campos de senha, ele deverá clicar em um botão para alteração de senha. Caso a senha tiver sido alterada com sucesso, deverá aparecer uma mensagem na tela e depois redirecionar o usuário a tela Login dos usuários, mas se houver algum erro, deverá ser informado ao usuário o erro;**

**TL4 – Cadastro do gerente e da assistência:** tela para cadastro do Gerente e da Assistência Técnica. Será acessada por meio do link que os usuários deverão receber por e-mail ao serem convidados pelos Administradores do sistema Ergon. Essa tela deverá ter duas divisões: uma para as informações do Gerente e a outra para as informações da Assistência. Para as informações do Gerente, ele deverá informar: nome, CPF, e-mail, confirmação de e-mail, senha, confirmação da senha e número de celular. Para as informações da Assistência: Nome da assistência, CNPJ, endereço (logradouro, número, complemento, bairro, CEP, cidade, estado), e-mail, confirmação de e-mail e número de telefone. Após o preenchimento de todos os campos, o usuário deverá apertar no botão “Cadastrar”. Se todos os dados estiverem preenchidos, o usuário será cadastrado e redirecionado para a tela **Login dos usuários**, mas se houver algum erro, o sistema deve informar ao usuário. A senha do gerente deve seguir a **regra **de **senha**. OBS.: AS INFORMAÇÕES DA ASSISTÊNCIA NÃO SÃO LIGADAS ÀS DO GERENTE QUE A CADASTROU OU VICE-VERSA. A ASSISTÊNCIA POSSUÍ SEUS PRÓPRIOS DADOS QUE PODEM SER ALTERADOS A QUALQUER MOMENTO POR UM GERENTE. ADEMAIS, TODA A ASSISTÊNCIA DEVE TER NO MÍNIMO UM GERENTE, UMA ASSISTÊNCIA NÃO PODE EXISTIR SEM UM GERENTE. ALÉM DISSO, O GERENTE NÃO PODERÁ EXCLUIR A ASSISTÊNCIA, SÓ QUEM PODERÁ FAZER ISSO É UM ADMINISTRADOR DO SISTEMA ERGON; 

~~***TL5~~* – Lista de Clientes~~*:** tela que lista os usuários do tipo “Cliente” cadastrados no sistema da assistência. Ela deverá ser acessada por meio da **Barra lateral**. Está tela só poderá ser acessada por usuários do tipo “Gerente”.** **Quando essa tela for carregada, por padrão, será exibido apenas os clientes ativos, podendo usar um filtro para selecionar os usuários ativos e/ou inativos. Será possível clicar em um cliente para carregar um **modal**. Nesse modal, será possível editar as informações do cliente, ver um ícone para a opção de exclusão do cliente, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. A exclusão do cliente poderá ser realizada somente se as OSs ligadas ao cliente estiverem com os status “Concluídas” ou “Canceladas”. Ademais, a exclusão do cliente segue a regra de soft delete;

**TL6 – Lista de usuário da assistência:** tela que lista os usuários do tipo “Técnico” e do tipo “Gerente” cadastrados no sistema da assistência, com exceção do próprio usuário logado. Ela deverá ser acessada por meio da **Menu usuário**. Está tela só poderá ser acessada por usuários do tipo “Gerente”.** **Quando essa tela for carregada, por padrão, será exibido apenas os usuários ativos, podendo usar um filtro para selecionar os usuários ativos e/ou inativos e, além disso, selecionar o tipo dos usuários, “Gerente” e/ou “Técnico”. Será possível clicar em um usuário para carregar um **modal**. Nesse modal, será possível editar as informações do usuário, ver um ícone para a opção de exclusão do usuário, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. A exclusão do usuário do tipo “Técnico” poderá ser realizada somente se as OSs e as solicitações ligadas a ele estiverem com os status “Concluídos”, “Cancelados” ou “Pagas”.. A exclusão do usuário do tipo “Gerente” só poderá ser realizada se as solicitações ligadas a ele estiverem com os status “Concluídos” ou “Cancelados". Ademais, a exclusão dos usuários segue a **regra **de **soft delete**;

**TL7 – Alteração ou desativação de dados cadastrais do usuário cadastrado**: tela que mostrará a informações do usuário logado no sistema e permitirá que elas sejam alteradas ou que o usuário exclua seu perfil. Tanto o usuário do tipo “Técnico” como do tipo “Gerente” poderão acessar essa tela. Poderá ser acessado por meio do **Menu usuário**. Nessa tela haverão as informações cadastrais do usuário logado, o botão de salvar as alterações, o botão para cancelar as alterações e o botão para exclusão do usuário. Caso o usuário escolha o botão de exclusão, deverá ser carregado um modal. Esse modal, deverá solicitar a senha do usuário, ter um botão de para o usuário confirmar a exclusão e outro botão para ele cancelar a ação. Caso a exclusão seja bem sucedida, uma mensagem de confirmação deverá aparecer na tela e depois redirecionar o usuário a tela de login, mas se houver um erro, deverá aparecer uma mensagem de erro informando o que houve. A exclusão segue a **regra **de **soft delete**. Ademais, a exclusão de usuários do tipo “Técnico” poderá ser realizada somente se as OSs e as solicitações ligadas a ele estiverem com os status “Concluídos”, “Cancelados” ou “Pagas”.. A exclusão de usuários do tipo “Gerente” só poderá ser realizada se as solicitações ligadas a ele estiverem com os status “Concluídos”, “Cancelados” ou “Pagas”; 

**TL8 – Convite de usuários:** tela para envio de convite ao novo usuário do sistema da assistência. Está tela só poderá ser acessada por usuários do tipo “Gerente” e ele poderá acessar por meio de um botão “Convidar Usuários” na tela **Lista de usuário da assistência.** Esta tela deverá ter um campo para informar o e-mail do novo usuário e uma dropbox para selecionar se o tipo de usuário, Gerente ou Técnico. O valor padrão dessa dropbox será “Selecionar tipo de usuário”. Ao informar o e-mail e selecionar o tipo de usuário, o gerente deverá clicar no botão “Enviar convite” para ser enviado um link ao e-mail informado. O link enviado para cadastro do usuário tipo “Gerente” deverá redirecionar para a tela **Cadastro gerente** e o link enviado para o usuário do tipo “Técnico” deverá redirecionar para a tela **Cadastro técnico**. Deverá ser mostrada uma mensagem caso o envio do e-mail seja bem-sucedido ou se houver algum erro. O sistema deverá validar se o e-mail já está cadastrado;

**TL9 – Cadastro do técnico:** tela para cadastro do usuário do tipo “Técnico”. Será acessada por meio do link que os usuários deverão receber por e-mail ao serem convidados pelos Gerentes da Assistência. Os usuários deverão informar: nome, e-mail, confirmação de e-mail, senha, confirmação da senha e número de celular. Após o preenchimento de todos os campos, o usuário deverá apertar no botão “Cadastrar”. Se todos os dados estiverem preenchidos, o usuário será cadastrado e redirecionado para a tela **Login dos usuários**, mas se houver algum erro, o sistema deve informar ao usuário. A senha segue a **regras **de **senha**;

**TL10 – Cadastro do gerente:** tela para cadastro do usuário do tipo “Gerente”. Será acessada por meio do link que os usuários deverão receber por e-mail ao serem convidados pelos Gerentes da Assistência. Os usuários deverão informar: nome, CPF, e-mail, confirmação de e-mail, senha, confirmação da senha e número de celular. Após o preenchimento de todos os campos, o usuário deverá apertar no botão “Cadastrar”. Se todos os dados estiverem preenchidos, o usuário será cadastrado e redirecionado para a tela **Login dos usuários**, mas se houver algum erro, o sistema deve informar ao usuário. A senha segue a **regras **de **senha**;

**TL11 – Tela inicial:** tela principal do sistema. Ela será carregada após o login dos usuários e poderá ser acessada com o usuário clicando na logo do sistema. Esta tela terá informações diferentes para os usuários do tipo “Gerente” e do tipo “Técnico”:

- **Gerente**: os Gerentes deverão ter dois painéis, um painel na esquerda com um mini-dashboard informando a quantidade de OSs de cada Técnico, com qualquer status menos o status “Concluído” ou “Cancelado”, por exemplo, se o Técnico João tiver: 1 OS com “Em Aberto”, 1 OS com “Em andamento”, 1 OS com “Cancelada”, 1 OS com “Concluída”, 1 OS com “Aguardando pagamento” e 1 OS com “Aguardando Peças”, deverá haver 4 OSs no painel ao lado do nome João. O painel na direita deverá ter a contagem de **novas solicitações** e a contagem de **solicitações atualizadas**. A contagem das **solicitações novas** será referente a todas as solicitações que foram recém enviadas por Técnico e que ainda não tiveram nenhuma interação por parte de nenhum gerente ou solicitações de peças enviadas por algum Gerente e também não teve nenhuma interação. Já a contagem das **solicitações atualizadas **será referente às solicitações que um Gerente criou, enviou a um Técnico e este por sua vez respondeu ou a uma resposta de um outro gerente sobre uma solicitação de peça. Ademais, no painel de contagem de solicitações deverá ter um botão para redirecionar o usuário para a tela **Lista de solicitações gerente** para o usuário logado ver as suas solicitações. Além disso, o painel de OSs também deverá ter um botão para o usuário ser redirecionado para a tela **Lista de Ordens de Serviço gerente** para ele ver a lista de todas as OSs no sistema;

- **Técnico**: os Técnicos deverão ter dois painéis: um painel na esquerda informando a quantidade de OSs que o Técnico logado tem, com qualquer status menos o status “Concluído” ou “Cancelado”, por exemplo, se o Técnico João tiver: 1 OS com “Em Aberto”, 1 OS com “Em andamento”, 1 OS com “Cancelada”, 1 OS com “Concluída”, 1 OS com “Aguardando pagamento” e 1 OS com “Aguardando Peças”, deverá haver 4 OSs na contagem do painel. O painel na direita deverá ter a contagem de **novas solicitações** e a contagem de **solicitações atualizadas** para o Técnico logado. A contagem das **solicitações novas** será referente a todas as solicitações que foram recém enviadas para Técnico por um Gerente e que ainda não tiveram nenhuma interação por parte do Técnico. Já a contagem das **solicitações atualizadas **será referente às solicitações que um Técnico criou e enviou aos Gerentes e teve a resposta de algum gerente gerando uma atualização da solicitação criada pelo Técnico ao Gerente. Ademais, no painel de contagem de solicitações deverá ter um botão para redirecionar o usuário para a tela **Lista de solicitações técnico **para o usuário logado ver as suas solicitações. Além disso, o painel de OSs também deverá ter um botão para o usuário ser redirecionado para a tela **Lista de Ordens de Serviço técnico **para ele ver a lista de todas as OSs no sistema;

**TL12 - Lista de OSs técnico**: tela que lista todas as OSs ligadas a usuário do tipo “Técnico” e só poderá ser acessada pelo usuário do mesmo tipo. A opção de acesso a esta tela ficará disponível na **Barra lateral**. Quando essa tela for carregada, por padrão, serão exibidas apenas as OSs que tiverem os status diferentes de “Concluída”, “Cancelada” ou "Paga". Será possível usar um filtro para selecionar os outros tipos de status. Cada OS poderá ser selecionada ao clique que carregará um **modal** para mostrar em detalhes as informações da OS selecionada. No modal carregado será possível editar as informações da OS, ver um ícone para a opção de exclusão da OS, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. Esta tela deverá ter um botão para redirecionar o usuário para a tela **Cadastro OS técnico**. Ademais, deverá haver um contador informando a quantidade de OSs que tiverem os status diferentes de “Concluída”, “Cancelada” ou "Paga". A exclusão segue a **regra **de **soft delete** e deverá ser feita somente se o status da OS for “Concluída”, “Cancelada” ou "Paga";

**TL13 - Cadastro OS técnico**: tela para cadastro de uma OS. Essa tela será acessada somente pelo usuário do tipo “Técnico”. Esta tela é acessada através do botão presente na tela **Lista de OSs técnico**. Nesta tela haverão **três áreas**, uma para preencher as informações do **cliente**, outra para preencher as informações do **dispositivo** **do cliente** e outra para preencher as informações da **Ordem de Serviço (OS)**. Nas áreas das informações do **cliente **e do **dispositivo **poderá ser possível marcar, respectivamente, “**Cliente já cadastrado**” ou “**Dispositivo já cadastrado**” para o Técnico, durante o registro da OS, selecionar um cliente que já **esteja cadastrado** ou o **dispositivo deste cliente que já foi cadastrado **evitando duplicidade de informações no sistema. **Na área do Cliente** será necessário: nome, email, confirmação de email e número de celular. O sistema deverá validar se o e-mail do cliente já está cadastrado. **Na área do dispositivo** será necessário: marca, modelo e tipo do dispositivo. **Na área da OS**: diagnóstico do dispositivo, valor da mão de obra, valor da peça, data prevista para a conclusão do serviço, data do recebimento do dispositivo e peça que será usada. O campo da peça será um dropbox que mostrará o nome e a quantidade das peças em estoque no sistema e também permitirá a pesquisa da peça pelo nome. Ao lado do campo de pesquisa da peça, haverá um botão para carregar um **modal** para ser feita uma solicitação da peça para os gerentes. A solicitação da peça deve ter: assunto, descrição da peça necessária, descrição da solicitação. Após o preenchimento de todos os campos, o usuário deverá clicar no botão “Gerar OS” para a Ordem de Serviço ser cadastrada. A única exceção de preenchimento é o campo da peça que poderá ficar vazio. Para gerar o cadastro da OS, o sistema deverá seguir a seguinte ordem: 

1. Cadastrar as informações do Cliente na base de dados;

2. Cadastrar as informações do Dispositivo do Cliente na base de dados;

3. Cadastrar a OS na base de dados;

Se todos os 3 passos foram bem sucedidos e não houver nenhum erro de cadastro no banco, deverá ser enviado um link ao email do cliente para ele poder cadastrar uma senha de acesso e poder o sistema com o email informado no momento do cadastro da OS e a senha cadastrada por ele através do link para acompanhar os status da OS.

**TL14 - Lista de OSs gerente**: tela que lista todas as OSs do sistema. Só poderá ser acessada por um usuário tipo “Gerente”. A opção de acesso a esta tela ficará disponível na **Barra lateral**. Quando essa tela for carregada, por padrão, serão exibidas apenas as OSs que tiverem os status diferentes de “Concluída”, “Cancelada” ou "Paga". Será possível usar um filtro para selecionar os outros tipos de status e técnicos. Cada OS poderá ser selecionada ao clique que carregará um **modal** para mostrar em detalhes as informações da OS selecionada. No modal carregado será possível editar as informações da OS, ver um ícone para a opção de exclusão da OS, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. Esta deverá ter um botão para redirecionar o usuário para a tela **Cadastro OS gerente**. Ademais, deverá haver um contador informando a quantidade de OSs que tiverem os status diferentes de “Concluída”, “Cancelada” ou "Paga". A exclusão segue a **regra **de **soft delete** e deverá ser feita somente se o status da OS for “Concluída”, “Cancelada” ou "Paga";

**TL15 - Cadastro OS gerente**: tela para cadastro de uma OS. Essa tela será acessada somente pelo usuário do tipo “Gerente”.  A opção de acesso a esta tela ficará disponível através do botão na tela **Lista OSs gerente**. Nesta tela haverão **quatro áreas**, uma para preencher as informações do **cliente**, outra para preencher as informações do **dispositivo** **do cliente**, outra para selecionar o **responsável pela OS** e outra para preencher as informações da **Ordem de Serviço (OS)**. Nas áreas das informações do **cliente **e do **dispositivo **poderá ser possível marcar, respectivamente, “**Cliente já cadastrado**” ou “**Dispositivo já cadastrado**” para o Técnico, durante o registro da OS, selecionar um cliente que já **esteja cadastrado** ou o **dispositivo deste cliente que já foi cadastrado **evitando duplicidade de informações no sistema. **Na área do Cliente** será necessário: nome, email, confirmação de email e número de celular. O sistema deverá validar se o e-mail do cliente já está cadastrado. **Na área do dispositivo** será necessário: marca, modelo e tipo do dispositivo. Na área do **responsável pela OS** terá um campo de dropbox que listará todos os funcionários da assistência, permitirá ao gerente pesquisar por um funcionário e caso a assistência só tenha o gerente cadastrado, ele poderá se selecionar como responsável pela OS. **Na área da OS**: diagnóstico do dispositivo, valor da mão de obra, valor da peça, data prevista para a conclusão do serviço, data do recebimento do dispositivo e peça que será usada. O campo da peça será um dropbox que mostrará o nome e a quantidade das peças em estoque no sistema e também permitirá a pesquisa da peça pelo nome. Ao lado do campo de pesquisa da peça, haverá um botão para carregar um **modal** para ser feita uma solicitação da peça para os gerentes. A solicitação da peça deve ter: assunto, descrição da peça necessária, descrição da solicitação. Após o preenchimento de todos os campos, o usuário deverá clicar no botão “Gerar OS” para a Ordem de Serviço ser cadastrada. A única exceção de preenchimento é o campo da peça que poderá ficar vazio. Para gerar o cadastro da OS, o sistema deverá seguir a seguinte ordem: 

4. Cadastrar as informações do Cliente na base de dados;

5. Cadastrar as informações do Dispositivo do Cliente na base de dados;

6. Cadastrar a OS na base de dados;

Se todos os 3 passos foram bem sucedidos e não houver nenhum erro de cadastro no banco, deverá ser enviado um link ao email do cliente para ele poder cadastrar uma senha de acesso e poder o sistema com o email informado no momento do cadastro da OS e a senha cadastrada por ele através do link para acompanhar os status da OS.

**TL16 - Lista de solicitações gerente**: tela que lista todas as solicitações geradas por um usuário do tipo “Técnico”, solicitações geradas pelo gerente a um usuário do tipo “Técnico” ou solicitações de peças feitas por outro usuário tipo “Gerente”. A opção de acesso a esta tela ficará disponível na **Barra lateral**. Só poderá ser acessada por um usuário tipo “Gerente”. Quando essa tela for carregada, por padrão, serão exibidas apenas as **solicitações** que tiverem os status diferentes de “Concluída” ou “Cancelada”. Será possível usar um filtro para selecionar os outros tipos de status e usuários, Técnicos e/ou Gerentes. Cada solicitação poderá ser selecionada ao clique que carregará um **modal** para mostrar em detalhes as informações da solicitação selecionada. No modal carregado será possível editar as informações da solicitação, ver um ícone para a opção de exclusão da solicitação, um botão para salvar as alterações feitas, um botão para fechar a janela do modal, um para cancelar as alterações e outro para responder à solicitação feita. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. Ademais, deverá haver um contador informando a quantidade de solicitações que tiverem os status diferentes de “Concluída” ou “Cancelada”. A exclusão segue a **regra **de **soft delete** e deverá ser feita somente se o status da solicitação for “Concluída” ou “Cancelada”;

**TL17 - Lista de solicitações técnico**: tela que lista todas as solicitações geradas por um usuário do tipo “Técnico” ou solicitações geradas por um gerente ao técnico logado. Só poderá ser acessada por um usuário tipo “Técnico”. A opção de acesso a esta tela ficará disponível na **Barra lateral**. Quando essa tela for carregada, por padrão, serão exibidas apenas as **solicitações** que tiverem os status diferentes de “Concluída” ou “Cancelada”. Será possível usar um filtro para selecionar os outros tipos de status e usuários. Cada solicitação poderá ser selecionada ao clique que carregará um **modal** para mostrar em detalhes as informações da solicitação selecionada. No modal carregado será possível editar as informações da solicitação, ver um ícone para a opção de exclusão da solicitação, um botão para salvar as alterações feitas, um botão para fechar a janela do modal, um para cancelar as alterações e outro para responder à solicitação feita. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. Esta deverá ter um botão para carregar um novo modal que permitirá o envio de uma nova solicitação aos gerentes. Ademais, deverá haver um contador informando a quantidade de solicitações que o técnico possuí com os status diferentes de “Concluída” ou “Cancelada”. A exclusão segue a **regra **de **soft delete** e deverá ser feita somente se o status da solicitação for “Concluída” ou “Cancelada”;

**TL18 - Lista de peças**: tela que lista todas as peças do sistema. Poderá ser acessada tanto pelo usuário do tipo “Técnico” como pelo usuário do tipo “Gerente”. A opção de acesso a esta tela ficará disponível na **Barra lateral**. Quando essa tela for carregada, por padrão, serão exibidas apenas as **peças **que estiverem ativas. Será possível usar um filtro para selecionar as peças ativas e/ou inativas. Cada peça poderá ser selecionada ao clique que carregará um **modal** para mostrar em detalhes as informações da peça selecionada. No modal carregado será possível editar as informações da peça, ver um ícone para a opção de exclusão da peça, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. Nesta tela o** usuário do tipo “Gerente”** deverá ter um botão para direcioná-lo à tela **Cadastro de peça **e outro** **botão que o direcione a tela **Lista de fornecedores**. A exclusão segue a **regra **de **soft delete** e só poderá ser feita por um usuário do tipo “Gerente”;

**TL19 – Cadastro da peça:** tela para cadastro de uma peça. Somente o usuário do tipo “Gerente” terá acesso. A opção de acesso a esta tela ficará disponível no botão presente na tela **Lista de peças**. O usuário deverá informar: nome, marca, modelo, quantidade e o fornecedor. O campo do fornecedor será um dropbox que mostrará o nome dos fornecedores cadastrados no sistema e também permitirá a pesquisa do fornecedor pelo nome. Ao lado do campo de pesquisa do fornecedor, haverá um botão para carregar um **modal** para ser feito o cadastro do fornecedor pelo gerente. O modal deverá ter o campos: nome, email e telefone do fornecedor. Após o preenchimento de todos os campos, podendo ficar em branco como exceção no campo do fornecedor, o usuário deverá apertar no botão “Cadastrar”. Se houver algum erro, o sistema deve informar ao usuário;

**TL20 - Lista de receitas**: tela que lista todas as receitas do sistema. Poderá ser acessada somente pelo usuário do tipo “Gerente”. A opção de acesso a esta tela ficará disponível na **Barra lateral**. Quando essa tela for carregada, por padrão, serão exibidas apenas as **receitas **do mês e ano vigente (mês e ano do relógio online). Será possível usar um filtro para selecionar as receitas de outro mês e ano. Cada receita poderá ser selecionada ao clique que carregará um **modal** para mostrar em detalhes as informações da receita selecionada. No modal carregado será possível editar as informações da receita, ver um ícone para a opção de exclusão da receita, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. Nesta tela deverá ter um botão para carregar outro **modal **permitindo o cadastro de uma receita que deverá ter os campos: nome, descrição (opcional), valor e data; deverá ter um botão de salvar, um botão de fechar e um de cancelar. A exclusão segue a **regra **de **soft delete**. As OSs que forem pagas gerarão automáticamente uma receita;

**TL21 - Lista de despesas**: tela que lista todas as despesas do sistema. Poderá ser acessada somente pelo usuário do tipo “Gerente”. A opção de acesso a esta tela ficará disponível na **Barra lateral**. Quando essa tela for carregada, por padrão, serão exibidas apenas as **despesas **do mês e ano vigente (mês e ano do relógio online). Será possível usar um filtro para selecionar as despesas de outro mês e ano. Cada despesa poderá ser selecionada ao clique que carregará um **modal** para mostrar em detalhes as informações da despesa selecionada. No modal carregado será possível editar as informações da despesa, ver um ícone para a opção de exclusão da despesa, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. Nesta tela deverá ter um botão para carregar outro **modal **permitindo o cadastro de uma despesa que deverá ter os campos: nome, descrição (opcional), valor e data; deverá ter um botão de salvar, um botão de fechar e um de cancelar. A exclusão segue a **regra **de **soft delete**;

**TL22 - Lista de fornecedores**: tela que lista todos os fornecedores cadastrados no sistema. Poderá ser acessada somente pelo usuário do tipo “Gerente”. A opção de acesso a esta tela ficará disponível no botão presente na tela **Lista de peças**. Quando essa tela for carregada, por padrão, serão exibidos apenas os **fornecedores **ativos. Será possível usar um filtro para selecionar os fornecedores ativados e/ou inativos. Cada fornecedor poderá ser selecionado ao clique que carregará um **modal** para mostrar em detalhes as informações do fornecedor selecionado. No modal carregado será possível editar as informações do fornecedor, ver um ícone para a opção de exclusão do fornecedor, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. Nesta tela deverá ter um botão para carregar outro **modal **para ser feito o cadastro do fornecedor pelo gerente. O modal deverá ter o campos: nome, email e telefone do fornecedor; um botão de salvar, um botão de cancelar e outro de fechar o modal. A exclusão segue a **regra **de **soft delete**;

**TL23 – Dashboard:** tela com painel que dará às informações analíticas da assistência. Poderá ser acessada somente pelo usuário do tipo “Gerente”. A opção de acesso a esta tela ficará disponível na **Barra lateral**;

**TL24 – Relatórios**: tela que mostrará as opções de relatório para informações sobre OS, solicitações, receitas, despesas, fornecedores. Poderá ser acessada pelos usuários do tipo “Gerente” e tipo “Técnico”. A opção de acesso a esta tela ficará disponível na **Barra lateral**;


~~***Informações adicionais:**


~~***Barra lateral: A Barra lateral ficará disponível em todo sistema do lado esquerdo da tela na vertical. Ela terá no seu topo a logo do sistema que ao clicar o usuário será direcionado para a tela TL5 – Tela Inicial. Abaixo do ícone da logo do sistema, haverão os ícones **de mesmo tamanho ~~***que direcionaram o usuário para as telas: **

- **TL12 - Lista de OSs técnico **- usuários do tipo “Técnico”;

- **TL14 - Lista de OSs gerente **- usuários do tipo “Gerente”;

- **TL16 - Lista de solicitações gerente **- usuários do tipo “Gerente”;

- **TL17 - Lista de solicitações técnico **- usuários do tipo “Técnico”;

- **TL18 - Lista de peças **- ambos os usuários;

- **TL20 - Lista de receitas **- usuários do tipo “Gerente”;

- **TL21 - Lista de despesas **- usuários do tipo “Gerente”;

- **TL23 – Dashboard **- usuários do tipo “Gerente”;

- **TL24 – Relatórios **- ambos os usuários;


~~***Menu usuário: o Menu Usuário ficará disponível em todo o sistema no canto superior direto com o formato de um **retângulo~~*** com as bordas arredondadas e possuíra o nome do usuário logado com o ícone padrão de usuário do lado direto do final do nome. O Menu usuário poderá ser clicado para mostrar em forma de dropbox as opções:**

- ~~***Alterar dados: ao clicar nessa opção, o usuário será direcionado para a tela TL7 – Alteração ou desativação de dados cadastrais do usuário cadastrado**;

- ~~***Usuários: ao clicar nessa opção, o usuário será direcionado para a tela TL6 – Lista de usuário da assistência~~*. Esta opção não está **disponível~~*** **para os usuário do tipo “Técnico”;

- ~~***Sair: ao clicar nessa opção, o usuário fará Log Out do sistema**;

**Pagamento das OSs**: nas telas **TL14 - Lista de OSs gerente **e **TL12 - Lista de OSs técnico**, deverá ter uma botão no espaço reservado para a OS para ser feito o registro do pagamento da OS. Ao selecionar esse botão deverá ser carregado um **modal** que terá as informações referente a OS, data de pagamento, valor total (soma de mão de obra com o valor das peças), opções de pagamento, um botão com “Pagar” para gerar o pagamento da OS, um botão com “Cancelar” para o pagamento ser cancelado e fechar o modal; um botão de fechar o modal. O pagamento só poderá ser feito se o status da OS for “Concluído”.

**Alteração da OS**: a cada alteração do status da OS nas telas **TL14 - Lista de OSs gerente **e **TL12 - Lista de OSs técnico**, o sistema deverá enviar um e-mail para o cliente informando da atualização do status da OS.

**Visão do cliente**


**TL1 – Criação de senha: **tela usada para a criação da primeira senha do cliente. O cliente deverá acessar esta tela através do link enviado ao seu email quando uma OS for criada. O cliente deverá informar duas senhas, a primeira sendo a nova senha e a segunda a repetição da primeira para confirmação seguindo as **regras **de **senha.** Depois de preencher os dois campos de senha, ele deverá clicar em um botão para alteração de senha. Caso a senha tiver sido alterada com sucesso, deverá aparecer uma mensagem na tela e depois redirecionar o usuário a tela **Login dos usuários**, mas se houver algum erro, deverá ser informado ao usuário o erro;

**TL2 – Login dos usuários: **tela usada para acesso ao sistema. Ela terá o espaço para o usuário colocar o e-mail, senha, um botão para login e a opção para acessar a tela **Envio de link de recuperação de senha para e-mail**;

**TL3 – Envio de link de recuperação de senha para e-mail: **tela usada para enviar o link de recuperação de senha ao e-mail do usuário. O usuário deve informar o e-mail e apertar um botão para envio do link de recuperação ao e-mail. Após apertar o botão, será enviado o link e uma mensagem verde deve aparecer informando que o e-mail foi enviado com sucesso, mas se houver algum erro, uma mensagem vermelha deve aparecer. O link no e-mail enviado deverá redirecionar para a tela **Alteração de senha**. O sistema deverá validar se o e-mail está cadastrado e, caso não, informar que o e-mail não está cadastrado;

**TL4 –** **Alteração de senha**: tela que o usuário deverá alterar a senha. Ele deverá informar duas senhas, a primeira sendo a nova e a segunda a repetição da primeira para confirmação seguindo as **regras **de **senha.** Depois de preencher os dois campos de senha, ele deverá clicar em um botão para alteração de senha. Caso a senha tiver sido alterada com sucesso, deverá aparecer uma mensagem na tela e depois redirecionar o usuário a tela **Login dos usuários**, mas se houver algum erro, deverá ser informado ao usuário o erro;

**TL5 –** **Seleção de assistência**: tela em o cliente deverá selecionar uma assistência para poder acessar suas informações. Essa tela terá um botão no canto superior esquerdo para o cliente, caso queira, realizar o Log Out e no centro da tela aparecerá a lista de assistência a qual o e-mail dele está cadastrado. Se for apenas uma assistência em que ele estiver cadastrado, o sistema deverá direcionar ele diretamente para a tela **Tela inicial**. Caso contrário, deverá ser carregada a lista de assistências para o cliente escolher em qual ele quer entrar.

**TL6 - Tela inicial**: tela principal do sistema. Ela será carregada após o login dos usuários e poderá ser acessada com o usuário clicando na logo do sistema. Essa tela mostrará um painel com as opções de navegação para o cliente. As opções serão: **Ordens de serviço** com um botão “Acessar” para direcionar à tela **Lista OSs** e **Dispositivos** para direcionar à tela **Lista dispositivos**.

**TL7 - Lista de OSs: **tela que listará todas as OSs do cliente. A opção de acesso a esta tela ficará disponível na tela **Tela inicial** na opção de painel de OSs. Quando essa tela for carregada, por padrão, serão exibidas apenas as OSs que tiverem os status diferentes de “Concluída”, “Cancelada” ou "Paga". Será possível usar um filtro para selecionar os outros tipos de status. Cada OS poderá ser selecionada ao clique que carregará um **modal** para mostrar em detalhes as informações da OS selecionada com um botão para fechar a janela do modal.

**TL7 - Lista de dispositivos: **tela que listará todos os dispositivos do cliente. A opção de acesso a esta tela ficará disponível no botão presente na tela **Tela inicial **na opção do painel de Dispositivos. Quando essa tela for carregada, por padrão, serão exibidos apenas os **dispositivos **ativos. Será possível usar um filtro para selecionar os dispositivos ativados e/ou inativos. Cada dispositivo poderá ser selecionado ao clique que carregará um **modal** para mostrar em detalhes as informações do dispositivo selecionado. No modal carregado será possível editar as informações do dispositivo, ver um ícone para a opção de exclusão do dispositivo, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. Nesta tela deverá ter um botão para carregar outro **modal **para ser feito o cadastro do dispositivo pelo cliente. O modal deverá ter o campos: marca, modelo e tipo do dispositivo do dispositivo; um botão de salvar, um botão de cancelar e outro de fechar o modal. A exclusão segue a **regra **de **soft delete**;

**TL8 – Alteração ou desativação de dados cadastrais do usuário cadastrado**: tela que mostrará a informações do usuário logado no sistema e permitirá que elas sejam alteradas ou que o usuário exclua seu perfil. Poderá ser acessado por meio do **Menu usuário**. Nessa tela haverão as informações cadastrais do usuário logado, o botão de salvar as alterações, o botão para cancelar as alterações e o botão para exclusão do usuário. Caso o usuário escolha o botão de exclusão, deverá ser carregado um modal. Esse modal, deverá solicitar a senha do usuário, ter um botão de para o usuário confirmar a exclusão e outro botão para ele cancelar a ação. Caso a exclusão seja bem sucedida, uma mensagem de confirmação deverá aparecer na tela e depois redirecionar o usuário a tela de login, mas se houver um erro, deverá aparecer uma mensagem de erro informando o que houve. A exclusão segue a **regra **de **soft delete**. Ademais, a exclusão de usuários poderá ser realizada somente se as OSs ligadas a ele estiverem com os status “Concluídos”, “Cancelados” ou “Pagas”;

**Informações adicionais:**

**Menu usuário**: o Menu Usuário ficará disponível em todo o sistema no canto superior direto com o formato de um retângulo com as bordas arredondadas e possuíra o nome do usuário logado com o ícone padrão de usuário do lado direto do final do nome. O Menu usuário poderá ser clicado para mostrar em forma de dropbox as opções:

- **Alterar dados**: ao clicar nessa opção, o usuário será direcionado para a tela **TL7 – Alteração ou desativação de dados cadastrais do usuário cadastrado**;

- **Sair**: ao clicar nessa opção, o usuário fará Log Out do sistema;
