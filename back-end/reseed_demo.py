"""Reconstrói os dados de demonstração, com backup e troca transacional.

O padrão é somente simular. --apply --confirm RESET_ERGON executa a limpeza.
O Master e os dois planos são recriados com as credenciais/configurações atuais.
IDs não são reutilizados e todas as sessões anteriores são invalidadas.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import random
import secrets
import subprocess
from urllib.parse import unquote, urlparse
from uuid import NAMESPACE_URL, uuid5

import seed_demo as seed
from services import charge_with_due_date, monthly_charge_reference

AS_OF = date(2026, 12, 10)
SPECIAL = {1: ('Kent Assistência Técnica','Basico'), 2: ('Wayne Tech','Premium')}
OS_STATUS = ('Em aberto','Em andamento','Aguardando peças','Concluída','Cancelada','Paga')
REQUEST_STATUS = ('Em aberto','Em andamento','Concluída','Cancelada')
PAYMENTS = ('Pix','Dinheiro','Cartão de crédito','Cartão de débito','Transferência')
EXTRA_PROFILES = [
    ('Monitor','LG','UltraGear 24GN600'), ('Televisão','Samsung','Crystal UHD CU8000'),
    ('Console','Sony','PlayStation 5'), ('Smartwatch','Samsung','Galaxy Watch6'),
    ('Outro','JBL','Flip 6'),
]
RESET_TABLES = (*seed.TABLES, 'Administrador','PlanoAssinatura','ConviteCadastro',
                'RecuperacaoSenha','TokenAssistencia','PeriodoCobrancaExcluido',
                'CobrancaAssistenciaExcluida','CobrancaAvulsaCriacao')


def stamp(day, hour=10):
    return datetime.combine(day,time(hour),timezone(timedelta(hours=-3)))


def build(as_of=AS_OF):
    rows,meta=seed.generate(as_of,seed=int(as_of.strftime('%Y%m%d')))
    rng=random.Random(int(as_of.strftime('%Y%m%d'))+91)
    used={r['Email'] for table in ('GerenteAssistencia','ClienteConta') for r in rows[table]}
    next_ids={table:max((r['Id'] for r in records),default=0) for table,records in rows.items() if table not in seed.JOIN_TABLES}

    def add(table,**values):
        if table not in seed.JOIN_TABLES:
            next_ids[table]+=1;values={'Id':next_ids[table],**values}
        rows[table].append(values);return values

    def person(domain):
        while True:
            name=f'{rng.choice(seed.FIRST_NAMES)} {rng.choice(seed.SURNAMES)} {rng.choice(seed.SURNAMES)}'
            email=f'{seed.slug(name)}@{domain}.ergon.example'
            if email not in used:
                used.add(email);return name,email

    def new_client(tid):
        name,email=person('clientes')
        account=add('ClienteConta',Email=email,SenhaHash='')
        client=add('ClienteAssistencia',IdAssistenciaTecnica=tid,IdConta=account['Id'],Nome=name,
                   Celular='119'+str(rng.randrange(10000000,99999999)),Ativo=True)
        profiles=[('Celular' if p[0]=='Smartphone' else 'Computador' if p[0]=='Desktop' else p[0],*p[1:]) for p in seed.PROFILES]+EXTRA_PROFILES
        for kind,brand,model in rng.sample(profiles,1+client['Id']%5):
            add('Dispositivo',IdAssistenciaTecnica=tid,IdCliente=client['Id'],Tipo=kind,Marca=brand,Modelo=model,Ativo=True)
        return client

    # Tipos iguais aos disponíveis nos formulários atuais.
    for device in rows['Dispositivo']:
        device['Tipo']={'Smartphone':'Celular','Desktop':'Computador'}.get(device['Tipo'],device['Tipo'])
    for service in rows['Servico']:
        service['Nome']=service['Nome'].replace('smartphone','celular').replace('desktop','computador')
    # Os dois cenários completos são reconstruídos, conservando os demais tenants.
    for table in ('OrdemServico','OrdemServicoPeca','OrdemServicoServico','PagamentoOS','Solicitacao','RespostaSolicitacao'):
        rows[table]=[r for r in rows[table] if r['IdAssistenciaTecnica'] not in SPECIAL]
    rows['Lancamento']=[r for r in rows['Lancamento'] if r['IdAssistenciaTecnica'] not in SPECIAL]
    rows['CobrancaAssinatura']=[];next_ids['CobrancaAssinatura']=0
    for tid,(name,category) in SPECIAL.items():
        tenant=next(r for r in rows['AssistenciaTecnica'] if r['Id']==tid)
        tenant.update(Nome=name,Email=f'{seed.slug(name)}@assistencias.ergon.example')
        entry=next(r for r in meta['tenants'] if r['id']==tid)
        entry.update(nome=name)
        team=[r for r in rows['GerenteAssistencia'] if r['IdAssistenciaTecnica']==tid]
        manager=next(r for r in team if r['Tipo']=='Gerente')
        technician=next(r for r in team if r['Tipo']=='Tecnico')
        domain='wayne-tech' if tid==2 else 'kent-assistencia'
        manager.update(Nome='Bruno Henrique Almeida' if tid==2 else 'Ana Beatriz Carvalho',Email=f'gerencia@{domain}.ergon.example')
        technician.update(Nome='Lucas Rafael Ferreira' if tid==2 else 'Rafael Mendes Costa',Email=f'oficina@{domain}.ergon.example')
        for role,target in [('Tecnico',8 if tid==2 else 5)]:
            while sum(r['Tipo']==role and r['Ativo'] for r in team)<target:
                full,email=person('equipe')
                team.append(add('GerenteAssistencia',IdAssistenciaTecnica=tid,Nome=full,Email=email,
                                Celular='119'+str(rng.randrange(10000000,99999999)),SenhaHash='',Tipo=role,
                                Cpf=seed.document(610000000+next_ids['GerenteAssistencia']),Ativo=True))
        for role in ('Gerente','Tecnico'):
            full,email=person('equipe')
            add('GerenteAssistencia',IdAssistenciaTecnica=tid,Nome=full,Email=email,
                Celular='119'+str(rng.randrange(10000000,99999999)),SenhaHash='',Tipo=role,
                Cpf=seed.document(610000000+next_ids['GerenteAssistencia']),Ativo=False)
        clients=[r for r in rows['ClienteAssistencia'] if r['IdAssistenciaTecnica']==tid]
        while len(clients)<100:clients.append(new_client(tid))
        primary=clients[0]
        primary['Nome']='Camila Souza Ribeiro' if tid==2 else 'Mariana Oliveira Santos'
        account=next(r for r in rows['ClienteConta'] if r['Id']==primary['IdConta'])
        account['Email']=f'atendimento-cliente@{domain}.ergon.example'
        entry.update(gerente=manager['Email'],tecnico=technician['Email'],cliente=account['Email'])
        # Garante cobertura dos dez tipos, inclusive dispositivos menos comuns.
        devices=[r for r in rows['Dispositivo'] if r['IdAssistenciaTecnica']==tid]
        for kind,brand,model in EXTRA_PROFILES:
            if not any(d['Tipo']==kind for d in devices):
                owner=next(c for c in clients if sum(d['IdCliente']==c['Id'] for d in devices)<5)
                devices.append(add('Dispositivo',IdAssistenciaTecnica=tid,IdCliente=owner['Id'],Tipo=kind,Marca=brand,Modelo=model,Ativo=True))
        suppliers=[r for r in rows['Fornecedor'] if r['IdAssistenciaTecnica']==tid]
        if category=='Premium':
            existing={r['Nome'] for r in suppliers}
            for supplier_name in seed.SUPPLIERS:
                if supplier_name not in existing:
                    suppliers.append(add('Fornecedor',IdAssistenciaTecnica=tid,Nome=supplier_name,
                                         Email=f'{seed.slug(supplier_name)}@fornecedores.ergon.example',Telefone='193'+str(rng.randrange(1000000,9999999)),Ativo=True))
            add('Fornecedor',IdAssistenciaTecnica=tid,Nome='Bancada Horizonte Distribuição',Email='contato@bancada-horizonte.ergon.example',Telefone='1932457710',Ativo=False)
        pieces=[r for r in rows['Peca'] if r['IdAssistenciaTecnica']==tid]
        for piece in pieces:
            piece['Quantidade']=meta['initial_stock'][piece['Id']]
        for kind,brand,model in EXTRA_PROFILES:
            for title,price in (('Conector compatível','79.90'),('Módulo de alimentação compatível','189.90')):
                piece=add('Peca',IdAssistenciaTecnica=tid,Nome=f'{title} — {model}',Marca=brand,Modelo=model,
                          Quantidade=120,ValorUnitario=Decimal(price),IdFornecedor=rng.choice(suppliers)['Id'] if suppliers else None,Ativo=True)
                pieces.append(piece);meta['initial_stock'][piece['Id']]=120
        # Estados de catálogo que não serão usados nas novas OSs.
        for title,qty,price,active in [('Adaptador USB-C de bancada',0,Decimal('69.90'),True),
                                       ('Pasta térmica de precisão',2,Decimal('35.00'),True),
                                       ('Conector de teste em avaliação',8,None,True),
                                       ('Cabo de alimentação para garantia',12,Decimal('0'),True),
                                       ('Fonte de bancada descontinuada',5,Decimal('215'),False)]:
            p=add('Peca',IdAssistenciaTecnica=tid,Nome=title,Marca='Compatível',Modelo='Uso de bancada',Quantidade=qty,
                  ValorUnitario=price,IdFornecedor=None,Ativo=active)
            meta['initial_stock'][p['Id']]=qty
        services=[r for r in rows['Servico'] if r['IdAssistenciaTecnica']==tid]
        kinds=sorted({d['Tipo'] for d in devices})
        for kind in kinds:
            for title,description,price in seed.SERVICE_TYPES[:3]:
                service_name=f'{title} de {kind.lower()}'
                if not any(s['Nome']==service_name for s in services):
                    services.append(add('Servico',IdAssistenciaTecnica=tid,Nome=service_name,Descricao=description,
                                        ValorUnitario=Decimal(price),Ativo=True))
        add('Servico',IdAssistenciaTecnica=tid,Nome='Avaliação em garantia',Descricao='',ValorUnitario=Decimal('0'),Ativo=True)
        add('Servico',IdAssistenciaTecnica=tid,Nome='Recuperação em mídia descontinuada',Descricao='Procedimento arquivado; não disponível para novos atendimentos.',ValorUnitario=Decimal('180'),Ativo=False)
        technicians=[u for u in team if u['Tipo']=='Tecnico' and u['Ativo']]
        managers=[u for u in team if u['Tipo']=='Gerente' and u['Ativo']]
        orders=[]
        for index in range(100):
            kind=kinds[index%len(kinds)]
            device=rng.choice([d for d in devices if d['Tipo']==kind])
            status=OS_STATUS[index%len(OS_STATUS)]
            received=as_of-timedelta(days=5+index%5 if index<30 else rng.randint(10,180))
            closed=received+timedelta(days=2) if status in ('Concluída','Paga') else None
            courtesy=index==17
            available=[p for p in pieces if p['Marca']==device['Marca'] and p['Modelo']==device['Modelo'] and p['Quantidade']>=2]
            selected=rng.sample(available,min(len(available),1+index%3)) if status!='Cancelada' and index%4 and not courtesy else []
            catalog=[s for s in services if s['Nome'].endswith(kind.lower()) and s['Ativo']]
            chosen_services=rng.sample(catalog,min(len(catalog),1+index%2)) if status!='Cancelada' and not courtesy else []
            diagnosis=('Avaliação em garantia, sem cobrança ao cliente' if courtesy else rng.choice([
                'Falha intermitente de alimentação; conectores e tensão da fonte serão conferidos',
                'Aquecimento acima do esperado durante uso; necessária revisão de ventilação e limpeza',
                'Funcionamento irregular após queda; inspeção das conexões e teste funcional solicitados',
                'Cliente relata perda de desempenho; diagnóstico e revisão preventiva autorizados',
                'Componente com desgaste confirmado na bancada; substituição e teste de estabilidade',
            ]))
            order=add('OrdemServico',IdAssistenciaTecnica=tid,IdCliente=device['IdCliente'],IdDispositivo=device['Id'],
                      IdResponsavel=technicians[index%len(technicians)]['Id'],Diagnostico=f'{device["Marca"]} {device["Modelo"]}: {diagnosis}.',
                      ValorMaoObra=Decimal(0 if courtesy else 60+10*(index%16)),ValorPeca=Decimal(0),
                      ValorServico=sum((s['ValorUnitario'] for s in chosen_services),Decimal(0)),
                      DataRecebimento=received,DataPrevista=received+timedelta(days=3+index%9),DataConclusao=closed,
                      Status=status,IdPeca=selected[0]['Id'] if selected else None,Ativo=index!=99)
            orders.append(order)
            for p in selected:
                quantity=2 if index%7==0 else 1
                p['Quantidade']-=quantity;order['ValorPeca']+=quantity*p['ValorUnitario']
                add('OrdemServicoPeca',IdAssistenciaTecnica=tid,IdOrdemServico=order['Id'],IdPeca=p['Id'],Quantidade=quantity,ValorUnitario=p['ValorUnitario'])
            for s in chosen_services:
                add('OrdemServicoServico',IdAssistenciaTecnica=tid,IdOrdemServico=order['Id'],IdServico=s['Id'],ValorUnitario=s['ValorUnitario'])
            if status=='Paga':
                total=sum(order[k] for k in ('ValorMaoObra','ValorPeca','ValorServico'))
                paid_on=closed+timedelta(days=1)
                add('PagamentoOS',IdAssistenciaTecnica=tid,IdOrdemServico=order['Id'],Data=paid_on,
                    Forma=PAYMENTS[(index//6)%len(PAYMENTS)],Valor=total)
                add('Lancamento',IdAssistenciaTecnica=tid,Tipo='Receita',Nome=f'Atendimento de {device["Modelo"]}',
                    Descricao=diagnosis,Valor=total,Data=paid_on,IdOrdemServico=order['Id'],Ativo=True)
        if category=='Premium':
            for index in range(24):
                title,description,price=seed.EXPENSES[index%len(seed.EXPENSES)]
                add('Lancamento',IdAssistenciaTecnica=tid,Tipo='Despesa',Nome=title,Descricao=description,
                    Valor=Decimal(price),Data=as_of-timedelta(days=(index*7)%150),IdOrdemServico=None,Ativo=index!=23)
            for index in range(20):
                device=devices[index%len(devices)]
                add('Lancamento',IdAssistenciaTecnica=tid,Tipo='Receita',Nome=f'Orientação técnica para {device["Modelo"]}',
                    Descricao='Configuração assistida e orientação de conservação do equipamento.',Valor=Decimal(60+index*5),
                    Data=as_of-timedelta(days=(index*9)%150),IdOrdemServico=None,Ativo=index!=19)
        for index in range(100):
            order=orders[index];device=next(d for d in devices if d['Id']==order['IdDispositivo'])
            author=technicians[index%len(technicians)] if index%2 else managers[index%len(managers)]
            recipient=None if author['Tipo']=='Tecnico' else technicians[(index+1)%len(technicians)]
            counterpart=recipient or managers[index%len(managers)]
            status=REQUEST_STATUS[index%4]
            created=stamp(as_of-timedelta(days=index%45),8+index%7)
            subject,body=rng.choice([
                ('Validação do diagnóstico','Confira os testes registrados e detalhe a causa da falha.'),
                ('Previsão de entrega','Confirme o prazo de conclusão para alinharmos o retorno ao cliente.'),
                ('Reposição de componente','Verifique a disponibilidade do componente compatível e a previsão de compra.'),
                ('Revisão do orçamento','Avalie o orçamento e confirme os itens antes de falar com o cliente.'),
                ('Teste final de bancada','Repita os testes funcionais e registre o resultado antes da entrega.'),
            ])
            request=add('Solicitacao',IdAssistenciaTecnica=tid,IdAutor=author['Id'],IdDestinatario=recipient['Id'] if recipient else None,
                        Assunto=f'{subject} do {device["Modelo"]}',Descricao=f'{body} Equipamento: {device["Marca"]} {device["Modelo"]}.',
                        DescricaoPeca=f'Componente compatível com {device["Modelo"]}' if index%3==0 else '',
                        Status=status,Ativo=index!=99,CriadoEm=created)
            for reply_index in range(0 if index%5==0 else 1+index%5):
                message=rng.choice(['Conferi o atendimento e vou repetir a medição na bancada.',
                                    'Obrigado pelo retorno. Vou alinhar o próximo passo com o cliente.',
                                    'O componente compatível foi localizado; aguardo confirmação do prazo.',
                                    'Os testes foram registrados e o equipamento está estável.',
                                    'O parecer foi atualizado com os detalhes solicitados.'])
                add('RespostaSolicitacao',IdAssistenciaTecnica=tid,IdSolicitacao=request['Id'],
                    IdAutor=(counterpart if reply_index%2==0 else author)['Id'],Mensagem=message,
                    CriadoEm=created+timedelta(minutes=15*(reply_index+1)))
        used_clients={o['IdCliente'] for o in orders}
        archived=next(c for c in reversed(clients) if c['Id'] not in used_clients)
        archived['Ativo']=False
        used_devices={o['IdDispositivo'] for o in orders}
        next(d for d in reversed(devices) if d['Id'] not in used_devices)['Ativo']=False
    # Uma conta de cliente com vínculos independentes nas duas assistências.
    shared=add('ClienteConta',Email='thiago.andrade@clientes.ergon.example',SenhaHash='')
    for tid in SPECIAL:
        client=add('ClienteAssistencia',IdAssistenciaTecnica=tid,IdConta=shared['Id'],Nome='Thiago Andrade Morais',Celular='11985647721',Ativo=True)
        for kind,brand,model in [('Notebook','Lenovo','IdeaPad 3'),('Celular','Motorola','Moto G84')]:
            add('Dispositivo',IdAssistenciaTecnica=tid,IdCliente=client['Id'],Tipo=kind,Marca=brand,Modelo=model,Ativo=True)
    meta['shared_client']=shared['Email']
    # No Básico, as dez receitas mínimas vêm exclusivamente de OSs pagas.
    for tenant in meta['tenants']:
        if tenant['categoria'] != 'Basico':
            continue
        tid=tenant['id']
        receipts=[r for r in rows['Lancamento'] if r['IdAssistenciaTecnica']==tid and r['Tipo']=='Receita']
        while len(receipts)<10:
            source=rng.choice([r for r in rows['OrdemServico'] if r['IdAssistenciaTecnica']==tid and r['Status']=='Paga'])
            values={k:v for k,v in source.items() if k!='Id'}
            values.update(IdPeca=None,ValorPeca=Decimal(0),ValorServico=Decimal(0),Ativo=True,
                          Diagnostico='Revisão preventiva concluída: limpeza das conexões e teste de funcionamento.',
                          ValorMaoObra=Decimal(rng.choice((80,120,150,180))))
            order=add('OrdemServico',**values)
            paid_on=source['DataConclusao']
            add('PagamentoOS',IdAssistenciaTecnica=tid,IdOrdemServico=order['Id'],Data=paid_on,
                Forma=rng.choice(PAYMENTS),Valor=order['ValorMaoObra'])
            receipts.append(add('Lancamento',IdAssistenciaTecnica=tid,Tipo='Receita',Nome='Revisão preventiva de equipamento',
                Descricao=order['Diagnostico'],Valor=order['ValorMaoObra'],Data=paid_on,IdOrdemServico=order['Id'],Ativo=True))
    guards=[]
    for tenant in meta['tenants']:
        tid,category=tenant['id'],tenant['categoria']
        period=as_of.replace(day=1)
        for offset in range(6):
            if offset:period=(period-timedelta(days=1)).replace(day=1)
            due=period.replace(day=15)
            paid=offset in (2,3,5)
            paid_on=due+timedelta(days=3 if offset==3 else -1 if offset==2 else 0) if paid else None
            add('CobrancaAssinatura',IdAssistenciaTecnica=tid,IdPlanoAssinatura=category,Mes=period.month,Ano=period.year,
                Valor=Decimal('300' if category=='Basico' else '500'),Paga=paid,DataPagamento=paid_on,
                GeradoEm=stamp(period-timedelta(days=1),9),Ativo=not(tid in SPECIAL and offset==4),
                Tipo='Mensalidade',Complemento=monthly_charge_reference(period.month,period.year),DataVencimento=None)
        if tid in SPECIAL:
            for index in range(4):
                due=as_of+timedelta(days=(7,-7,-4,-8)[index])
                paid=index>=2
                paid_on=as_of-timedelta(days=5 if index==2 else 4) if paid else None
                complement=('', 'Visita técnica e configuração de equipamentos na empresa.',
                            'Revisão preventiva contratada fora da mensalidade.',
                            'Suporte presencial para atualização, testes de conectividade e orientação sobre conservação dos equipamentos.')[index]
                charge=add('CobrancaAssinatura',IdAssistenciaTecnica=tid,IdPlanoAssinatura=category,
                           Mes=as_of.month,Ano=as_of.year,Valor=Decimal(('120.00','245.50','180.00','390.00')[index]),
                           Paga=paid,DataPagamento=paid_on,GeradoEm=stamp(as_of-timedelta(days=14)),Ativo=True,
                           Tipo='Avulsa',Complemento=complement,DataVencimento=due)
                guards.append({'Chave':str(uuid5(NAMESPACE_URL,f'ergon-reseed-{as_of}-{tid}-{charge["Id"]}')),
                               'IdAssistenciaTecnica':tid,'IdCobranca':charge['Id'],'DigestPayload':charge_digest(charge),
                               'CriadoEm':charge['GeradoEm']})
    meta.update(generation_version='reseed-v1',special_tenants=list(SPECIAL),guards=guards)
    return rows,meta


def charge_digest(row):
    payload=[row['IdAssistenciaTecnica'],row['Mes'],row['Ano'],str(row['Valor']),row['DataVencimento'].isoformat(),row['Complemento']]
    return hashlib.sha256(json.dumps(payload,ensure_ascii=False).encode()).hexdigest()


def validate(rows,meta):
    report=seed.validate(rows,meta)
    for tenant in meta['tenants']:
        receipts=sum(r['IdAssistenciaTecnica']==tenant['id'] and r['Tipo']=='Receita' for r in rows['Lancamento'])
        if not 10<=receipts<=100:raise ValueError('Quantidade de receitas fora do intervalo')
    as_of=date.fromisoformat(meta['as_of'])
    report['assistencias_especiais']=[]
    for tid in meta['special_tenants']:
        subset={t:[r for r in records if r.get('IdAssistenciaTecnica')==tid] for t,records in rows.items()}
        tenant=next(t for t in meta['tenants'] if t['id']==tid)
        checks={
            'todos_status_os':{r['Status'] for r in subset['OrdemServico']}==set(OS_STATUS),
            'todos_status_solicitacao':{r['Status'] for r in subset['Solicitacao']}==set(REQUEST_STATUS),
            'todas_formas_pagamento':{r['Forma'] for r in subset['PagamentoOS']}==set(PAYMENTS),
            'todos_status_cobranca':{charge_with_due_date(r,as_of)['Status'] for r in subset['CobrancaAssinatura'] if r['Ativo']}=={'Em aberto','Vencido','Paga','Paga em atraso'},
            'mensalidades_e_avulsas':{r['Tipo'] for r in subset['CobrancaAssinatura']}=={'Mensalidade','Avulsa'},
            'tipos_dispositivos':{r['Tipo'] for r in subset['Dispositivo']}=={'Celular','Computador','Notebook','Tablet','Impressora','Monitor','Televisão','Console','Smartwatch','Outro'},
            'estoque_zerado_baixo_normal':all(any(predicate(r) for r in subset['Peca']) for predicate in
                                          (lambda r:r['Quantidade']==0,lambda r:0<r['Quantidade']<=2,lambda r:r['Quantidade']>20)),
            'pecas_sem_preco_e_em_garantia':any(r['ValorUnitario'] is None for r in subset['Peca']) and any(r['ValorUnitario']==0 for r in subset['Peca']),
            'servico_sem_custo':any(r['ValorUnitario']==0 for r in subset['Servico']),
            'registros_ativos_inativos':all({r['Ativo'] for r in subset[t]}=={True,False} for t in ('GerenteAssistencia','ClienteAssistencia','Dispositivo','Peca','Servico','OrdemServico','Solicitacao','CobrancaAssinatura')),
            'os_com_sem_itens':any(r['ValorPeca']>0 for r in subset['OrdemServico']) and any(r['ValorPeca']==0 for r in subset['OrdemServico']),
            'os_sem_cobranca':any(sum(r[k] for k in ('ValorMaoObra','ValorPeca','ValorServico'))==0 for r in subset['OrdemServico']),
        }
        if not all(checks.values()):raise ValueError(f'Cobertura incompleta em {tenant["nome"]}: {[k for k,v in checks.items() if not v]}')
        report['assistencias_especiais'].append({'nome':tenant['nome'],'plano':tenant['categoria'],
            'cobertura':checks,'quantidades':{t:len(records) for t,records in subset.items() if records}})
    for charge in rows['CobrancaAssinatura']:
        due=charge_with_due_date(charge,as_of)['DataVencimento']
        if charge['GeradoEm'].date().isoformat()>due:raise ValueError('Cobrança gerada após o vencimento')
        if charge['DataPagamento'] and charge['DataPagamento']<charge['GeradoEm'].date():raise ValueError('Pagamento anterior à emissão')
    monthly=[(r['IdAssistenciaTecnica'],r['Mes'],r['Ano']) for r in rows['CobrancaAssinatura'] if r['Tipo']=='Mensalidade']
    if len(monthly)!=len(set(monthly)):raise ValueError('Mensalidade duplicada')
    lookup={t:{r['Id']:r for r in rows[t]} for t in ('ClienteAssistencia','Dispositivo','GerenteAssistencia')}
    for order in rows['OrdemServico']:
        if order['Ativo'] and order['Status'] not in ('Paga','Cancelada','Concluída'):
            for table,key in (('ClienteAssistencia','IdCliente'),('Dispositivo','IdDispositivo'),('GerenteAssistencia','IdResponsavel')):
                if not lookup[table][order[key]]['Ativo']:raise ValueError('OS pendente vinculada a cadastro inativo')
    accounts={r['Id'] for r in rows['ClienteConta']}
    if accounts!={r['IdConta'] for r in rows['ClienteAssistencia']}:raise ValueError('Conta de cliente sem vínculo')
    report['controles_avulsas']=len(meta['guards'])
    report['cliente_com_multiplos_vinculos']=True
    return report


def backup_database(root):
    stamp_value=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    path=root/f'temp/private-deploy/before-full-reseed-{stamp_value}.dump'
    path.parent.mkdir(parents=True,exist_ok=True)
    url=urlparse(os.environ['DATABASE_URL'])
    env=dict(os.environ,PGHOST=url.hostname,PGPORT=str(url.port or 5432),PGUSER=unquote(url.username or ''),
             PGPASSWORD=unquote(url.password or ''),PGDATABASE=unquote(url.path.lstrip('/')),PGCONNECT_TIMEOUT='20')
    if url.hostname not in ('localhost','127.0.0.1','::1'):
        env.update(PGSSLMODE='verify-full',PGSSLROOTCERT=str(root/'back-end/.certificado-supabase/prod-ca-2021.crt'))
    else:env['PGSSLMODE']='disable'
    pg_dump=os.environ.get('ERGON_PG_DUMP','F:/Programas/PostgreSQL/bin/pg_dump.exe')
    result=subprocess.run([pg_dump,'--format=custom','--schema=public','--no-owner','--no-acl','--file',str(path)],env=env,capture_output=True,text=True)
    if result.returncode or not path.exists() or path.stat().st_size<1000:
        path.with_suffix('.error.txt').write_text(result.stderr,encoding='utf-8')
        raise RuntimeError('Backup não concluído; nenhum dado foi apagado')
    print('Backup privado integral concluído.',flush=True)
    return path


def apply(rows,meta,credentials_path,root):
    import auth
    from db import transaction,all_rows,one,execute
    report=validate(rows,meta)
    with transaction(read_only=True) as c:
        actual={r['table_name'] for r in all_rows(c,"SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'")}
        if actual!=set(RESET_TABLES):raise ValueError(f'Esquema inesperado; reset não iniciado: {actual.symmetric_difference(RESET_TABLES)}')
        master=one(c,'''SELECT * FROM public."Administrador" WHERE "Ativo" AND "Master" ORDER BY "Id" LIMIT 1''')
        if not master:raise ValueError('Nenhum Master ativo para recriar o acesso administrativo')
        plans=all_rows(c,'''SELECT * FROM public."PlanoAssinatura" WHERE "Ativo" ORDER BY "Id"''')
        previous_versions={r['v'] for r in all_rows(c,'''SELECT "VersaoSessao" AS v FROM public."Administrador"
            UNION SELECT "VersaoSessao" FROM public."GerenteAssistencia" UNION SELECT "VersaoSessao" FROM public."ClienteConta"''')}
    version=secrets.randbelow(2**30)+1
    while version in previous_versions:version=secrets.randbelow(2**30)+1
    password=os.environ.get('SEED_PASSWORD') or 'Er'+secrets.token_hex(4)+'!'
    auth.validate_password(password)
    accounts=rows['GerenteAssistencia']+rows['ClienteConta']
    for index,row in enumerate(accounts):
        row.update(SenhaHash=auth.password_hash(password),VersaoSessao=version)
        if index%400==0:print(f'Credenciais preparadas: {index}/{len(accounts)}',flush=True)
    administrators=[{**master,'VersaoSessao':version}]
    for name,email,active in [('Renata Costa Almeida','renata.almeida@administracao.ergon.example',True),
                              ('André Luiz Pereira','andre.pereira@administracao.ergon.example',False)]:
        administrators.append({'Nome':name,'Email':email,'Celular':'11986543321','SenhaHash':auth.password_hash(password),
                               'Master':False,'Tipo':'Comum','Ativo':active,'VersaoSessao':version})
    by_category={}
    for plan in plans:by_category.setdefault(plan['Categoria'],plan)
    if not {'Basico','Premium'}<=by_category.keys():raise ValueError('Os dois planos ativos são necessários')
    new_plans=[dict(by_category[category]) for category in ('Basico','Premium')]
    backup=backup_database(root)
    with transaction() as c:
        execute(c,"SET LOCAL lock_timeout='15s'")
        execute(c,"SET LOCAL statement_timeout='120s'")
        execute(c,'SELECT pg_advisory_xact_lock(79132001)')
        execute(c,'SELECT pg_advisory_xact_lock(79132002)')
        execute(c,'SELECT pg_advisory_xact_lock(2026120860)')
        # Mantém sequências monotônicas: nenhuma URL/sessão antiga pode atingir
        # registros novos por reutilização de IDs, inclusive requisições em voo.
        identity_tables=('Administrador','PlanoAssinatura',*(t for t in seed.TABLES if t not in seed.JOIN_TABLES))
        maxima={t:one(c,f'SELECT COALESCE(MAX("Id"),0) AS n FROM public."{t}"')['n'] for t in identity_tables}
        table_sql=','.join(f'public."{t}"' for t in RESET_TABLES)
        execute(c,f'TRUNCATE {table_sql} CONTINUE IDENTITY')
        print('Dados anteriores removidos dentro da transação; inserindo o novo lote.',flush=True)
        maps={}
        for table,records in [('Administrador',administrators),('PlanoAssinatura',new_plans),*((t,rows[t]) for t in seed.TABLES if t not in seed.JOIN_TABLES)]:
            qualified=f'public."{table}"'
            one(c,'''SELECT setval(pg_get_serial_sequence(%s,'Id'),
                GREATEST(COALESCE(pg_sequence_last_value(pg_get_serial_sequence(%s,'Id')::regclass),0),%s,1),TRUE) AS n''',
                (qualified,qualified,maxima[table]))
            allocated=all_rows(c,"SELECT nextval(pg_get_serial_sequence(%s,'Id')) AS id FROM generate_series(1,%s)",(qualified,len(records)))
            if table in ('Administrador','PlanoAssinatura'):
                for row,value in zip(records,allocated):row['Id']=value['id']
            else:maps[table]={row['Id']:value['id'] for row,value in zip(records,allocated)}
        seed.remap(rows,maps)
        for entry in meta['tenants']:entry['id']=maps['AssistenciaTecnica'][entry['id']]
        meta['special_tenants']=[maps['AssistenciaTecnica'][tid] for tid in meta['special_tenants']]
        meta['initial_stock']={maps['Peca'][key]:value for key,value in meta['initial_stock'].items()}
        plan_map={p['Categoria']:p for p in new_plans}
        for table in ('AssistenciaTecnica','CobrancaAssinatura'):
            for row in rows[table]:
                category=row['IdPlanoAssinatura'];row['IdPlanoAssinatura']=plan_map[category]['Id']
                if table=='CobrancaAssinatura' and row['Tipo']=='Mensalidade':row['Valor']=plan_map[category]['ValorMensal']
        charge_index={r['Id']:r for r in rows['CobrancaAssinatura']}
        for guard in meta['guards']:
            guard['IdAssistenciaTecnica']=maps['AssistenciaTecnica'][guard['IdAssistenciaTecnica']]
            guard['IdCobranca']=maps['CobrancaAssinatura'][guard['IdCobranca']]
            guard['DigestPayload']=charge_digest(charge_index[guard['IdCobranca']])
        # Todos os administradores precisam do mesmo conjunto de colunas no COPY.
        admin_columns=tuple(master)
        administrators=[{key:row[key] for key in admin_columns} for row in administrators]
        seed.copy_rows(c,'Administrador',administrators);seed.copy_rows(c,'PlanoAssinatura',new_plans)
        for table in seed.TABLES:
            seed.copy_rows(c,table,rows[table]);print(f'{table}: {len(rows[table])}',flush=True)
        seed.copy_rows(c,'CobrancaAvulsaCriacao',meta['guards'])
        seed.compare_existing(seed.load_existing(c),rows)
        for table,expected in [('Administrador',len(administrators)),('PlanoAssinatura',2),*((t,len(rows[t])) for t in seed.TABLES)]:
            if one(c,f'SELECT COUNT(*) AS n FROM public."{table}"')['n']!=expected:raise ValueError(f'Contagem divergente em {table}')
        for table in ('ConviteCadastro','RecuperacaoSenha','TokenAssistencia','PeriodoCobrancaExcluido','CobrancaAssistenciaExcluida'):
            if one(c,f'SELECT COUNT(*) AS n FROM public."{table}"')['n']:raise ValueError(f'Dados antigos em {table}')
        validate(rows,meta)
        access={'senha':password,'dados_ficticios':True,'data_referencia':meta['as_of'],'assistencias':meta['tenants'],
                'cliente_compartilhado':meta['shared_client'],
                'usuarios':[{'assistenciaId':r['IdAssistenciaTecnica'],'nome':r['Nome'],'email':r['Email'],
                             'tipo':r['Tipo'],'ativo':r['Ativo']} for r in rows['GerenteAssistencia']],
                'clientes':[{'email':r['Email'],'vinculos':[{'assistenciaId':v['IdAssistenciaTecnica'],
                    'nome':v['Nome'],'ativo':v['Ativo']} for v in rows['ClienteAssistencia'] if v['IdConta']==r['Id']]}
                    for r in rows['ClienteConta']],
                'administradores':[{'nome':r['Nome'],'email':r['Email'],'tipo':r['Tipo'],'ativo':r['Ativo'],
                                   'senha_anterior_mantida':r['Master']} for r in administrators]}
        credentials_path.parent.mkdir(parents=True,exist_ok=True)
        credentials_path.write_text(json.dumps(access,ensure_ascii=False,indent=2),encoding='utf-8')
    report.update(estado='recriado e conferido',administradores=3,planos=2,sessoes_anteriores_invalidadas=True,
                  backup_privado_concluido=True,ids_anteriores_nao_reutilizados=True)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--confirm',choices=['RESET_ERGON'])
    parser.add_argument('--env-file',type=Path)
    parser.add_argument('--as-of',type=date.fromisoformat,default=AS_OF)
    parser.add_argument('--report',type=Path)
    root=Path(__file__).resolve().parents[1]
    parser.add_argument('--credentials',type=Path,default=root/'temp/private-deploy/populacao-acessos.json')
    args=parser.parse_args()
    rows,meta=build(args.as_of);report=validate(rows,meta)
    report['estado']='simulação validada, sem conexão com o banco'
    if args.apply:
        if args.confirm!='RESET_ERGON':parser.error('--apply exige --confirm RESET_ERGON')
        seed.load_env(args.env_file)
        report=apply(rows,meta,args.credentials,root)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
