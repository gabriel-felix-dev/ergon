"""Operação das assistências. Toda consulta aplica o tenant validado na sessão."""
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
import re

import auth
from db import all_rows, execute, one, transaction
from services import RuleError, amount, charge_with_due_date, email_value, positive_id, required
import tenant_auth

OS_STATUS = ('Em aberto', 'Em andamento', 'Aguardando peças', 'Concluída', 'Cancelada', 'Paga')
CLOSED = ('Concluída', 'Cancelada', 'Paga')
REQUEST_STATUS = ('Em aberto', 'Em andamento', 'Concluída', 'Cancelada')
RESOURCES = {
    'clientes': ('ClienteAssistencia', ('Nome', 'Celular')),
    'dispositivos': ('Dispositivo', ('IdCliente', 'Marca', 'Modelo', 'Tipo')),
    'usuarios': ('GerenteAssistencia', ('Nome', 'Email', 'Celular', 'Tipo', 'Cpf')),
    'pecas': ('Peca', ('Nome', 'Marca', 'Modelo', 'Quantidade', 'ValorUnitario', 'IdFornecedor')),
    'servicos': ('Servico', ('Nome','Descricao','ValorUnitario')),
    'fornecedores': ('Fornecedor', ('Nome', 'Email', 'Telefone')),
    'receitas': ('Lancamento', ('Nome', 'Descricao', 'Valor', 'Data')),
    'despesas': ('Lancamento', ('Nome', 'Descricao', 'Valor', 'Data')),
    'os': ('OrdemServico', ('IdCliente', 'IdDispositivo', 'IdResponsavel', 'Diagnostico', 'ValorMaoObra', 'ValorPeca', 'ValorServico', 'DataRecebimento', 'DataPrevista', 'IdPeca', 'Status')),
    'solicitacoes': ('Solicitacao', ('Assunto', 'Descricao', 'DescricaoPeca', 'IdDestinatario', 'Status')),
}


def manager(user):
    if user['tipo'] != 'Gerente':
        raise RuleError('Ação restrita a Gerente', 403)


def premium(user):
    if user['categoria'] != 'Premium':
        raise RuleError('Recurso disponível somente no plano Premium', 403)


def authorize(user, resource, write=False):
    if resource not in RESOURCES:
        raise RuleError('Recurso não encontrado', 404)
    role = user['tipo']
    if role == 'Cliente' and resource not in ('os', 'dispositivos'):
        raise RuleError('Acesso não permitido', 403)
    if role == 'Cliente' and write and resource == 'os':
        raise RuleError('Clientes podem apenas consultar ordens de serviço', 403)
    if resource == 'servicos' and write:
        manager(user)
    if resource in ('usuarios', 'clientes', 'fornecedores', 'receitas', 'despesas'):
        manager(user)
    if resource in ('fornecedores', 'receitas', 'despesas'):
        premium(user)


def scope(user, resource):
    clauses = ['r."IdAssistenciaTecnica" = %s']
    args = [user['assistenciaId']]
    if resource == 'usuarios':
        clauses.append('r."Id" <> %s'); args.append(user['id'])
    if resource in ('os', 'dispositivos') and user['tipo'] == 'Cliente':
        clauses.append('r."IdCliente" IN (SELECT "Id" FROM public."ClienteAssistencia" WHERE "IdConta"=%s AND "IdAssistenciaTecnica"=%s AND "Ativo")')
        args.extend([user['id'], user['assistenciaId']])
    if resource == 'os' and user['tipo'] == 'Tecnico':
        clauses.append('r."IdResponsavel"=%s'); args.append(user['id'])
    if resource == 'solicitacoes' and user['tipo'] == 'Tecnico':
        clauses.append('(r."IdAutor"=%s OR r."IdDestinatario"=%s)'); args.extend([user['id'], user['id']])
    if resource in ('receitas', 'despesas'):
        clauses.append('r."Tipo"=%s'); args.append('Receita' if resource == 'receitas' else 'Despesa')
    return ' AND '.join(clauses), args


def record(c, user, resource, record_id, lock=False):
    table = RESOURCES[resource][0]
    where, args = scope(user, resource)
    row = one(c, f'''SELECT r.* FROM public."{table}" r WHERE {where} AND r."Id"=%s''' + (' FOR UPDATE' if lock else ''), (*args, record_id))
    if not row:
        raise RuleError('Registro não encontrado', 404)
    return row


def lock_tenant(c, user):
    # Operações de tenants coexistem; mudanças globais de plano aguardam sua conclusão.
    execute(c, 'SELECT pg_advisory_xact_lock_shared(79132001)')
    if not one(c, '''SELECT "Id" FROM public."AssistenciaTecnica" WHERE "Id"=%s AND "Ativo" FOR UPDATE''', (user['assistenciaId'],)):
        raise RuleError('Assistência inativa', 403)
    plan = one(c, '''SELECT p."Categoria" FROM public."PlanoAssinatura" p JOIN public."AssistenciaTecnica" a
        ON a."IdPlanoAssinatura"=p."Id" WHERE a."Id"=%s''', (user['assistenciaId'],))
    user['categoria'] = plan['Categoria']


def reference(c, user, table, value):
    record_id = positive_id(value)
    if not one(c, f'''SELECT "Id" FROM public."{table}" WHERE "Id"=%s AND "IdAssistenciaTecnica"=%s AND "Ativo"''', (record_id, user['assistenciaId'])):
        raise RuleError('Relacionamento inválido ou inativo')
    return record_id


def validate_date(value):
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        raise RuleError('Data inválida') from None


def cpf(value, label='CPF'):
    if not value or not value.strip():
        raise RuleError(f'Informe o {label}')
    value = re.sub(r'\D', '', value or '')
    if len(value) != 11 or len(set(value)) == 1:
        raise RuleError(f'{label} inválido')
    for length in (9, 10):
        digit = (sum(int(value[i]) * (length + 1 - i) for i in range(length)) * 10 % 11) % 10
        if digit != int(value[length]):
            raise RuleError(f'{label} inválido')
    return value


def employee_limit(c, user, role, exclude=None):
    if role not in ('Gerente', 'Tecnico'):
        raise RuleError('Tipo de funcionário inválido')
    if user['categoria'] == 'Premium':
        return
    count = one(c, '''SELECT COUNT(*) AS n FROM public."GerenteAssistencia" WHERE "IdAssistenciaTecnica"=%s
        AND "Ativo" AND "Tipo"=%s AND (%s::integer IS NULL OR "Id"<>%s)''', (user['assistenciaId'], role, exclude, exclude))['n']
    if count >= (1 if role == 'Gerente' else 5):
        raise RuleError('Plano Básico permite 1 gerente e 5 técnicos ativos', 409)


def protect_employee(c, user, row, removing=False, new_role=None):
    tenant = user['assistenciaId']
    if row['Tipo'] == 'Gerente' and (removing or new_role != 'Gerente') and row['Ativo']:
        other = one(c, '''SELECT COUNT(*) AS n FROM public."GerenteAssistencia" WHERE "IdAssistenciaTecnica"=%s
            AND "Tipo"='Gerente' AND "Ativo" AND "Id"<>%s''', (tenant, row['Id']))['n']
        if other == 0:
            raise RuleError('A assistência deve manter pelo menos um gerente ativo', 409)
    if removing:
        pending = one(c, '''SELECT "Id" FROM public."Solicitacao" WHERE "IdAssistenciaTecnica"=%s AND "Ativo"
            AND ("IdAutor"=%s OR "IdDestinatario"=%s) AND "Status" NOT IN ('Concluída','Cancelada') LIMIT 1''', (tenant, row['Id'], row['Id']))
        if pending:
            raise RuleError('Há solicitações pendentes deste usuário', 409)
        if row['Tipo'] == 'Tecnico' and one(c, '''SELECT "Id" FROM public."OrdemServico" WHERE "IdAssistenciaTecnica"=%s
            AND "IdResponsavel"=%s AND "Ativo" AND "Status" NOT IN ('Concluída','Cancelada','Paga') LIMIT 1''', (tenant, row['Id'])):
            raise RuleError('Há ordens de serviço pendentes deste técnico', 409)


def clean(row):
    return {k: v for k, v in row.items() if k not in ('SenhaHash', 'VersaoSessao')}


def period_bounds(filters):
    now = datetime.now(ZoneInfo('America/Sao_Paulo'))
    try:
        month, year = int(filters.get('mes', now.month)), int(filters.get('ano', now.year))
        start = date(year, month, 1)
        return start, date(year + (month == 12), month % 12 + 1, 1)
    except (ValueError, TypeError):
        raise RuleError('Período inválido') from None


def listing(user, resource, filters):
    authorize(user, resource)
    table = RESOURCES[resource][0]
    where, args = scope(user, resource)
    active = filters.get('ativo', 'ativos')
    if active not in ('ativos', 'inativos', 'todos'):
        raise RuleError('Filtro de situação inválido')
    if active != 'todos':
        where += ' AND r."Ativo"=%s'; args.append(active == 'ativos')
    status = filters.get('status', 'todos')
    if resource in ('os', 'solicitacoes'):
        if status == 'abertas':
            where += ' AND r."Status" NOT IN (\'Concluída\',\'Cancelada\',\'Paga\')'
        elif status != 'todos':
            if status not in (OS_STATUS if resource == 'os' else REQUEST_STATUS):
                raise RuleError('Status inválido')
            where += ' AND r."Status"=%s'; args.append(status)
    if resource == 'os' and filters.get('responsavel'):
        where += ' AND r."IdResponsavel"=%s'; args.append(positive_id(filters['responsavel']))
    if resource == 'solicitacoes' and filters.get('usuario'):
        where += ' AND (r."IdAutor"=%s OR r."IdDestinatario"=%s)'
        args.extend([positive_id(filters['usuario'])] * 2)
    if resource == 'usuarios' and filters.get('tipo', 'todos') != 'todos':
        where += ' AND r."Tipo"=%s'; args.append(filters['tipo'])
    if resource == 'dispositivos' and filters.get('cliente'):
        where += ' AND r."IdCliente"=%s'; args.append(positive_id(filters['cliente']))
    if resource in ('receitas', 'despesas'):
        start, end = period_bounds(filters)
        where += ' AND r."Data">=%s AND r."Data"<%s'; args.extend([start, end])
    join, projection = '', 'r.*'
    if resource == 'clientes':
        join = ' JOIN public."ClienteConta" a ON a."Id"=r."IdConta"'
        projection += ', a."Email"'
        projection += ''', (SELECT COUNT(*) FROM public."OrdemServico" o
            WHERE r."Ativo" AND o."IdAssistenciaTecnica"=r."IdAssistenciaTecnica"
                AND o."IdCliente"=r."Id" AND o."Ativo" AND o."Status"='Concluída'
                AND NOT EXISTS (SELECT 1 FROM public."PagamentoOS" p
                    WHERE p."IdAssistenciaTecnica"=o."IdAssistenciaTecnica" AND p."IdOrdemServico"=o."Id")) AS "OsAguardandoPagamento"'''
    elif resource == 'solicitacoes':
        join = ''' LEFT JOIN LATERAL (SELECT response."IdAutor" FROM public."RespostaSolicitacao" response
            WHERE response."IdAssistenciaTecnica"=r."IdAssistenciaTecnica" AND response."IdSolicitacao"=r."Id"
            ORDER BY response."Id" DESC LIMIT 1) last ON TRUE'''
        projection += ', last."IdAutor" AS "_UltimoAutor"'
    search = str(filters.get('busca', '')).strip()[:255]
    if search:
        # Parâmetros literais: %, _ e barras não ampliam a pesquisa.
        term = '%' + search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        searchable = ['Id', *RESOURCES[resource][1]]
        expressions = [f'CAST(r."{field}" AS TEXT) ILIKE %s' for field in searchable]
        if resource == 'clientes':
            expressions.append('a."Email" ILIKE %s')
        where += ' AND (' + ' OR '.join(expressions) + ')'
        args.extend([term] * len(expressions))
    paginated = 'pagina' in filters
    page, limit = 1, 50
    if paginated:
        page = positive_id(filters.get('pagina'), 'Página')
        limit = positive_id(filters.get('limite', 50), 'Limite')
        if limit > 100:
            raise RuleError('Limite máximo de 100 registros por página')
        projection += ', COUNT(*) OVER() AS "_Total"'
    query = f'SELECT {projection} FROM public."{table}" r{join} WHERE {where} ORDER BY r."Id" DESC'
    query_args = list(args)
    if paginated:
        query += ' LIMIT %s OFFSET %s'
        query_args.extend([limit, (page - 1) * limit])
    with transaction(read_only=True) as c:
        rows = all_rows(c, query, query_args)
        def serialize(row):
            result = clean({k:v for k,v in row.items() if k not in ('_Total','_UltimoAutor')})
            if resource == 'solicitacoes':
                pending = row['Ativo'] and row['Status'] not in ('Concluída','Cancelada')
                last_author = row['_UltimoAutor']
                result['Nova'] = pending and last_author is None and row['IdAutor'] != user['id']
                result['Atualizada'] = pending and last_author is not None and last_author != user['id'] and (
                    row['IdAutor'] == user['id'] or row['IdDestinatario'] == user['id'] or
                    (user['tipo'] == 'Gerente' and row['IdDestinatario'] is None))
            return result
        if paginated:
            total = rows[0]['_Total'] if rows else one(c, f'SELECT COUNT(*) AS n FROM public."{table}" r{join} WHERE {where}', args)['n']
            return {'itens': [serialize(row) for row in rows],
                    'total': total, 'pagina': page, 'limite': limit}
        return [serialize(r) for r in rows]


def detail(user, resource, record_id):
    authorize(user, resource)
    with transaction(read_only=True) as c:
        row = record(c, user, resource, record_id)
        if resource == 'clientes':
            row['Email'] = one(c, '''SELECT "Email" FROM public."ClienteConta" WHERE "Id"=%s''', (row['IdConta'],))['Email']
        if resource == 'solicitacoes':
            row['Respostas'] = all_rows(c, '''SELECT r."Id", r."IdAutor", u."Nome" AS "Autor", r."Mensagem", r."CriadoEm"
                FROM public."RespostaSolicitacao" r JOIN public."GerenteAssistencia" u ON u."Id"=r."IdAutor"
                WHERE r."IdAssistenciaTecnica"=%s AND r."IdSolicitacao"=%s ORDER BY r."Id"''', (user['assistenciaId'], record_id))
        if resource == 'os':
            row['Pecas'] = order_pieces(c, user, record_id)
            row['Servicos'] = order_services(c,user,record_id)
            row['Cliente'] = clean(one(c, '''SELECT "Nome", "Celular" FROM public."ClienteAssistencia" WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (user['assistenciaId'], row['IdCliente'])))
            row['Dispositivo'] = one(c, '''SELECT "Marca", "Modelo", "Tipo" FROM public."Dispositivo" WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (user['assistenciaId'], row['IdDispositivo']))
            row['Pagamento'] = one(c, '''SELECT "Data", "Forma", "Valor" FROM public."PagamentoOS" WHERE "IdAssistenciaTecnica"=%s AND "IdOrdemServico"=%s''', (user['assistenciaId'], record_id))
        return clean(row)


def values(c, user, resource, data, old=None):
    fields = RESOURCES[resource][1]
    out = {}
    optional = ('Descricao', 'DescricaoPeca', 'Cpf')
    for field in fields:
        value = data.get(field, old.get(field) if old else None)
        if field in ('IdPeca', 'IdFornecedor', 'IdDestinatario') and not value:
            out[field] = None
        elif field.startswith('Id'):
            out[field] = positive_id(value, field)
        elif resource == 'pecas' and field == 'ValorUnitario' and old and value is None:
            out[field] = None
        elif field in ('Valor', 'ValorMaoObra', 'ValorPeca', 'ValorServico', 'ValorUnitario'):
            out[field] = amount(0 if value in (None, '') else value) if resource == 'os' else amount(value)
        elif field in ('Data', 'DataRecebimento', 'DataPrevista'):
            out[field] = validate_date(value)
        elif field == 'Quantidade':
            if isinstance(value, bool) or not re.fullmatch(r'\d+', str(value)):
                raise RuleError('Quantidade deve ser um inteiro não negativo')
            out[field] = int(value)
        elif field in optional and (field != 'Descricao' or resource in ('receitas','despesas','servicos')):
            out[field] = str(value or '').strip()[:4000]
        elif field == 'Status':
            out[field] = 'Em aberto' if resource == 'solicitacoes' and not old else value or 'Em aberto'
        else:
            out[field] = required({field: value}, field, 4000 if field in ('Diagnostico', 'Descricao') else 255)
    if 'Email' in out:
        out['Email'] = email_value({'email': out['Email']})
    if resource == 'usuarios':
        employee_limit(c, user, out['Tipo'], old['Id'])
        protect_employee(c, user, old, new_role=out['Tipo'])
        if out['Tipo'] == 'Gerente':
            out['Cpf'] = cpf(out['Cpf'])
    if resource == 'pecas' and out['IdFornecedor']:
        premium(user)
        reference(c, user, 'Fornecedor', out['IdFornecedor'])
    if resource == 'dispositivos':
        reference(c, user, 'ClienteAssistencia', out['IdCliente'])
        if user['tipo'] == 'Cliente':
            own = one(c, '''SELECT "Id" FROM public."ClienteAssistencia" WHERE "IdAssistenciaTecnica"=%s AND "IdConta"=%s AND "Ativo"''', (user['assistenciaId'], user['id']))
            if not own or own['Id'] != out['IdCliente']:
                raise RuleError('Cliente inválido', 403)
        if old and old['IdCliente'] != out['IdCliente']:
            raise RuleError('Não é possível transferir um dispositivo entre clientes')
    if resource == 'solicitacoes':
        if out['Status'] not in REQUEST_STATUS:
            raise RuleError('Status inválido')
        if out['IdDestinatario']:
            reference(c, user, 'GerenteAssistencia', out['IdDestinatario'])
        if user['tipo'] == 'Tecnico' and out['IdDestinatario']:
            raise RuleError('Técnicos enviam solicitações aos gerentes')
        if old and user['tipo'] == 'Tecnico' and old['IdAutor'] != user['id']:
            raise RuleError('Responda à solicitação recebida para interagir', 403)
    if resource == 'os':
        if out['Status'] not in OS_STATUS or (out['Status'] == 'Paga' and (not old or old['Status'] != 'Paga')):
            raise RuleError('Use a opção de pagamento para marcar a OS como paga')
        if old and old['Status'] == 'Paga':
            manager(user)
            if out['Status'] != 'Paga':
                raise RuleError('O status de uma OS paga deve permanecer Paga', 409)
        reference(c, user, 'ClienteAssistencia', out['IdCliente'])
        reference(c, user, 'Dispositivo', out['IdDispositivo'])
        if not one(c, '''SELECT "Id" FROM public."Dispositivo" WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s AND "IdCliente"=%s''', (user['assistenciaId'], out['IdDispositivo'], out['IdCliente'])):
            raise RuleError('O dispositivo deve pertencer ao cliente selecionado')
        reference(c, user, 'GerenteAssistencia', out['IdResponsavel'])
        if user['tipo'] == 'Tecnico' and out['IdResponsavel'] != user['id']:
            raise RuleError('Técnicos só podem assumir suas próprias OSs', 403)
        if out['DataPrevista'] < out['DataRecebimento']:
            raise RuleError('Previsão deve ser posterior ou igual ao recebimento')
        if old and old['Status'] == 'Paga':
            out['DataConclusao'] = old.get('DataConclusao')
            if 'DataConclusao' in data:
                out['DataConclusao'] = validate_date(data['DataConclusao']) if data['DataConclusao'] else None
                if out['DataConclusao'] and out['DataConclusao'] < out['DataRecebimento']:
                    raise RuleError('Conclusão deve ser posterior ou igual ao recebimento')
        else:
            out['DataConclusao'] = (old.get('DataConclusao') if old and old['Status'] == 'Concluída'
                                   else datetime.now(ZoneInfo('America/Sao_Paulo')).date()) if out['Status'] == 'Concluída' else None
    return out


def order_pieces(c, user, order_id):
    return all_rows(c, '''SELECT i."IdPeca", i."Quantidade", i."ValorUnitario",
        i."Quantidade" * i."ValorUnitario" AS "Subtotal", p."Nome" FROM public."OrdemServicoPeca" i
        JOIN public."Peca" p ON p."IdAssistenciaTecnica"=i."IdAssistenciaTecnica" AND p."Id"=i."IdPeca"
        WHERE i."IdAssistenciaTecnica"=%s AND i."IdOrdemServico"=%s ORDER BY i."IdPeca"''', (user['assistenciaId'], order_id))


def order_total(row):
    return sum((Decimal(str(row.get(key) or 0)) for key in ('ValorPeca','ValorServico','ValorMaoObra')),Decimal('0'))


def order_services(c,user,order_id):
    return all_rows(c, '''SELECT i."IdServico",i."ValorUnitario",s."Nome",s."Descricao"
        FROM public."OrdemServicoServico" i JOIN public."Servico" s
            ON s."IdAssistenciaTecnica"=i."IdAssistenciaTecnica" AND s."Id"=i."IdServico"
        WHERE i."IdAssistenciaTecnica"=%s AND i."IdOrdemServico"=%s ORDER BY i."IdServico"''',(user['assistenciaId'],order_id))


def normalize_services(c,user,data,previous):
    items=data.get('Servicos',previous)
    if not isinstance(items,list) or len(items)>100:
        raise RuleError('Informe uma lista de até 100 serviços')
    historical={item['IdServico']:item['ValorUnitario'] for item in previous}
    result={}
    for item in items:
        if not isinstance(item,dict):
            raise RuleError('Serviço inválido')
        service_id=positive_id(item.get('IdServico'),'Serviço')
        if service_id in result:
            raise RuleError('Serviço duplicado na OS')
        if service_id in historical:
            result[service_id]=historical[service_id]
        else:
            service=one(c,'''SELECT "ValorUnitario" FROM public."Servico"
                WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s AND "Ativo"''',(user['assistenciaId'],service_id))
            if not service:
                raise RuleError('Serviço inválido ou inativo')
            result[service_id]=service['ValorUnitario']
    return result


def normalize_pieces(c, user, data, previous):
    # Aceita o campo legado para clientes antigos durante a atualização do frontend.
    previous_by_id = {item['IdPeca']:item for item in previous}
    if 'Pecas' in data:
        items = data['Pecas']
    elif 'IdPeca' in data:
        items = []
        if data['IdPeca']:
            piece_id = positive_id(data['IdPeca'], 'Peça')
            items = [{'IdPeca':piece_id, 'Quantidade':1}]
    else:
        items = previous
    if not isinstance(items, list) or len(items) > 100:
        raise RuleError('Informe uma lista de até 100 peças')
    result, prices = {}, {}
    for item in items:
        if not isinstance(item, dict):
            raise RuleError('Peça inválida')
        piece_id = positive_id(item.get('IdPeca'), 'Peça')
        quantity = positive_id(item.get('Quantidade'), 'Quantidade')
        if quantity > 2147483647 or piece_id in result:
            raise RuleError('Quantidade inválida ou peça duplicada')
        result[piece_id] = quantity
    unchanged_items = result == {item['IdPeca']:item['Quantidade'] for item in previous}
    for piece_id in result:
        previous_item = previous_by_id.get(piece_id)
        if previous_item and (previous_item['ValorUnitario'] is not None or unchanged_items):
            prices[piece_id] = previous_item['ValorUnitario']
        else:
            piece = one(c, '''SELECT "ValorUnitario" FROM public."Peca"
                WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s AND "Ativo"''', (user['assistenciaId'], piece_id))
            if not piece:
                raise RuleError('Relacionamento inválido ou inativo')
            if piece['ValorUnitario'] is None:
                raise RuleError('Defina o preço unitário no cadastro da peça antes de usá-la na OS')
            prices[piece_id] = piece['ValorUnitario']
    return result, prices


def reserve_pieces(c, user, before, after):
    for piece_id in sorted(before.keys() | after.keys()):
        delta = after.get(piece_id, 0) - before.get(piece_id, 0)
        if not delta:
            continue
        piece = one(c, '''SELECT "Quantidade", "Ativo" FROM public."Peca"
            WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s FOR UPDATE''', (user['assistenciaId'], piece_id))
        if not piece or delta > 0 and (not piece['Ativo'] or piece['Quantidade'] < delta):
            raise RuleError('Peça indisponível em estoque', 409)
        execute(c, '''UPDATE public."Peca" SET "Quantidade"="Quantidade"-%s
            WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (delta, user['assistenciaId'], piece_id))


def create_client(c, user, data, send_link):
    email = email_value(data)
    if email != email_value(data, 'confirmacaoEmail'):
        raise RuleError('Os emails do cliente não conferem')
    account = one(c, '''INSERT INTO public."ClienteConta" ("Email") VALUES (%s)
        ON CONFLICT (LOWER("Email")) DO UPDATE SET "Email"=EXCLUDED."Email" RETURNING "Id", "SenhaHash"''', (email,))
    existing = one(c, '''SELECT "Id" FROM public."ClienteAssistencia" WHERE "IdAssistenciaTecnica"=%s AND "IdConta"=%s''', (user['assistenciaId'], account['Id']))
    if existing:
        raise RuleError('Cliente já cadastrado nesta assistência. Selecione o cadastro existente.', 409)
    row = one(c, '''INSERT INTO public."ClienteAssistencia" ("IdAssistenciaTecnica","IdConta","Nome","Celular")
        VALUES (%s,%s,%s,%s) RETURNING *''', (user['assistenciaId'], account['Id'], required(data, 'nome', 150), required(data, 'celular', 30)))
    if not account['SenhaHash']:
        tenant_auth.issue_token(c, email, 'Cliente', 'PrimeiraSenha', send_link, user['assistenciaId'], account['Id'])
    return row


def save(user, resource, data, record_id=None, send_link=None, send_message=None):
    authorize(user, resource, write=True)
    table = RESOURCES[resource][0]
    pending_links = []
    queue_link = lambda *args: pending_links.append(args)
    with transaction() as c:
        lock_tenant(c, user)
        authorize(user, resource, write=True)
        old = record(c, user, resource, record_id, lock=True) if record_id else None
        if old and not old['Ativo']:
            raise RuleError('Registro inativo não pode ser alterado', 409)
        payment = None
        if resource == 'os' and old and old['Status'] == 'Paga':
            manager(user)
            payment = one(c, '''SELECT * FROM public."PagamentoOS"
                WHERE "IdAssistenciaTecnica"=%s AND "IdOrdemServico"=%s FOR UPDATE''', (user['assistenciaId'],record_id))
            if not payment:
                raise RuleError('Pagamento registrado não encontrado para conferir o valor da OS',409)
            if 'Pagamento' in data:
                sent = data['Pagamento']
                if not isinstance(sent,dict) or ('Valor' in sent and amount(sent['Valor']) != payment['Valor']):
                    raise RuleError('O valor pago não pode ser alterado',409)
        if resource == 'usuarios' and not old:
            raise RuleError('Use um convite para cadastrar funcionários')
        if resource == 'pecas' and not old:
            manager(user)
        if resource in ('receitas', 'despesas') and old and old['IdOrdemServico']:
            raise RuleError('Receitas de OS são preservadas junto ao pagamento', 409)
        if resource == 'clientes' and not old:
            result = clean(create_client(c, user, data, queue_link))
            for args in pending_links:
                send_link(*args)
            return result
        if resource == 'os' and not old:
            data = dict(data)
            if not data.get('IdCliente'):
                client = create_client(c, user, data.get('cliente', {}), queue_link)
                data['IdCliente'] = client['Id']
            if not data.get('IdDispositivo'):
                device = data.get('dispositivo', {})
                reference(c, user, 'ClienteAssistencia', data['IdCliente'])
                device_row = one(c, '''INSERT INTO public."Dispositivo" ("IdAssistenciaTecnica","IdCliente","Marca","Modelo","Tipo")
                    VALUES (%s,%s,%s,%s,%s) RETURNING "Id"''', (user['assistenciaId'], data['IdCliente'], required(device, 'marca'), required(device, 'modelo'), required(device, 'tipo')))
                data['IdDispositivo'] = device_row['Id']
            if user['tipo'] == 'Tecnico':
                data['IdResponsavel'] = user['id']
        if resource == 'os':
            previous_services=order_services(c,user,record_id) if old else []
            selected_services=normalize_services(c,user,data,previous_services)
            data={**data,'ValorServico':amount(sum(selected_services.values(),Decimal('0')))}
            previous = order_pieces(c, user, record_id) if old else []
            pieces, prices = normalize_pieces(c, user, data, previous)
            data = {**data, 'IdPeca':next(iter(pieces), None)}
            if any(price is None for price in prices.values()):
                previous_quantities = {p['IdPeca']:p['Quantidade'] for p in previous}
                previous_prices = {p['IdPeca']:p['ValorUnitario'] for p in previous}
                if pieces != previous_quantities or prices != previous_prices or amount(data.get('ValorPeca', old['ValorPeca'])) != old['ValorPeca']:
                    raise RuleError('Defina os preços no cadastro das peças antes de alterar os itens da OS')
                data['ValorPeca'] = old['ValorPeca']
            elif pieces or previous:
                # O total enviado pelo navegador não define o valor cobrado.
                data['ValorPeca'] = amount(sum((pieces[piece_id] * price for piece_id, price in prices.items()), Decimal('0')))
        out = values(c, user, resource, data, old)
        if resource == 'os':
            total=amount(order_total(out))
            if payment and total != payment['Valor']:
                raise RuleError(f'O total de peças, serviços e mão de obra deve ser igual ao valor já pago (R$ {payment["Valor"]:.2f})',409)
            historical_value = old and not previous and out['ValorPeca'] == old['ValorPeca']
            if not pieces and out['ValorPeca'] > 0 and not historical_value:
                raise RuleError('Selecione uma peça antes de informar o valor das peças')
            previous_ids = {p['IdPeca'] for p in previous}
            for piece_id in pieces.keys() - previous_ids:
                reference(c, user, 'Peca', piece_id)
            before = {p['IdPeca']:p['Quantidade'] for p in previous} if old and old['Status'] != 'Cancelada' else {}
            reserve_pieces(c, user, before, pieces if out['Status'] != 'Cancelada' else {})
        if resource == 'clientes' and old and data.get('Email'):
            initiate_email_change(c, user, old, data['Email'], send_link)
        if old:
            assignments = ', '.join(f'"{k}"=%s' for k in out)
            row = one(c, f'''UPDATE public."{table}" SET {assignments} WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s RETURNING *''', (*out.values(), user['assistenciaId'], record_id))
            if resource == 'usuarios' and (old['Email'] != row['Email'] or old['Tipo'] != row['Tipo']):
                execute(c, '''UPDATE public."GerenteAssistencia" SET "VersaoSessao"="VersaoSessao"+1 WHERE "Id"=%s AND "IdAssistenciaTecnica"=%s''', (record_id, user['assistenciaId']))
        else:
            out['IdAssistenciaTecnica'] = user['assistenciaId']
            if resource in ('receitas', 'despesas'):
                out['Tipo'] = 'Receita' if resource == 'receitas' else 'Despesa'
            if resource == 'solicitacoes':
                out['IdAutor'] = user['id']
            fields = ','.join(f'"{k}"' for k in out)
            placeholders = ','.join('%s' for _ in out)
            row = one(c, f'''INSERT INTO public."{table}" ({fields}) VALUES ({placeholders}) RETURNING *''', tuple(out.values()))
        if resource == 'os':
            execute(c, '''DELETE FROM public."OrdemServicoPeca" WHERE "IdAssistenciaTecnica"=%s AND "IdOrdemServico"=%s''', (user['assistenciaId'], row['Id']))
            for piece_id, quantity in pieces.items():
                execute(c, '''INSERT INTO public."OrdemServicoPeca" ("IdAssistenciaTecnica","IdOrdemServico","IdPeca","Quantidade","ValorUnitario")
                    VALUES (%s,%s,%s,%s,%s)''', (user['assistenciaId'], row['Id'], piece_id, quantity, prices[piece_id]))
            row['Pecas'] = order_pieces(c, user, row['Id'])
            execute(c,'''DELETE FROM public."OrdemServicoServico" WHERE "IdAssistenciaTecnica"=%s AND "IdOrdemServico"=%s''',(user['assistenciaId'],row['Id']))
            for service_id,price in selected_services.items():
                execute(c,'''INSERT INTO public."OrdemServicoServico" ("IdAssistenciaTecnica","IdOrdemServico","IdServico","ValorUnitario")
                    VALUES (%s,%s,%s,%s)''',(user['assistenciaId'],row['Id'],service_id,price))
            row['Servicos']=order_services(c,user,row['Id'])
        if resource == 'os' and old and old['Status'] != row['Status']:
            email = one(c, '''SELECT a."Email" FROM public."ClienteConta" a JOIN public."ClienteAssistencia" v ON v."IdConta"=a."Id"
                WHERE v."IdAssistenciaTecnica"=%s AND v."Id"=%s''', (user['assistenciaId'], row['IdCliente']))['Email']
            status_label = 'Concluída - aguardando pagamento' if row['Status'] == 'Concluída' else row['Status']
            send_message(email, 'Atualização da ordem de serviço — Ergon', f'OS #{row["Id"]}: status atualizado para {status_label}. Acesse a área do cliente para acompanhar.')
        # O link só é enviado depois de cliente, dispositivo e OS terem sido validados e inseridos.
        for args in pending_links:
            send_link(*args)
        return clean(row)


def deactivate(user, resource, record_id):
    authorize(user, resource, write=True)
    if resource == 'pecas':
        manager(user)
    with transaction() as c:
        lock_tenant(c, user)
        authorize(user, resource, write=True)
        row = record(c, user, resource, record_id, lock=True)
        if resource == 'usuarios':
            protect_employee(c, user, row, removing=True)
        if resource == 'os' and row['Status'] not in CLOSED:
            raise RuleError('Conclua ou cancele a OS antes de desativar', 409)
        if resource == 'solicitacoes' and row['Status'] not in ('Concluída', 'Cancelada'):
            raise RuleError('Conclua ou cancele a solicitação antes de desativar', 409)
        if resource == 'solicitacoes' and user['tipo'] == 'Tecnico' and row['IdAutor'] != user['id']:
            raise RuleError('Somente o autor pode desativar esta solicitação', 403)
        if resource in ('clientes', 'dispositivos'):
            column = 'IdCliente' if resource == 'clientes' else 'IdDispositivo'
            if one(c, f'''SELECT "Id" FROM public."OrdemServico" WHERE "IdAssistenciaTecnica"=%s AND "{column}"=%s
                AND "Ativo" AND "Status" NOT IN ('Concluída','Cancelada','Paga') LIMIT 1''', (user['assistenciaId'], record_id)):
                raise RuleError('Há OSs pendentes vinculadas ao registro', 409)
        if resource in ('receitas', 'despesas') and row['IdOrdemServico']:
            raise RuleError('Receita de pagamento de OS não pode ser desativada', 409)
        if resource == 'pecas' and one(c, '''SELECT o."Id" FROM public."OrdemServico" o
            JOIN public."OrdemServicoPeca" i ON i."IdAssistenciaTecnica"=o."IdAssistenciaTecnica" AND i."IdOrdemServico"=o."Id"
            WHERE o."IdAssistenciaTecnica"=%s AND i."IdPeca"=%s AND o."Ativo"
            AND o."Status" NOT IN ('Concluída','Cancelada','Paga') LIMIT 1''', (user['assistenciaId'], record_id)):
            raise RuleError('Peça vinculada a uma OS pendente', 409)
        if resource == 'servicos' and one(c,'''SELECT o."Id" FROM public."OrdemServico" o
            JOIN public."OrdemServicoServico" i ON i."IdAssistenciaTecnica"=o."IdAssistenciaTecnica" AND i."IdOrdemServico"=o."Id"
            WHERE o."IdAssistenciaTecnica"=%s AND i."IdServico"=%s AND o."Ativo"
                AND o."Status" NOT IN ('Concluída','Cancelada','Paga') LIMIT 1''',(user['assistenciaId'],record_id)):
            raise RuleError('Serviço vinculado a uma OS pendente',409)
        table = RESOURCES[resource][0]
        execute(c, f'''UPDATE public."{table}" SET "Ativo"=FALSE WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (user['assistenciaId'], record_id))
    return {'mensagem': 'Registro desativado'}


def pay(user, order_id, data, send_message):
    authorize(user, 'os', write=True)
    payment_date = validate_date(data.get('data'))
    form = required(data, 'forma')
    if form not in ('Pix', 'Dinheiro', 'Cartão de crédito', 'Cartão de débito', 'Transferência'):
        raise RuleError('Forma de pagamento inválida')
    with transaction() as c:
        lock_tenant(c, user)
        row = record(c, user, 'os', order_id, lock=True)
        if not row['Ativo'] or row['Status'] != 'Concluída':
            raise RuleError('Pagamento permitido somente para OS ativa e concluída', 409)
        if payment_date < row['DataRecebimento']:
            raise RuleError('Pagamento não pode ser anterior ao recebimento')
        total = amount(order_total(row))
        one(c, '''INSERT INTO public."PagamentoOS" ("IdAssistenciaTecnica","IdOrdemServico","Data","Forma","Valor")
            VALUES (%s,%s,%s,%s,%s) RETURNING "Id"''', (user['assistenciaId'], order_id, payment_date, form, total))
        execute(c, '''INSERT INTO public."Lancamento" ("IdAssistenciaTecnica","Tipo","Nome","Valor","Data","IdOrdemServico")
            VALUES (%s,'Receita',%s,%s,%s,%s)''', (user['assistenciaId'], f'Pagamento OS #{order_id}', total, payment_date, order_id))
        execute(c, '''UPDATE public."OrdemServico" SET "Status"='Paga' WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (user['assistenciaId'], order_id))
        email = one(c, '''SELECT a."Email" FROM public."ClienteConta" a JOIN public."ClienteAssistencia" v ON v."IdConta"=a."Id"
            WHERE v."IdAssistenciaTecnica"=%s AND v."Id"=%s''', (user['assistenciaId'], row['IdCliente']))['Email']
        send_message(email, 'Pagamento registrado — Ergon', f'OS #{order_id}: status atualizado para Paga.')
    return {'mensagem': 'Pagamento registrado e receita gerada'}


def payment_reminder(user, client_id, data=None, send_message=None):
    """Um email por cliente, com todas as OSs elegíveis confirmadas na prévia."""
    manager(user)
    with transaction(read_only=data is None) as c:
        if data is not None:
            lock_tenant(c, user)
        client = record(c, user, 'clientes', client_id, lock=data is not None)
        if not client['Ativo']:
            raise RuleError('Cliente inativo não pode receber lembrete', 409)
        orders = all_rows(c, '''SELECT o."Id", o."ValorMaoObra", o."ValorPeca", o."ValorServico", o."DataConclusao"
            FROM public."OrdemServico" o WHERE o."IdAssistenciaTecnica"=%s AND o."IdCliente"=%s
                AND o."Ativo" AND o."Status"='Concluída'
                AND NOT EXISTS (SELECT 1 FROM public."PagamentoOS" p
                    WHERE p."IdAssistenciaTecnica"=o."IdAssistenciaTecnica" AND p."IdOrdemServico"=o."Id")
            ORDER BY o."Id"''' + (' FOR UPDATE OF o' if data is not None else ''), (user['assistenciaId'], client_id))
        if not orders:
            raise RuleError('Cliente sem OS concluída aguardando pagamento', 409)
        email = one(c, '''SELECT "Email" FROM public."ClienteConta" WHERE "Id"=%s''', (client['IdConta'],))['Email']
        if data is None:
            return {'cliente': {'Nome': client['Nome'], 'Email': email}, 'ordens': orders}
        ids = data.get('osIds')
        if not isinstance(ids, list) or not ids:
            raise RuleError('Confirme as OSs do lembrete')
        ids = [positive_id(value) for value in ids]
        if sorted(ids) != [order['Id'] for order in orders]:
            raise RuleError('As OSs elegíveis mudaram. Reabra o lembrete para conferir antes de enviar.', 409)
        total = sum((order_total(order) for order in orders), Decimal('0'))
        currency = lambda value: f'R$ {value:,.2f}'.translate(str.maketrans(',.', '.,'))
        lines = '\n'.join(f'OS #{order["Id"]}: {currency(order_total(order))}' for order in orders)
        send_message(email, 'Lembrete de pagamento — Ergon',
                     f'Olá, {client["Nome"]}.\nAs ordens de serviço abaixo estão concluídas e aguardando pagamento:\n'
                     f'{lines}\nTotal: {currency(total)}.\nAcesse a área do cliente ou entre em contato com a assistência para quitar o pagamento.')
    return {'mensagem': 'Lembrete enviado por email', 'quantidade': len(orders)}


def request_revision(user):
    authorize(user,'solicitacoes')
    where,args=scope(user,'solicitacoes')
    with transaction(read_only=True) as c:
        # xmin muda em qualquer edição da linha; a revisão não expõe conteúdo.
        return one(c,f'''SELECT md5(COALESCE(string_agg(r."Id"::text||':'||r.xmin::text||':'||
                COALESCE(last.reply_id,0)::text,',' ORDER BY r."Id"),'')) AS versao
            FROM public."Solicitacao" r LEFT JOIN LATERAL (
                SELECT MAX(response."Id") AS reply_id FROM public."RespostaSolicitacao" response
                WHERE response."IdAssistenciaTecnica"=r."IdAssistenciaTecnica" AND response."IdSolicitacao"=r."Id"
            ) last ON TRUE WHERE {where}''',args)


def reply(user, request_id, data):
    authorize(user, 'solicitacoes', write=True)
    message = required(data, 'mensagem', 4000)
    with transaction() as c:
        lock_tenant(c, user)
        row = record(c, user, 'solicitacoes', request_id, lock=True)
        if not row['Ativo'] or row['Status'] in ('Concluída','Cancelada'):
            raise RuleError('Solicitação encerrada', 409)
        execute(c, '''INSERT INTO public."RespostaSolicitacao" ("IdAssistenciaTecnica","IdSolicitacao","IdAutor","Mensagem")
            VALUES (%s,%s,%s,%s)''', (user['assistenciaId'], request_id, user['id'], message))
    return {'mensagem': 'Resposta enviada'}


def invite(user, data, send_mail):
    manager(user)
    email, role = email_value(data), required(data, 'tipo')
    with transaction() as c:
        lock_tenant(c, user)
        employee_limit(c, user, role)
        if one(c, '''SELECT "Id" FROM public."GerenteAssistencia" WHERE "IdAssistenciaTecnica"=%s AND LOWER("Email")=%s''', (user['assistenciaId'], email)):
            raise RuleError('Email já cadastrado nesta assistência', 409)
        tenant_auth.issue_token(c, email, role, 'Convite', send_mail, user['assistenciaId'])
    return {'mensagem': 'Convite enviado'}


def accept_invite(token, data):
    email = email_value(data)
    if email != email_value(data, 'confirmacaoEmail') or data.get('senha') != data.get('confirmacaoSenha'):
        raise RuleError('Confirmações de email ou senha não conferem')
    digest = auth.password_hash(data.get('senha'))
    with transaction() as c:
        # Mesma ordem de bloqueio das demais mutações: assistência antes do token.
        preliminary = tenant_auth.token_info(c, token)
        if preliminary['Finalidade'] != 'Convite':
            raise RuleError('Convite inválido', 404)
        user = {'assistenciaId': preliminary['IdAssistenciaTecnica']}
        lock_tenant(c, user)
        row = tenant_auth.token_info(c, token, lock=True)
        if row['Email'] != email:
            raise RuleError('Use o email do convite')
        employee_limit(c, user, row['Tipo'])
        document = cpf(data.get('cpf'), 'CPF do gerente') if row['Tipo'] == 'Gerente' else ''
        execute(c, '''INSERT INTO public."GerenteAssistencia" ("IdAssistenciaTecnica","Nome","Email","Celular","SenhaHash","Tipo","Cpf")
            VALUES (%s,%s,%s,%s,%s,%s,%s)''', (user['assistenciaId'], required(data, 'nome', 150), email, required(data, 'celular', 30), digest, row['Tipo'], document))
        execute(c, '''UPDATE public."TokenAssistencia" SET "UsadoEm"=NOW() WHERE "Id"=%s''', (row['Id'],))
    return {'mensagem': 'Cadastro concluído'}


def lookups(user):
    with transaction(read_only=True) as c:
        tenant = user['assistenciaId']
        if user['tipo'] == 'Cliente':
            return {'clientes': all_rows(c, '''SELECT "Id","Nome" FROM public."ClienteAssistencia" WHERE "IdAssistenciaTecnica"=%s AND "IdConta"=%s AND "Ativo"''', (tenant, user['id']))}
        sources = {
            'clientes': '''SELECT v."Id",v."Nome",a."Email" FROM public."ClienteAssistencia" v JOIN public."ClienteConta" a ON a."Id"=v."IdConta" WHERE v."IdAssistenciaTecnica"=%s AND v."Ativo" ORDER BY v."Nome"''',
            'usuarios': '''SELECT "Id","Nome","Tipo" FROM public."GerenteAssistencia" WHERE "IdAssistenciaTecnica"=%s AND "Ativo" ORDER BY "Nome"''',
            'pecas': '''SELECT "Id","Nome","Quantidade","ValorUnitario" FROM public."Peca" WHERE "IdAssistenciaTecnica"=%s AND "Ativo" ORDER BY "Nome"''',
            'servicos': '''SELECT "Id","Nome","Descricao","ValorUnitario" FROM public."Servico" WHERE "IdAssistenciaTecnica"=%s AND "Ativo" ORDER BY "Nome"''',
        }
        if user['categoria'] == 'Premium' and user['tipo'] == 'Gerente':
            sources['fornecedores'] = '''SELECT "Id","Nome" FROM public."Fornecedor" WHERE "IdAssistenciaTecnica"=%s AND "Ativo" ORDER BY "Nome"'''
        # Uma ida ao banco para as listas auxiliares, mantendo o mesmo contrato.
        projection = ','.join(f'''(SELECT COALESCE(json_agg(items), '[]'::json) FROM ({sql}) items) AS "{name}"'''
                              for name, sql in sources.items())
        result = one(c, 'SELECT ' + projection, [tenant] * len(sources))
        result.setdefault('fornecedores', [])
        return result


def overview(user):
    with transaction(read_only=True) as c:
        return _overview(c, user)


def _overview(c, user, financial_period=None):
    where, args = scope(user, 'os')
    projections = [f'''(SELECT COALESCE(json_object_agg(counts."Status", counts.n), '{{}}'::json)
        FROM (SELECT r."Status", COUNT(*) AS n FROM public."OrdemServico" r
            WHERE {where} AND r."Ativo" GROUP BY r."Status") counts) AS counts''']
    if user['tipo'] == 'Cliente':
        where, device_args = scope(user, 'dispositivos')
        projections.append(f'''(SELECT COUNT(*) FROM public."Dispositivo" r
            WHERE {where} AND r."Ativo") AS dispositivos''')
        args.extend(device_args)
    else:
        projections.append('''(SELECT COALESCE(json_agg(items), '[]'::json) FROM (
            SELECT f."Id", f."Nome", COUNT(o."Id") AS "Quantidade"
            FROM public."GerenteAssistencia" f LEFT JOIN public."OrdemServico" o ON o."IdResponsavel"=f."Id"
            AND o."IdAssistenciaTecnica"=f."IdAssistenciaTecnica" AND o."Ativo" AND o."Status" NOT IN ('Concluída','Cancelada','Paga')
            WHERE f."IdAssistenciaTecnica"=%s AND f."Ativo" AND (%s OR f."Id"=%s)
            GROUP BY f."Id",f."Nome" ORDER BY f."Nome") items) AS responsaveis''')
        args.extend([user['assistenciaId'], user['tipo'] == 'Gerente', user['id']])
        where, request_args = scope(user, 'solicitacoes')
        projections.append(f'''(WITH authorized AS (
            SELECT r."Id",r."Assunto",r."Status",r."IdAutor",r."IdDestinatario",r."CriadoEm",
                author."Nome" AS "Autor",last."IdAutor" AS "UltimoAutor",
                COALESCE(last."CriadoEm",r."CriadoEm") AS "UltimaAtividade"
            FROM public."Solicitacao" r
            JOIN public."GerenteAssistencia" author ON author."Id"=r."IdAutor"
                AND author."IdAssistenciaTecnica"=r."IdAssistenciaTecnica"
            LEFT JOIN (SELECT DISTINCT ON ("IdSolicitacao") "IdSolicitacao","IdAutor","CriadoEm"
                FROM public."RespostaSolicitacao" WHERE "IdAssistenciaTecnica"=%s
                ORDER BY "IdSolicitacao", "Id" DESC) last ON last."IdSolicitacao"=r."Id"
            WHERE {where} AND r."Ativo"
        ), activity AS (
            SELECT *, ("Status" NOT IN ('Concluída','Cancelada') AND COALESCE("UltimoAutor","IdAutor")<>%s
                AND ("IdDestinatario"=%s OR "IdAutor"=%s OR (%s AND "IdDestinatario" IS NULL))) AS "AguardaResposta"
            FROM authorized
        ) SELECT json_build_object(
            'novas',COUNT(*) FILTER (WHERE "Status" NOT IN ('Concluída','Cancelada') AND "UltimoAutor" IS NULL AND "IdAutor"<>%s),
            'atualizadas',COUNT(*) FILTER (WHERE "Status" NOT IN ('Concluída','Cancelada') AND "UltimoAutor"<>%s
                AND ("IdAutor"=%s OR "IdDestinatario"=%s OR (%s AND "IdDestinatario" IS NULL))),
            'aguardando',COUNT(*) FILTER (WHERE "AguardaResposta"),
            'recentes',(SELECT COALESCE(json_agg(items),'[]'::json) FROM (
                SELECT "Id","Assunto","Status","IdAutor","Autor","CriadoEm","AguardaResposta"
                FROM activity ORDER BY "CriadoEm" DESC,"Id" DESC LIMIT 3) items),
            'proxima',(SELECT row_to_json(item) FROM (
                SELECT "Id","Assunto","Status","UltimaAtividade" AS "AguardandoDesde"
                FROM activity WHERE "AguardaResposta" ORDER BY "UltimaAtividade","Id" LIMIT 1) item)
        ) FROM activity) AS solicitacoes''')
        args.extend([user['assistenciaId'], *request_args, user['id'], user['id'], user['id'], user['tipo'] == 'Gerente',
                     user['id'], user['id'], user['id'], user['id'], user['tipo'] == 'Gerente'])
    if financial_period:
        projections.append('''(SELECT json_build_object(
            'receitas', COALESCE(SUM("Valor") FILTER (WHERE "Tipo"='Receita'), 0)::text,
            'despesas', COALESCE(SUM("Valor") FILTER (WHERE "Tipo"='Despesa'), 0)::text)
            FROM public."Lancamento" WHERE "IdAssistenciaTecnica"=%s AND "Ativo" AND "Data">=%s AND "Data"<%s) AS financeiro''')
        args.extend([user['assistenciaId'], *financial_period])
    # Uma consulta e um snapshot para os contadores e totais da tela inteira.
    data = one(c, 'SELECT ' + ','.join(projections), args)
    counts = data['counts']
    result = {'osAbertas': sum(n for status, n in counts.items() if status not in CLOSED),
              'porStatus': {status: counts.get(status, 0) for status in OS_STATUS}}
    if user['tipo'] == 'Cliente':
        result['dispositivos'] = data['dispositivos']
    else:
        result.update(porResponsavel=data['responsaveis'], novasSolicitacoes=data['solicitacoes']['novas'],
                      atualizadasSolicitacoes=data['solicitacoes']['atualizadas'],
                      aguardandoResposta=data['solicitacoes']['aguardando'],
                      solicitacoesRecentes=data['solicitacoes']['recentes'], proximaResposta=data['solicitacoes']['proxima'])
    if financial_period:
        # O JSON transporta centavos como texto para nunca passar por float.
        result.update({key: Decimal(value) for key, value in data['financeiro'].items()})
        result['saldo'] = result['receitas'] - result['despesas']
    return result


def dashboard(user, filters):
    manager(user); premium(user)
    period = period_bounds(filters)
    with transaction(read_only=True) as c:
        return _overview(c, user, financial_period=period)


def subscription_charges(user, filters=None):
    manager(user)
    month = year = None
    if filters is not None and ('mes' in filters or 'ano' in filters):
        month, year = positive_id(filters.get('mes'), 'Mês'), positive_id(filters.get('ano'), 'Ano')
        from services import validate_charge_period
        validate_charge_period(month, year)
    with transaction(read_only=True) as c:
        return [charge_with_due_date(row) for row in all_rows(c, '''SELECT b."Id",b."Mes",b."Ano",b."Valor",b."Paga",b."DataPagamento",b."GeradoEm",b."Tipo",b."Complemento",b."DataVencimento",
            p."Nome" AS "Plano" FROM public."CobrancaAssinatura" b
            JOIN public."AssistenciaTecnica" a ON a."Id"=b."IdAssistenciaTecnica"
            JOIN public."PlanoAssinatura" p ON p."Id"=b."IdPlanoAssinatura"
            WHERE b."Ativo" AND b."IdAssistenciaTecnica"=%s
              AND (%s::int IS NULL OR (b."Mes"=%s AND b."Ano"=%s))
            ORDER BY b."Ano" DESC,b."Mes" DESC,b."Id" DESC''', (user['assistenciaId'],month,month,year))]


def pay_subscription(user, charge_id, data):
    manager(user)
    payment_date = validate_date(required(data, 'dataPagamento', 10))
    with transaction() as c:
        lock_tenant(c, user)
        row = one(c, '''SELECT "Id","Paga" FROM public."CobrancaAssinatura"
            WHERE "Id"=%s AND "IdAssistenciaTecnica"=%s AND "Ativo" FOR UPDATE''', (charge_id,user['assistenciaId']))
        if not row:
            raise RuleError('Mensalidade não encontrada',404)
        if row['Paga']:
            raise RuleError('Esta mensalidade já está paga',409)
        return one(c, '''UPDATE public."CobrancaAssinatura" SET "Paga"=TRUE,"DataPagamento"=%s
            WHERE "Id"=%s AND "IdAssistenciaTecnica"=%s RETURNING "Id","Paga","DataPagamento"''',
            (payment_date,charge_id,user['assistenciaId']))


def business(user, data=None):
    manager(user)
    fields = ('Nome','Email','Telefone','Logradouro','Numero','Complemento','Bairro','Cep','Cidade','Estado')
    with transaction() as c:
        if data is not None:
            lock_tenant(c, user)
            out = {k: str(data.get(k, '')).strip() for k in fields}
            for key in fields:
                if key != 'Complemento':
                    required(out, key, 255)
            out['Email'] = email_value({'email': out['Email']})
            out['Endereco'] = ', '.join(out[k] for k in ('Logradouro','Numero','Complemento','Bairro','Cep','Cidade','Estado') if out[k])
            if len(out['Endereco']) > 255:
                raise RuleError('Endereço deve ter no máximo 255 caracteres')
            execute(c, 'UPDATE public."AssistenciaTecnica" SET ' + ','.join(f'"{k}"=%s' for k in out) + ' WHERE "Id"=%s', (*out.values(), user['assistenciaId']))
        row = one(c, '''SELECT a."Id",a."Nome",a."Documento",a."Email",a."Telefone",a."Endereco",
            a."Logradouro",a."Numero",a."Complemento",a."Bairro",a."Cep",a."Cidade",a."Estado",
            p."Id" AS "PlanoId",p."Nome" AS "PlanoNome",p."ValorMensal" AS "PlanoValorMensal",
            p."Categoria" AS "PlanoCategoria",p."Descricao" AS "PlanoDescricao",p."Ativo" AS "PlanoAtivo"
            FROM public."AssistenciaTecnica" a JOIN public."PlanoAssinatura" p ON p."Id"=a."IdPlanoAssinatura"
            WHERE a."Id"=%s''', (user['assistenciaId'],))
        if row:
            row['PlanoContratado'] = {key:row.pop('Plano'+key) for key in ('Id','Nome','ValorMensal','Categoria','Descricao','Ativo')}
        return row


def initiate_email_change(c, user, member, new_email, send_link):
    email = email_value({'email':new_email})
    current = one(c, '''SELECT "Email" FROM public."ClienteConta" WHERE "Id"=%s''', (member['IdConta'],))['Email']
    if current == email:
        return False
    # Não permite iniciar a transferência para uma conta já vinculada à mesma assistência.
    if one(c, '''SELECT v."Id" FROM public."ClienteAssistencia" v JOIN public."ClienteConta" a ON a."Id"=v."IdConta"
        WHERE v."IdAssistenciaTecnica"=%s AND LOWER(a."Email")=%s''', (user['assistenciaId'],email)):
        raise RuleError('Email já cadastrado nesta assistência', 409)
    execute(c, '''UPDATE public."TokenAssistencia" SET "UsadoEm"=NOW() WHERE "IdAssistenciaTecnica"=%s
        AND "IdUsuario"=%s AND "Finalidade"='AlteracaoEmail' AND "UsadoEm" IS NULL''', (user['assistenciaId'],member['Id']))
    tenant_auth.issue_token(c,email,'Cliente','AlteracaoEmail',send_link,user['assistenciaId'],member['Id'])
    return True


def profile(user, data=None, remove=False, send_link=None):
    with transaction() as c:
        lock_tenant(c, user)
        if user['tipo'] == 'Cliente':
            row = one(c, '''SELECT v.*,a."Email",a."SenhaHash" FROM public."ClienteAssistencia" v JOIN public."ClienteConta" a ON a."Id"=v."IdConta"
                WHERE v."IdAssistenciaTecnica"=%s AND v."IdConta"=%s AND v."Ativo" FOR UPDATE''', (user['assistenciaId'], user['id']))
        else:
            row = one(c, '''SELECT * FROM public."GerenteAssistencia" WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s AND "Ativo" FOR UPDATE''', (user['assistenciaId'], user['id']))
        if not row:
            raise RuleError('Perfil não encontrado', 404)
        if data is None:
            return clean(row)
        if remove:
            if not auth.verify_password(data.get('senha'), row['SenhaHash']):
                raise RuleError('Senha incorreta', 403)
            if user['tipo'] == 'Cliente':
                if one(c, '''SELECT "Id" FROM public."OrdemServico" WHERE "IdAssistenciaTecnica"=%s AND "IdCliente"=%s AND "Ativo" AND "Status" NOT IN ('Concluída','Cancelada','Paga') LIMIT 1''', (user['assistenciaId'], row['Id'])):
                    raise RuleError('Há ordens de serviço pendentes', 409)
                execute(c, '''UPDATE public."ClienteAssistencia" SET "Ativo"=FALSE WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (user['assistenciaId'], row['Id']))
            else:
                protect_employee(c, user, row, removing=True)
                execute(c, '''UPDATE public."GerenteAssistencia" SET "Ativo"=FALSE,"VersaoSessao"="VersaoSessao"+1 WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (user['assistenciaId'], row['Id']))
            return {'mensagem': 'Perfil desativado'}
        name, phone, email = required(data,'Nome',150), required(data,'Celular',30), email_value({'email': data.get('Email')})
        if user['tipo'] == 'Cliente':
            changing = initiate_email_change(c,user,row,email,send_link)
            execute(c, '''UPDATE public."ClienteAssistencia" SET "Nome"=%s,"Celular"=%s WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (name,phone,user['assistenciaId'],row['Id']))
        else:
            execute(c, '''UPDATE public."GerenteAssistencia" SET "Nome"=%s,"Email"=%s,"Celular"=%s WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (name,email,phone,user['assistenciaId'],user['id']))
    return {'mensagem': 'Confirme o novo email pelo link enviado para concluir a alteração.' if user['tipo'] == 'Cliente' and changing else 'Perfil atualizado'}


def chat(user, data):
    """Consultas autorizadas do Ergon, com IA opcional e recusa de outros assuntos."""
    if user['tipo'] not in ('Gerente','Tecnico'):
        raise RuleError('Acesso não permitido', 403)
    premium(user)
    question = required(data, 'mensagem', 1000)
    from chatbot import question_topic
    topic = question_topic(question)
    suggestions = ['Quantas OS estão abertas?', 'Quais solicitações posso consultar?', 'Como está o estoque?']
    if user['tipo'] == 'Gerente':
        suggestions.append('Como está o financeiro do mês?')
    if topic is None:
        return {'resposta':'Só posso ajudar com informações e ações do Ergon. Não posso responder a assuntos fora do sistema. Escolha uma das consultas abaixo para continuar.',
                'sugestoes':suggestions, 'fonte':'Orientações sobre o Ergon', 'modo':'orientacao'}
    if topic == 'financeiro':
        manager(user)
    if topic == 'ajuda':
        return {'resposta':'Posso ajudar a consultar OSs, solicitações e estoque. Use o menu para cadastrar ou atualizar os registros permitidos ao seu perfil. Escolha uma consulta para começar.',
                'sugestoes':suggestions, 'fonte':'Orientações sobre o Ergon', 'modo':'orientacao'}
    from config import setting
    if setting('CHATBOT_API_KEY') and setting('CHATBOT_MODEL'):
        from chatbot import answer
        context = {'perfil': user['tipo'], 'resumo': overview(user),
                   'pecas': [{'nome':p['Nome'], 'quantidade':p['Quantidade']} for p in listing(user,'pecas',{})[:50]],
                   'solicitacoes': [{'numero':s['Id'], 'status':s['Status']} for s in listing(user,'solicitacoes',{})[:50]]}
        if user['tipo'] == 'Gerente':
            context['financeiroDoMes'] = dashboard(user, {})
        return {'resposta':answer(data['mensagem'], context), 'fonte':'Dados atuais da assistência, limitados ao seu perfil', 'modo':'ia'}
    if topic == 'financeiro':
        manager(user)
        report = dashboard(user, {})
        text = f'Neste mês: receitas R$ {report["receitas"]:.2f}; despesas R$ {report["despesas"]:.2f}; saldo R$ {report["saldo"]:.2f}.'
    elif topic == 'estoque':
        rows = listing(user, 'pecas', {})
        text = 'Estoque ativo: ' + ('; '.join(f'{r["Nome"]}: {r["Quantidade"]} unidade(s)' for r in rows[:30]) or 'nenhuma peça cadastrada.')
    elif topic == 'solicitacoes':
        rows = listing(user, 'solicitacoes', {})
        text = f'Você pode consultar {len(rows)} solicitação(ões). ' + '; '.join(f'#{r["Id"]} {r["Assunto"]}: {r["Status"]}' for r in rows[:15])
    elif topic == 'os':
        report = overview(user)
        text = f'Há {report["osAbertas"]} OS(s) aberta(s) no seu acesso. ' + '; '.join(f'{key}: {value}' for key,value in report['porStatus'].items())
    else:
        text = 'Posso consultar ordens de serviço, solicitações e estoque. Gerentes também podem consultar receitas, despesas e saldo do mês. Exemplos: “Quantas OS estão abertas?” ou “Como está o estoque?”.'
    return {'resposta': text, 'fonte': 'Dados atuais da assistência, limitados ao seu perfil', 'modo': 'consulta'}
