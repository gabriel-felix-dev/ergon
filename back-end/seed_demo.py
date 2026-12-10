"""População demonstrativa realista, aditiva e transacional do Ergon.

Sem --apply, apenas gera e valida em memória. Não envia emails nem altera planos.
Contatos em .example identificam dados fictícios; não representam pessoas reais.
"""
from __future__ import annotations

import argparse
import csv
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import random
import re
import secrets
import unicodedata


DOMAIN = 'ergon.example'
SEED = 20261208
TABLES = ('AssistenciaTecnica', 'GerenteAssistencia', 'ClienteConta',
          'ClienteAssistencia', 'Dispositivo', 'Fornecedor', 'Peca', 'Servico',
          'OrdemServico', 'OrdemServicoPeca', 'OrdemServicoServico',
          'PagamentoOS', 'Lancamento', 'Solicitacao', 'RespostaSolicitacao',
          'CobrancaAssinatura')
JOIN_TABLES = {'OrdemServicoPeca', 'OrdemServicoServico'}
REFERENCES = {
    'IdAssistenciaTecnica': 'AssistenciaTecnica', 'IdConta': 'ClienteConta',
    'IdCliente': 'ClienteAssistencia', 'IdDispositivo': 'Dispositivo',
    'IdResponsavel': 'GerenteAssistencia', 'IdFornecedor': 'Fornecedor',
    'IdPeca': 'Peca', 'IdServico': 'Servico', 'IdOrdemServico': 'OrdemServico',
    'IdAutor': 'GerenteAssistencia', 'IdDestinatario': 'GerenteAssistencia',
    'IdSolicitacao': 'Solicitacao',
}
FIRST_NAMES = ('Ana Beatriz|Bruno|Camila|Daniel|Eduarda|Felipe|Gabriela|Henrique|'
               'Isabela|João Pedro|Karina|Lucas|Mariana|Nicolas|Olívia|Paulo Henrique|'
               'Rafaela|Samuel|Tatiane|Vinícius|Amanda|Caio|Débora|Elisa|Fernando|'
               'Giovana|Hugo|Ítalo|Juliana|Leandro|Márcia|Natália|Otávio|Priscila|'
               'Renato|Sabrina|Thiago|Vanessa|Wagner|Yasmin|Alice|André|Bianca|'
               'Cecília|Diego|Érica|Flávia|Gustavo|Helena|José Carlos').split('|')
SURNAMES = ('Almeida|Andrade|Azevedo|Barbosa|Batista|Campos|Cardoso|Carvalho|'
            'Castro|Cavalcanti|Correia|Costa|Cunha|Dias|Duarte|Fernandes|Ferreira|'
            'Figueiredo|Freitas|Gomes|Gonçalves|Lima|Lopes|Machado|Marques|Martins|'
            'Medeiros|Melo|Mendes|Miranda|Monteiro|Moraes|Moreira|Nascimento|Nogueira|'
            'Oliveira|Pereira|Pinto|Ramos|Reis|Ribeiro|Rocha|Santana|Santos|Silva|'
            'Soares|Teixeira|Vieira|Xavier|Tavares').split('|')
CITIES = [
    ('São Paulo', 'SP', '11', '01310930', 'Avenida Paulista', 'Bela Vista'),
    ('Campinas', 'SP', '19', '13010061', 'Rua Barão de Jaguara', 'Centro'),
    ('Santos', 'SP', '13', '11060002', 'Avenida Ana Costa', 'Gonzaga'),
    ('Rio de Janeiro', 'RJ', '21', '20040002', 'Avenida Rio Branco', 'Centro'),
    ('Belo Horizonte', 'MG', '31', '30130003', 'Avenida Afonso Pena', 'Centro'),
    ('Curitiba', 'PR', '41', '80010010', 'Rua XV de Novembro', 'Centro'),
    ('Florianópolis', 'SC', '48', '88010400', 'Rua Felipe Schmidt', 'Centro'),
    ('Porto Alegre', 'RS', '51', '90010001', 'Rua dos Andradas', 'Centro'),
    ('Salvador', 'BA', '71', '40020900', 'Avenida Sete de Setembro', 'São Pedro'),
    ('Recife', 'PE', '81', '50030030', 'Rua do Bom Jesus', 'Recife Antigo'),
    ('Fortaleza', 'CE', '85', '60165081', 'Avenida Dom Luís', 'Aldeota'),
    ('Goiânia', 'GO', '62', '74003010', 'Avenida Goiás', 'Setor Central'),
]
BRANDS = ('Aurora', 'Horizonte', 'Prisma', 'Vértice', 'Nexo')
SUPPLIERS = ('Circuito Sul Componentes|Ponte Digital Distribuidora|Conecta Peças|'
             'Âncora Suprimentos|Órbita Eletrônica|Ponto da Bancada|Trilha Tech Distribuição|'
             'Fonte Segura Componentes|Via Circuito Atacado|Litoral Informática|'
             'Serra Azul Suprimentos|Vale dos Chips|Central dos Conectores|'
             'Bancada Brasil Distribuição|Aliança Eletrônica|Norte das Peças|'
             'Arco Digital Componentes|Raiz Informática|Estação do Hardware|'
             'Polo das Telas|Rede de Componentes|Integra Suprimentos|'
             'Elo da Manutenção|Farol dos Circuitos').split('|')
# Os modelos são produtos conhecidos; preços são valores demonstrativos.
PROFILES = [
    ('Notebook', 'Dell', 'Inspiron 15 3520'),
    ('Notebook', 'Lenovo', 'IdeaPad 3'),
    ('Notebook', 'Acer', 'Aspire 5'),
    ('Notebook', 'Samsung', 'Book2'),
    ('Smartphone', 'Samsung', 'Galaxy A54'),
    ('Smartphone', 'Apple', 'iPhone 13'),
    ('Smartphone', 'Motorola', 'Moto G84'),
    ('Smartphone', 'Xiaomi', 'Redmi Note 12'),
    ('Tablet', 'Apple', 'iPad 9ª geração'),
    ('Tablet', 'Samsung', 'Galaxy Tab S6 Lite'),
    ('Desktop', 'Dell', 'OptiPlex 7090'),
    ('Desktop', 'Lenovo', 'ThinkCentre M70s'),
    ('Impressora', 'Epson', 'EcoTank L3250'),
    ('Impressora', 'HP', 'LaserJet Pro M404'),
]
# nome, preço, diagnóstico associado
COMPONENTS = {
    'Notebook': [('Teclado ABNT2', '165.90', 'Teclas intermitentes após teste de digitação'),
                 ('Bateria compatível', '289.90', 'Autonomia reduzida e desgaste das células'),
                 ('Tela compatível', '459.90', 'Painel com linhas verticais e falha de imagem'),
                 ('Conector de alimentação', '59.90', 'Conector de carga com folga e mau contato'),
                 ('Cooler compatível', '119.90', 'Ventoinha ruidosa e temperatura elevada')],
    'Smartphone': [('Tela compatível', '389.90', 'Vidro trincado e falha no toque'),
                   ('Bateria compatível', '159.90', 'Desligamento durante uso e bateria degradada'),
                   ('Conector de carga', '69.90', 'Carregamento intermitente e porta danificada'),
                   ('Alto-falante', '49.90', 'Áudio distorcido nas chamadas'),
                   ('Câmera traseira compatível', '189.90', 'Câmera sem foco após testes funcionais')],
    'Tablet': [('Tela compatível', '489.90', 'Toque sem resposta em parte do painel'),
               ('Bateria compatível', '219.90', 'Bateria descarrega mesmo em repouso'),
               ('Conector de carga', '79.90', 'Porta de carga com mau contato'),
               ('Alto-falante', '69.90', 'Som com ruído durante reprodução'),
               ('Flex de botões', '54.90', 'Botão de volume sem acionamento')],
    'Desktop': [('Fonte compatível', '279.90', 'Equipamento não liga; fonte reprovada em teste'),
                ('Memória RAM DDR4 8 GB', '149.90', 'Falha de memória durante inicialização'),
                ('SSD SATA 480 GB', '249.90', 'Unidade com erros de leitura e lentidão'),
                ('Ventoinha de gabinete', '39.90', 'Ventoinha travada e aquecimento do gabinete'),
                ('Bateria CMOS CR2032', '12.90', 'Perda das configurações de data e hora')],
    'Impressora': [('Rolete de alimentação', '89.90', 'Papel não traciona de forma regular'),
                   ('Kit de manutenção compatível', '219.90', 'Falhas recorrentes no transporte de papel'),
                   ('Sensor de papel', '49.90', 'Indicação de atolamento sem papel preso'),
                   ('Cabo de alimentação', '29.90', 'Cabo com rompimento próximo ao plugue'),
                   ('Engrenagem de tração', '64.90', 'Ruído mecânico e falha na alimentação')],
}
SERVICE_TYPES = [('Diagnóstico completo', 'Avaliação funcional e emissão de parecer técnico.', '65.00'),
                 ('Higienização interna', 'Remoção de resíduos e limpeza preventiva dos componentes.', '95.00'),
                 ('Instalação de componente', 'Instalação e teste de compatibilidade do componente.', '85.00'),
                 ('Teste de estabilidade', 'Verificação contínua de funcionamento após manutenção.', '45.00'),
                 ('Configuração e atualização', 'Ajuste de configurações e atualização de software.', '75.00'),
                 ('Revisão preventiva', 'Inspeção dos conectores, alimentação e funcionamento.', '110.00')]
EXPENSES = [('Aluguel da oficina', 'Locação do espaço de atendimento e bancada.', '2400.00'),
            ('Energia elétrica', 'Consumo das bancadas, iluminação e equipamentos.', '425.60'),
            ('Internet empresarial', 'Conexão usada no atendimento e nos diagnósticos.', '159.90'),
            ('Material de limpeza', 'Álcool isopropílico, panos e produtos para higienização.', '185.70'),
            ('Frete de componentes', 'Transporte de componentes para reposição de estoque.', '68.50'),
            ('Reposição de ferramentas', 'Pontas de precisão e acessórios de bancada.', '218.00'),
            ('Contabilidade', 'Honorários de escrituração e obrigações mensais.', '480.00'),
            ('Embalagens de entrega', 'Caixas, proteção antiestática e etiquetas.', '132.40'),
            ('Manutenção de equipamentos', 'Calibração e revisão dos equipamentos da bancada.', '315.00'),
            ('Assinatura de software técnico', 'Licenciamento das ferramentas de diagnóstico.', '89.90')]


def slug(value):
    return re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', value)
                  .encode('ascii', 'ignore').decode().lower()).strip('-')


def document(number, company=False):
    """Documentos sintéticos com dígitos verificadores, exclusivos deste lote."""
    digits = list(map(int, f'{number:08d}0001' if company else f'{number:09d}'))
    for weights in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2],
                    [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]) if company else (
                        list(range(10, 1, -1)), list(range(11, 1, -1))):
        rest = sum(a * b for a, b in zip(digits, weights)) % 11
        digits.append(0 if rest < 2 else 11 - rest)
    return ''.join(map(str, digits))


def generate(as_of, distribution='mixed', seed=SEED):
    rng = random.Random(seed)
    rows = {table: [] for table in TABLES}
    meta = {'as_of': as_of.isoformat(), 'seed': seed, 'distribution': distribution,
            'fictional': True, 'tenants': [], 'initial_stock': {}}
    people = [(a, b, c) for a in FIRST_NAMES for b in SURNAMES for c in SURNAMES if b != c]
    rng.shuffle(people)
    used_emails = set()

    def person():
        first, middle, last = people.pop()
        name = f'{first} {middle} {last}'
        email = f'{slug(name)}@pessoas.{DOMAIN}'
        if email in used_emails:
            return person()
        used_emails.add(email)
        return name, email

    def add(table, **values):
        if table not in JOIN_TABLES:
            values = {'Id': len(rows[table]) + 1, **values}
        rows[table].append(values)
        return values

    def stamp(day, hour=10):
        return datetime.combine(day, time(hour), timezone(timedelta(hours=-3)))

    for index in range(60):
        city, state, ddd, cep, street, district = CITIES[index % len(CITIES)]
        name = f'{BRANDS[index // len(CITIES)]} Assistência Técnica {city}'
        key = slug(name)
        category = 'Basico' if distribution == 'mixed' and index % 3 == 0 else 'Premium'
        phone = ddd + f'9{rng.randrange(10000000, 99999999)}'
        number = str(rng.randrange(45, 1800))
        opening = as_of - timedelta(days=210 + rng.randrange(180))
        tenant = add('AssistenciaTecnica', Nome=name, Documento=document(73000000 + index, True),
                     Email=f'{key}@assistencias.{DOMAIN}', Telefone=phone,
                     Endereco=f'{street}, {number}, {district}, {city} - {state}',
                     IdPlanoAssinatura=category, Ativo=True, CriadoEm=stamp(opening),
                     Logradouro=street, Numero=number, Complemento='Loja térrea',
                     Bairro=district, Cep=cep, Cidade=city, Estado=state)
        tid = tenant['Id']
        managers, technicians = [], []
        for role, count in [('Gerente', 1 if category == 'Basico' else 2 + index % 3),
                            ('Tecnico', 1 + index % 5 if category == 'Basico' else 3 + index % 10)]:
            for _ in range(count):
                full_name, email = person()
                staff = add('GerenteAssistencia', IdAssistenciaTecnica=tid, Nome=full_name,
                            Email=email, Celular=ddd + f'9{rng.randrange(10000000, 99999999)}',
                            SenhaHash='', Tipo=role, Cpf=document(500000000 + len(rows['GerenteAssistencia'])),
                            Ativo=True)
                (managers if role == 'Gerente' else technicians).append(staff)
        clients, devices = [], []
        for _ in range(18 + index % 25):
            full_name, email = person()
            account = add('ClienteConta', Email=email, SenhaHash='')
            client = add('ClienteAssistencia', IdAssistenciaTecnica=tid, IdConta=account['Id'],
                         Nome=full_name, Celular=ddd + f'9{rng.randrange(10000000, 99999999)}', Ativo=True)
            clients.append(client)
            for profile in rng.sample(PROFILES, rng.randint(1, 5)):
                kind, brand, model = profile
                devices.append(add('Dispositivo', IdAssistenciaTecnica=tid, IdCliente=client['Id'],
                                   Marca=brand, Modelo=model, Tipo=kind, Ativo=True))
        suppliers = []
        if category == 'Premium':
            for supplier_name in rng.sample(SUPPLIERS, 10 + index % 15):
                suppliers.append(add('Fornecedor', IdAssistenciaTecnica=tid, Nome=supplier_name,
                                     Email=f'{slug(supplier_name)}@fornecedores.{DOMAIN}',
                                     Telefone=ddd + f'3{rng.randrange(1000000, 9999999)}', Ativo=True))
        pieces = []
        # Pelo menos um componente de cada perfil, mais componentes variados.
        candidates = [(p, component) for p in PROFILES for component in COMPONENTS[p[0]]]
        chosen = [(p, COMPONENTS[p[0]][0]) for p in PROFILES]
        remaining = [item for item in candidates if item not in chosen]
        chosen += rng.sample(remaining, 2 + index % 25)
        diagnoses = {}
        for (kind, brand, model), (part_name, price, diagnosis) in chosen:
            initial = rng.randint(80, 160)
            piece = add('Peca', IdAssistenciaTecnica=tid, Nome=f'{part_name} — {model}',
                        Marca=brand, Modelo=model, Quantidade=initial, ValorUnitario=Decimal(price),
                        IdFornecedor=rng.choice(suppliers)['Id'] if suppliers else None, Ativo=True)
            pieces.append(piece)
            diagnoses[piece['Id']] = diagnosis
            meta['initial_stock'][piece['Id']] = initial
        services = []
        for kind in COMPONENTS:
            for title, description, price in rng.sample(SERVICE_TYPES, 2 + index % 5):
                services.append(add('Servico', IdAssistenciaTecnica=tid, Nome=f'{title} de {kind.lower()}',
                                    Descricao=description, ValorUnitario=Decimal(price), Ativo=True))
        n_orders = 10 + (index * 17) % 91
        n_paid = max(10, n_orders // 3)
        orders = []
        for n in range(n_orders):
            device = rng.choice(devices)
            status = 'Paga' if n < n_paid else (
                'Em aberto', 'Em andamento', 'Aguardando peças', 'Concluída', 'Cancelada')[(n - n_paid) % 5]
            received = as_of - timedelta(days=rng.randint(8, 180) if status in ('Paga', 'Concluída', 'Cancelada') else rng.randint(0, 30))
            completed = received + timedelta(days=rng.randint(1, 6)) if status in ('Paga', 'Concluída') else None
            compatible = [p for p in pieces if p['Marca'] == device['Marca'] and p['Modelo'] == device['Modelo']]
            selected = rng.sample(compatible, min(len(compatible), rng.randint(1, 3))) if status != 'Cancelada' and n % 4 else []
            selected_services = rng.sample([s for s in services if s['Nome'].endswith(device['Tipo'].lower())], rng.randint(1, 2)) if status != 'Cancelada' else []
            diagnosis = (diagnoses[selected[0]['Id']] if selected else
                         'Avaliação de funcionamento, conectores e alimentação solicitada pelo cliente')
            order = add('OrdemServico', IdAssistenciaTecnica=tid, IdCliente=device['IdCliente'],
                        IdDispositivo=device['Id'], IdResponsavel=rng.choice(technicians)['Id'],
                        Diagnostico=f'{device["Marca"]} {device["Modelo"]}: {diagnosis}.',
                        ValorMaoObra=Decimal(rng.randrange(60, 260, 10)),
                        ValorPeca=sum((p['ValorUnitario'] for p in selected), Decimal(0)),
                        ValorServico=sum((s['ValorUnitario'] for s in selected_services), Decimal(0)),
                        DataRecebimento=received, DataPrevista=received + timedelta(days=rng.randint(3, 12)),
                        DataConclusao=completed, Status=status, IdPeca=selected[0]['Id'] if selected else None, Ativo=True)
            orders.append(order)
            for p in selected:
                quantity = rng.randint(1, 2) if 'RAM' in p['Nome'] or 'CR2032' in p['Nome'] else 1
                order['ValorPeca'] += (quantity - 1) * p['ValorUnitario']
                p['Quantidade'] -= quantity
                add('OrdemServicoPeca', IdAssistenciaTecnica=tid, IdOrdemServico=order['Id'],
                    IdPeca=p['Id'], Quantidade=quantity, ValorUnitario=p['ValorUnitario'])
            for s in selected_services:
                add('OrdemServicoServico', IdAssistenciaTecnica=tid, IdOrdemServico=order['Id'],
                    IdServico=s['Id'], ValorUnitario=s['ValorUnitario'])
            if status == 'Paga':
                paid_on = completed + timedelta(days=rng.randint(0, 2))
                total = sum(order[k] for k in ('ValorMaoObra', 'ValorPeca', 'ValorServico'))
                add('PagamentoOS', IdAssistenciaTecnica=tid, IdOrdemServico=order['Id'],
                    Data=paid_on, Forma=rng.choice(('Pix', 'Dinheiro', 'Cartão de crédito', 'Cartão de débito', 'Transferência')), Valor=total)
                add('Lancamento', IdAssistenciaTecnica=tid, Tipo='Receita', Nome=f'Manutenção de {device["Modelo"]}',
                    Descricao=f'Pagamento do atendimento: {diagnosis.lower()}.', Valor=total,
                    Data=paid_on, IdOrdemServico=order['Id'], Ativo=True)
        if category == 'Premium':
            for n in range(10 + index % 31):
                title, description, price = EXPENSES[n % len(EXPENSES)]
                day = as_of - timedelta(days=(n // len(EXPENSES)) * 30 + rng.randint(0, 29))
                add('Lancamento', IdAssistenciaTecnica=tid, Tipo='Despesa', Nome=title,
                    Descricao=description, Valor=Decimal(price), Data=day, IdOrdemServico=None, Ativo=True)
            for n in range(5 + index % 16):
                device = rng.choice(devices)
                add('Lancamento', IdAssistenciaTecnica=tid, Tipo='Receita',
                    Nome=f'Consultoria para {device["Tipo"].lower()}',
                    Descricao=f'Orientação presencial sobre configuração e conservação de {device["Marca"]} {device["Modelo"]}.',
                    Valor=Decimal(rng.randrange(40, 180, 10)), Data=as_of - timedelta(days=rng.randint(0, 150)),
                    IdOrdemServico=None, Ativo=True)
        for n in range(10 + (index * 11) % 91):
            order = rng.choice(orders)
            device = next(d for d in devices if d['Id'] == order['IdDispositivo'])
            author = rng.choice(technicians if n % 2 else managers)
            recipient = rng.choice(technicians) if author['Tipo'] == 'Gerente' else None
            counterpart = recipient or rng.choice(managers)
            topic, description = rng.choice([
                (f'Revisão do diagnóstico do {device["Modelo"]}', 'Confira os testes registrados e indique se precisamos de avaliação complementar.'),
                (f'Prazo de entrega do {device["Modelo"]}', 'Precisamos confirmar o prazo de conclusão antes de atualizar o cliente.'),
                (f'Componente para {device["Modelo"]}', 'Verifique a disponibilidade do componente compatível e a previsão de reposição.'),
                (f'Testes finais do {device["Modelo"]}', 'Solicito repetir os testes funcionais e registrar o resultado antes da entrega.'),
                (f'Aprovação do orçamento do {device["Modelo"]}', 'Confirme com o cliente a autorização do orçamento e registre o retorno.'),
            ])
            age = min(90, (as_of - order['DataRecebimento']).days)
            created = stamp(as_of - timedelta(days=rng.randint(0, age)), rng.randint(8, 16))
            status = ('Em aberto', 'Em andamento', 'Concluída', 'Cancelada')[n % 4]
            request = add('Solicitacao', IdAssistenciaTecnica=tid, IdAutor=author['Id'],
                          IdDestinatario=recipient['Id'] if recipient else None, Assunto=topic,
                          Descricao=f'{description} Atendimento de {device["Marca"]} {device["Modelo"]}, recebido em {order["DataRecebimento"]:%d/%m/%Y}.',
                          DescricaoPeca=f'Componente compatível com {device["Marca"]} {device["Modelo"]}' if topic.startswith('Componente') else '',
                          Status=status, Ativo=True, CriadoEm=created)
            if n % 5:
                messages = [f'Vou conferir o atendimento do {device["Modelo"]} na bancada e retorno com o resultado.',
                            'Obrigado. Registre os detalhes dos testes para alinharmos o retorno ao cliente.',
                            'Conferência realizada. O parecer foi atualizado e o próximo passo está alinhado.']
                if status == 'Cancelada':
                    messages[-1] = 'A solicitação foi cancelada após alinhamento com o cliente.'
                for k, message in enumerate(messages[:rng.randint(1, 3)]):
                    add('RespostaSolicitacao', IdAssistenciaTecnica=tid, IdSolicitacao=request['Id'],
                        IdAutor=(counterpart if k % 2 == 0 else author)['Id'], Mensagem=message,
                        CriadoEm=created + timedelta(minutes=20 * (k + 1)))
        # Somente competências que já venceram no dia 15; o cron gera as próximas.
        month = as_of.replace(day=1)
        for offset in range(6):
            period = month
            for _ in range(offset):
                period = (period - timedelta(days=1)).replace(day=1)
            due = period.replace(day=15)
            if due > as_of:
                continue
            paid = offset > 1 or index % 4 != 0
            add('CobrancaAssinatura', IdAssistenciaTecnica=tid, IdPlanoAssinatura=category,
                Mes=period.month, Ano=period.year, Valor=Decimal('300' if category == 'Basico' else '500'),
                Paga=paid, DataPagamento=due + timedelta(days=index % 4) if paid else None,
                GeradoEm=stamp(due, 9), Ativo=True)
        meta['tenants'].append({'id': tid, 'nome': name, 'categoria': category,
                                'gerente': managers[0]['Email'], 'tecnico': technicians[0]['Email'],
                                'cliente': next(a['Email'] for a in rows['ClienteConta'] if a['Id'] == clients[0]['IdConta'])})
    return rows, meta


def validate(rows, meta):
    """Valida o grafo completo e as regras que o SQL, sozinho, não garante."""
    lookup = {t: {r['Id']: r for r in records} for t, records in rows.items() if t not in JOIN_TABLES}
    def require(condition, message):
        if not condition:
            raise ValueError(message)
    require(len(rows['AssistenciaTecnica']) > 50, 'São necessárias mais de 50 assistências')
    require(len(rows['ClienteConta']) >= 100, 'São necessários pelo menos 100 clientes')
    require(len({r['Email'] for r in rows['ClienteConta']}) == len(rows['ClienteConta']), 'Email de cliente duplicado')
    for table, records in rows.items():
        for row in records:
            for column, target in REFERENCES.items():
                if row.get(column) is None:
                    continue
                ref = lookup[target].get(row[column])
                require(ref is not None, f'Vínculo ausente em {table}.{column}')
                if 'IdAssistenciaTecnica' in ref:
                    require(ref['IdAssistenciaTecnica'] == row['IdAssistenciaTecnica'], f'Vínculo entre assistências em {table}')
    for tenant in meta['tenants']:
        tid = tenant['id']
        subset = {t: [r for r in records if r.get('IdAssistenciaTecnica') == tid] for t, records in rows.items()}
        team = [row for row in subset['GerenteAssistencia'] if row['Ativo']]
        require(any(u['Tipo'] == 'Gerente' for u in team), 'Assistência sem gerente')
        for table in ('OrdemServico', 'Solicitacao', 'Peca', 'Servico'):
            require(10 <= len(subset[table]) <= 100, f'Quantidade fora do intervalo: {table}')
        if tenant['categoria'] == 'Basico':
            require(sum(u['Tipo'] == 'Gerente' for u in team) == 1, 'Básico excedeu gerentes')
            require(1 <= sum(u['Tipo'] == 'Tecnico' for u in team) <= 5, 'Básico excedeu técnicos')
            require(not subset['Fornecedor'], 'Fornecedor no Básico')
            require(all(r['Tipo'] == 'Receita' and r['IdOrdemServico'] for r in subset['Lancamento']), 'Lançamento manual no Básico')
        else:
            require(10 <= len(subset['Fornecedor']) <= 100, 'Quantidade de fornecedores inválida')
            for kind in ('Receita', 'Despesa'):
                require(10 <= sum(r['Tipo'] == kind for r in subset['Lancamento']) <= 100, f'Quantidade de {kind} inválida')
    consumption = {}
    piece_totals, service_totals = {}, {}
    for item in rows['OrdemServicoPeca']:
        pid, oid = item['IdPeca'], item['IdOrdemServico']
        consumption[pid] = consumption.get(pid, 0) + item['Quantidade']
        piece_totals[oid] = piece_totals.get(oid, Decimal(0)) + item['Quantidade'] * item['ValorUnitario']
        device = lookup['Dispositivo'][lookup['OrdemServico'][oid]['IdDispositivo']]
        part = lookup['Peca'][pid]
        require((device['Marca'], device['Modelo']) == (part['Marca'], part['Modelo']), 'Peça incompatível com dispositivo')
    for item in rows['OrdemServicoServico']:
        oid = item['IdOrdemServico']
        service_totals[oid] = service_totals.get(oid, Decimal(0)) + item['ValorUnitario']
    for piece in rows['Peca']:
        require(piece['Quantidade'] >= 0, 'Estoque negativo')
        require(piece['Quantidade'] + consumption.get(piece['Id'], 0) == meta['initial_stock'][piece['Id']], 'Estoque inconsistente')
    payments = {r['IdOrdemServico']: r for r in rows['PagamentoOS']}
    receipts = {r['IdOrdemServico']: r for r in rows['Lancamento'] if r['IdOrdemServico']}
    require(len(payments) == len(rows['PagamentoOS']), 'Pagamento duplicado')
    require(len(receipts) == sum(bool(r['IdOrdemServico']) for r in rows['Lancamento']), 'Receita de OS duplicada')
    as_of = date.fromisoformat(meta['as_of'])
    for order in rows['OrdemServico']:
        oid = order['Id']
        device = lookup['Dispositivo'][order['IdDispositivo']]
        require(device['IdCliente'] == order['IdCliente'], 'OS de cliente diferente do dispositivo')
        require(order['DataRecebimento'] <= order['DataPrevista'], 'Prazo inválido')
        require(order['ValorPeca'] == piece_totals.get(oid, Decimal(0)), 'Total de peças inconsistente')
        require(order['ValorServico'] == service_totals.get(oid, Decimal(0)), 'Total de serviços inconsistente')
        require(bool(order['DataConclusao']) == (order['Status'] in ('Paga', 'Concluída')), 'Conclusão inconsistente')
        if order['DataConclusao']:
            require(order['DataRecebimento'] <= order['DataConclusao'] <= as_of, 'Data de conclusão inválida')
        if order['Status'] == 'Paga':
            require(oid in payments and oid in receipts, 'OS paga sem pagamento e receita')
            total = sum(order[k] for k in ('ValorPeca', 'ValorServico', 'ValorMaoObra'))
            require(payments[oid]['Valor'] == receipts[oid]['Valor'] == total, 'Pagamento divergente')
            require(order['DataConclusao'] <= payments[oid]['Data'] <= as_of, 'Data de pagamento inválida')
            require(receipts[oid]['Data'] == payments[oid]['Data'], 'Data da receita divergente')
        else:
            require(oid not in payments and oid not in receipts, 'Pagamento em OS não paga')
    device_counts = {}
    for device in rows['Dispositivo']:
        device_counts[device['IdCliente']] = device_counts.get(device['IdCliente'], 0) + 1
    for client in rows['ClienteAssistencia']:
        require(1 <= device_counts.get(client['Id'], 0) <= 5, 'Cliente sem dispositivos ou acima do intervalo')
    for request in rows['Solicitacao']:
        author = lookup['GerenteAssistencia'][request['IdAutor']]
        require(author['Tipo'] != 'Tecnico' or request['IdDestinatario'] is None, 'Técnico não pode direcionar solicitação')
        require(request['CriadoEm'].date() <= as_of, 'Solicitação futura')
    for reply in rows['RespostaSolicitacao']:
        request = lookup['Solicitacao'][reply['IdSolicitacao']]
        author = lookup['GerenteAssistencia'][reply['IdAutor']]
        require(reply['CriadoEm'] > request['CriadoEm'], 'Resposta anterior à solicitação')
        require(author['Tipo'] == 'Gerente' or author['Id'] in (request['IdAutor'], request['IdDestinatario']), 'Resposta sem permissão')
    for charge in rows['CobrancaAssinatura']:
        require(charge['Paga'] == bool(charge['DataPagamento']), 'Cobrança inconsistente')
        require(charge['GeradoEm'].date() <= as_of, 'Cobrança futura')
    return summary(rows, meta)


def summary(rows, meta):
    ranges = {}
    for table in ('GerenteAssistencia', 'ClienteAssistencia', 'Dispositivo', 'OrdemServico',
                  'Solicitacao', 'Peca', 'Servico', 'Fornecedor'):
        counts = [sum(r.get('IdAssistenciaTecnica') == t['id'] for r in rows[table])
                  for t in meta['tenants'] if table != 'Fornecedor' or t['categoria'] == 'Premium']
        ranges[table] = {'min': min(counts), 'max': max(counts)}
    for kind in ('Receita', 'Despesa'):
        counts = [sum(r['IdAssistenciaTecnica'] == t['id'] and r['Tipo'] == kind for r in rows['Lancamento'])
                  for t in meta['tenants'] if t['categoria'] == 'Premium']
        ranges[kind + 'Premium'] = {'min': min(counts), 'max': max(counts)}
    return {'data_referencia': meta['as_of'], 'dados_ficticios': True,
            'assistencias_por_plano': {p: sum(t['categoria'] == p for t in meta['tenants']) for p in ('Basico', 'Premium')},
            'totais': {t: len(r) for t, r in rows.items()},
            'receitas': sum(r['Tipo'] == 'Receita' for r in rows['Lancamento']),
            'despesas': sum(r['Tipo'] == 'Despesa' for r in rows['Lancamento']),
            'intervalos_por_assistencia': ranges}


def load_env(path):
    if path:
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.strip() and not line.lstrip().startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ[key.strip()] = value.strip().strip('\"').strip("'")


def load_existing(connection):
    from db import all_rows
    rows = {}
    tenants = all_rows(connection, '''SELECT * FROM public."AssistenciaTecnica"
        WHERE "Email" LIKE %s ORDER BY "Id"''', (f'%@assistencias.{DOMAIN}',))
    rows['AssistenciaTecnica'] = tenants
    ids = [r['Id'] for r in tenants]
    for table in TABLES[1:]:
        if table == 'ClienteConta':
            rows[table] = all_rows(connection, '''SELECT c.* FROM public."ClienteConta" c
                WHERE c."Id" IN (SELECT "IdConta" FROM public."ClienteAssistencia"
                WHERE "IdAssistenciaTecnica"=ANY(%s)) ORDER BY c."Id"''', (ids,))
        else:
            rows[table] = all_rows(connection, f'SELECT * FROM public."{table}" WHERE "IdAssistenciaTecnica"=ANY(%s)', (ids,))
    return rows


def remap(rows, maps):
    for table, records in rows.items():
        for row in records:
            if table not in JOIN_TABLES:
                row['Id'] = maps[table][row['Id']]
            for column, target in REFERENCES.items():
                if row.get(column) is not None:
                    row[column] = maps[target][row[column]]


def compare_existing(actual, expected):
    """Verifica cada campo gerado, preservando hashes e valores padrão do banco."""
    for table in TABLES:
        keys = ('IdAssistenciaTecnica', 'IdOrdemServico', 'IdPeca' if table == 'OrdemServicoPeca' else 'IdServico') if table in JOIN_TABLES else ('Id',)
        index = {tuple(row[k] for k in keys): row for row in actual[table]}
        if len(actual[table]) != len(expected[table]):
            raise ValueError(f'Lote existente divergente em {table}: não será alterado')
        for row in expected[table]:
            stored = index.get(tuple(row[k] for k in keys))
            if stored is None:
                raise ValueError(f'Registro ausente em {table}')
            for key, value in row.items():
                if key != 'SenhaHash' and stored[key] != value:
                    raise ValueError(f'Lote existente divergente em {table}.{key}: não será alterado')


def copy_rows(connection, table, records):
    if not records:
        return
    columns = tuple(records[0])
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    for row in records:
        writer.writerow([r'\N' if row[c] is None else row[c] for c in columns])
    stream.seek(0)
    column_sql = ','.join(f'"{c}"' for c in columns)
    cursor = connection.cursor()
    try:
        cursor.execute(f'''COPY public."{table}" ({column_sql}) FROM STDIN WITH (FORMAT CSV, NULL '\\N')''', stream=stream)
    finally:
        cursor.close()


def persist(rows, meta, verify_only=False, credential_path=None):
    import auth
    from db import all_rows, execute, one, transaction
    result = validate(rows, meta)
    # PBKDF2 é executado fora da transação de escrita para não ocupar o pooler.
    password = None
    if not verify_only:
        with transaction(read_only=True) as connection:
            present = one(connection, '''SELECT "Id" FROM public."AssistenciaTecnica"
                WHERE "Email" LIKE %s LIMIT 1''', (f'%@assistencias.{DOMAIN}',))
        if not present:
            password = os.environ.get('SEED_PASSWORD') or ('Er' + secrets.token_hex(4) + '!')
            auth.validate_password(password)
            accounts = rows['GerenteAssistencia'] + rows['ClienteConta']
            for n, row in enumerate(accounts):
                row['SenhaHash'] = auth.password_hash(password)
                if n % 400 == 0:
                    print(f'Preparando credenciais: {n}/{len(accounts)}', flush=True)
    with transaction() as connection:
        # Serializa apenas execuções deste gerador; não bloqueia o sistema inteiro.
        execute(connection, 'SELECT pg_advisory_xact_lock(%s)', (2026120860,))
        plans = all_rows(connection, '''SELECT "Id","Categoria","ValorMensal" FROM public."PlanoAssinatura" WHERE "Ativo" ORDER BY "Id"''')
        by_category = {}
        for plan in plans:
            by_category.setdefault(plan['Categoria'], plan)
        if not {'Basico', 'Premium'} <= by_category.keys():
            raise ValueError('O banco precisa ter planos Básico e Premium ativos')
        for table in ('AssistenciaTecnica', 'CobrancaAssinatura'):
            for row in rows[table]:
                plan = by_category[row['IdPlanoAssinatura']]
                row['IdPlanoAssinatura'] = plan['Id']
                if table == 'CobrancaAssinatura':
                    row['Valor'] = plan['ValorMensal']
        existing = load_existing(connection)
        if existing['AssistenciaTecnica']:
            maps = {}
            # Este gerador insere cada tabela na ordem local dos IDs.
            for table in TABLES:
                if table in JOIN_TABLES:
                    continue
                if len(existing[table]) != len(rows[table]):
                    raise ValueError(f'Lote existente incompleto ou editado em {table}; nenhum dado foi alterado')
                maps[table] = {r['Id']: s['Id'] for r, s in zip(rows[table], sorted(existing[table], key=lambda x: x['Id']))}
            remap(rows, maps)
            compare_existing(existing, rows)
            print('Lote já existente: conferência integral concluída, nenhuma inserção.', flush=True)
            return result, False
        if verify_only:
            raise ValueError('A população ainda não existe neste banco')
        if password is None:
            raise ValueError('O lote foi removido durante a conferência; execute novamente')
        # Reserva IDs pelas sequências existentes sem tocar nos registros atuais.
        maps = {}
        for table in TABLES:
            if table in JOIN_TABLES:
                continue
            assigned = all_rows(connection, '''SELECT nextval(pg_get_serial_sequence(%s,'Id')) AS id
                FROM generate_series(1,%s)''', (f'public."{table}"', len(rows[table])))
            maps[table] = {row['Id']: allocated['id'] for row, allocated in zip(rows[table], assigned)}
        remap(rows, maps)
        for table in TABLES:
            copy_rows(connection, table, rows[table])
            print(f'{table}: {len(rows[table])} registros inseridos', flush=True)
        compare_existing(load_existing(connection), rows)
        # Grava antes do commit: falha ao salvar credenciais também desfaz os dados.
        access = {'senha': password, 'dados_ficticios': True, 'data_referencia': meta['as_of'],
                  'assistencias': [{**t, 'id': maps['AssistenciaTecnica'][t['id']]} for t in meta['tenants']]}
        credential_path.parent.mkdir(parents=True, exist_ok=True)
        credential_path.write_text(json.dumps(access, ensure_ascii=False, indent=2), encoding='utf-8')
    return result, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Acrescenta o lote no DATABASE_URL configurado')
    parser.add_argument('--verify-only', action='store_true', help='Confere o lote existente sem inserir')
    parser.add_argument('--env-file', type=Path)
    parser.add_argument('--as-of', type=date.fromisoformat, default=date(2026, 12, 8))
    parser.add_argument('--distribution', choices=('mixed', 'premium'), default='mixed')
    parser.add_argument('--report', type=Path)
    parser.add_argument('--credentials', type=Path, default=Path(__file__).resolve().parents[1] / 'temp/private-deploy/populacao-acessos.json')
    args = parser.parse_args()
    if args.apply and args.verify_only:
        parser.error('Escolha --apply ou --verify-only')
    rows, meta = generate(args.as_of, args.distribution)
    report = validate(rows, meta)
    if args.apply or args.verify_only:
        load_env(args.env_file)
        report, created = persist(rows, meta, args.verify_only, args.credentials)
        report['estado'] = 'inserido e conferido' if created else 'existente e conferido'
    else:
        report['estado'] = 'simulação validada, sem conexão com o banco'
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
