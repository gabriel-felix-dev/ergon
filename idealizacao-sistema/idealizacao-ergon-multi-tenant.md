**Ergon: Sistema para Gerenciamento de Assistências Técnicas**

O sistema Ergon usa de uma arquitetura Multi-Tenant e será usado na web. O sistema tem como ideia administrar Assistências Técnicas cadastradas controlando a quantidade e pagamentos das assinaturas dos planos contratados pelas assistências.

O sistema Ergon será usado apenas por **Administradores Masters e Comuns**. Cada um terá sua visão de sistema para com funções específicas. Os Administradores Masters terão acesso a todas as funções do sistema para administrar as Assistências. Os Administradores Comuns terão acesso a funções limitadas do sistema.

O lado da Assistência Técnica será divido entre os três usuários: **Gerente**, **Técnico** e **Cliente**. O Gerente terá acesso a todas funções para gerir a Assistência, o Técnico terá funções limitadas e o Cliente terá acesso apenas às suas informações ligadas uma determinada Assistência Técnica.

Cada Assistência Técnica no sistema Ergon terá informações separadas da outra. Cada Assistência terá seus próprios Clientes, Técnicos, Gerentes, Fornecedores, Receitas, Despesas, Peças, Pagamentos, Solicitações de Técnicos para Gerentes e Ordens de Serviço. Ademais cada Cliente terá seus próprios Dispositivos.

O desenvolvimento do sistema deve ser divido em 4 partes:

1. Desenvolvimento da visão do sistema Ergon para Administradores Masters;

2. Desenvolvimento da visão do Gerente da Assistência;

3. Desenvolvimento da visão do Cliente;

4. Desenvolvimento da visão do Técnico da Assistência;

5. Desenvolvimento da visão do sistema Ergon para Administradores Comuns;

**Informações sobre o sistema Ergon**

**O sistema Ergon será usado por Administradores para gerenciar cadastros e os planos de assinaturas de Assistências Técnicas.**

**Será usado por dois de tipos de usuários com suas diferentes funções.**

**Usuários:**

O sistema Ergon terá dois tipos de acesso de **Administradores:**

- **Administrador Master, um usuário que tenha o atributo “Master” igual à 1, e seja do tipo “Master”;**

- **Administrador Comum, um usuário que tenha o atributo “Master” igual à 0 e seja do tipo “Comum”;**

**Telas:**

**O sistema Ergon deve ter as seguintes telas:**

**TL1 – Login dos usuários: tela usada para acesso ao sistema. Ela terá o espaço para o usuário colocar o e-mail, senha, um botão para login e a opção para acessar a tela Envio de link de recuperação de senha para e-mail;**

**TL2 – Envio de link de recuperação de senha para e-mail: tela usada para enviar o link de recuperação de senha ao e-mail do usuário. O usuário deve informar o e-mail e apertar um botão para envio do link de recuperação ao e-mail. Após apertar o botão, será enviado o link e uma mensagem verde deve aparecer informando que o e-mail foi enviado com sucesso, mas se houver algum erro, uma mensagem vermelha deve aparecer. O link no e-mail enviado deverá redirecionar para a tela Alteração de senha. O sistema deverá validar se o e-mail está cadastrado e, caso não, informar que o e-mail não está cadastrado;**

**TL3 – Alteração de senha: tela que o usuário deverá alterar a senha. Ele deverá informar duas senhas, a primeira sendo a nova e a segunda a repetição da primeira para confirmação seguindo as regras: no mínimo 8 caracteres, no máximo 12 caracteres, uma letra maiúscula, uma minúscula, um caractere especial e um número. Depois de preencher os dois campos de senha, ele deverá clicar em um botão para alteração de senha. Caso a senha tiver sido alterada com sucesso, deverá aparecer uma mensagem na tela e depois redirecionar o usuário a tela Login dos usuários, mas se houver algum erro, deverá ser informado ao usuário o erro;**

**TL4 – Cadastro de usuários:** tela para cadastro. Será acessada por meio do link que os usuários deverão receber por e-mail ao serem convidados. Os usuários deverão informar: nome, e-mail, confirmação de e-mail, senha, confirmação da senha e número de celular. Após o preenchimento de todos os campos, o usuário deverá apertar no botão “Cadastrar”. Se todos os dados estiverem preenchidos, o usuário será cadastrado e redirecionado para a tela **Login dos usuários, mas se houver algum erro, o sistema deve informar ao usuário. Regras para a senha do usuário: mínimo 8 caracteres, no máximo 12 caracteres, uma letra maiúscula, uma minúscula, um caractere especial e um número**;

**TL5 – Tela inicial:** tela principal do sistema. Ela será a primeira tela carregada após o login dos usuários e poderá ser acessada com o usuário clicando na logo do sistema. Esta tela terá como informações: a quantidade de Assistências cadastradas e informações sobre a arrecadação das cobranças geradas mostrando o último mês gerado, a quantidade de cobranças pagas versus a quantidade de cobranças não pagas;

**TL6 – Convite de Assistências:** tela para envio de um convite ao Gerente de uma Assistência. Esta tela deverá ter um campo para informar o e-mail do Gerente de uma Assistência Técnica. Ao informar o e-mail, o usuário deverá clicar no botão “Enviar convite” para ser enviado um link ao e-mail informado e o Gerente poder se cadastrar e cadastrar a Assistência Técnica. Deverá ser mostrada uma mensagem caso o envio do e-mail seja bem-sucedido ou se houver algum erro. O sistema deverá validar se o e-mail já está cadastrado;

**TL7 – Dashboard:** tela com painel que dará às informações analíticas das assistências cadastradas;

**TL8 – Convite de novos administradores:** tela para envio de convite ao novo usuário do sistema Ergon. Esta tela deverá ter um campo para informar o e-mail do novo usuário e uma dropbox para selecionar se o tipo de usuário, Administrador Master ou Administrador Comum. O valor padrão dessa dropbox será “Selecionar tipo do Administrador”. Ao informar o e-mail e selecionar o tipo do Administrador, o usuário deverá clicar no botão “Enviar convite” para ser enviado um link ao e-mail informado. Deverá ser mostrada uma mensagem caso o envio do e-mail seja bem-sucedido ou se houver algum erro. O sistema deverá validar se o e-mail já está cadastrado;

**TL9 – Cobranças**: tela que faz a emissão das cobranças de arrecadação para as Assistências em um determinado mês e ano. É possível acessar a tela **Lista de pagamentos a partir desta tela quando já houver uma arrecadação gerada no mês e ano definidos. Quando o usuário clicar para ir à tela Lista de pagamentos, deverá ir junto o mês e ano que está selecionado no filtro. O mês e ano padrão desta tela será com base no mês e ano real, isto é, com base no mês e ano do calendário online. As arrecadações serão geradas automaticamente todo dia 15 se não tiverem sido geradas antes;**

**TL10 – Lista de pagamentos:** tela com a lista de todas as Cobranças das Assistências e suas informações um determinado mês e ano;

**TL11 – Lista de Assistências:** tela com lista de todas as Assistências cadastradas. Quando essa tela for carregada, será exibido apenas as Assistências ativas por padrão. Será possível usar um filtro para selecionar as ativas e/ou inativas. Cada Assistência poderá ser selecionada ao clique. Ao clicar em uma Assistência, será direcionado para a tela **Perfil da Assistência para mostrar em detalhes as informações da Assistência selecionada**. Ademais, deverá haver um contador com informando a quantidade de Assistências cadastradas e na parte superior da tela um botão de redirecionamento para a tela **Convite de Assistências**;

**TL12 – Perfil da Assistência**: tela com informações cadastrais e lista de cobranças da Assistência. Deverá haver um botão para carregar um modal de alteração de dados cadastrais. Nesse modal, aparecerá as informações disponíveis para edição, um ícone para a opção de exclusão da Assitência, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. A exclusão só poderá ser realizada se a Assistência não tiver nenhuma cobrança em aberto. Ademias, a exclusão da Assistência é um \*Soft Delete, \*isto é, ela não é excluída de verdade, apenas o atibuto “Ativo” será definido como 0;

**TL13 – Lista de usuários**: tela que lista os administradores cadastrados no sistema. Ela deverá ser acessada por meio do\*\* Menu usuário. Está tela só poderá ser acessada por um Administrador Master. \*\*Quando essa tela for carregada, será exibido apenas os administradores ativos por padrão. Será possível usar um filtro para selecionar entre os tipos de administradores, Master e/ou Comum, e os ativos e/ou inativos. Será possível clicar em um administrador para carregar um **modal**. Nesse modal, será possível editar as informações do administrador, um ícone para a opção de exclusão do administrador, um botão para salvar as alterações feitas, um botão para fechar a janela do modal e outro para cancelar as alterações. A opção de exclusão deverá gerar outro modal para ser feita a confirmação ou cancelamento da operação. A exclusão do usuário poderá ser realizada a qualquer momento. Ademias, a exclusão do usuário é um \*Soft Delete, \*isto é, ele não é excluída de verdade, apenas o atibuto “Ativo” será definido como 0;

**TL14 – Alteração ou desativação dados cadastrais do usuário logado**: tela que mostrará a informações do usuário logado no sistema e permitirá que elas sejam alteradas ou que o usuário exclua seu perfil. Poderá ser acessado por meio do **Menu usuário. Nessa tela haverão as informações cadastrais do usuário logado, o botão de salvar as alterações, o botão para cancelar as alterações e o botão para exclusão do usuário. Caso o usuário escolha o botão de exclusão, deverá ser carregado um modal. Esse modal, deverá solicitar a senha do usuário, ter um botão de para o usuário confirmar a exclusão e outro botão para ele cancelar a ação. Caso a exclusão seja bem sucedida, um mensagem de confirmação deverá aparecer na tela e depois redirecionar o usuário a tela de login, mas se houver um erro, deverá aparecer uma mensagem de erro informando o que houve;**

**TL15 – Relatórios: tela que mostrará todas as opções de relatório para informações do sistema;**

**Informações adicionais:**

**Barra lateral**: A Barra lateral ficará disponível em todo sistema do lado esquerdo da tela na vertical. Ela terá no seu topo a logo do sistema que ao clicar o usuário será direcionado para a tela **TL5 – Tela Inicial. Abaixo do ícone da logo do sistema, haverão os ícones que direcionaram o usuário para  as telas: TL11 – Lista de Assistências, TL9 – Cobranças, TL7 – Dashboard, TL15 – Relatórios. Cada ícone será do mesmo tamanho.**

**Menu usuário**: o Menu Usuário ficará disponível em todo o sistema no canto superior direto com o formato de um retangulo com as bordas arredondadas e possuíra o nome do usuário logado com o ícone padrão de usuário do lado direto do final do nome. O Menu usuário poderá ser clicado para mostrar em forma de dropbox as opções:

- Alterar dados: ao clicar nessa opção, o usuário será direcionado para a tela **TL14 – Alteração ou desativação dados cadastrais do usuário logado.**

- **Usuários: ao clicar nessa opção, o usuário será direcionado para a tela TL13 – Lista de usuários.**

- **Sair: ao clicar nessa opção, o usuário fará Log Out do sistema.**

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

**Informações sobre o sistema das Assistências Técnicas**

As Assistências terão três tipos de acesso:

- **Gerente**, um Usuário que tenha o atributo “Master” igual à 1 e seja do tipo “Gerente”;

- **Técnico**, um Usuário que tenha o atributo “Master” igual à 0 e seja do tipo “Técnico”;

- \*\*Cliente, um Usuário que seja apenas \*\*

