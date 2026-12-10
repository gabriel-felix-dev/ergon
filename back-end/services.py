"""Regras da administração global e consultas PostgreSQL."""
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re
import secrets
from zoneinfo import ZoneInfo

import auth
from db import all_rows, execute, one, transaction


class RuleError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def required(data, key, limit=255):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise RuleError(f'{key} inválido')
    return value.strip()


def password_value(data):
    value = data.get('senha')
    if not isinstance(value, str) or not value:
        raise RuleError('senha inválida')
    return value


def email_value(data, key='email'):
    value = required(data, key).lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
        raise RuleError('Email inválido')
    return value


def amount(value):
    try:
        result = Decimal(str(value))
        if not result.is_finite() or result < 0 or result > Decimal('9999999999.99') or result.as_tuple().exponent < -2:
            raise InvalidOperation
        return result
    except (TypeError, ValueError, InvalidOperation):
        raise RuleError('Valor monetário inválido') from None


def positive_id(value, label='Id'):
    if isinstance(value, bool):
        raise RuleError(f'{label} inválido')
    try:
        if not re.fullmatch(r'\d+', str(value)):
            raise ValueError
        result = int(value)
        if result < 1:
            raise ValueError
        return result
    except (TypeError, ValueError):
        raise RuleError(f'{label} inválido') from None


def require_master(user):
    if not user['master']:
        raise RuleError('Ação restrita a Administrador Master', 403)


def _has_email(connection, table, email, except_id=None):
    if table not in ('Administrador', 'GerenteAssistencia'):
        raise ValueError('Tabela inválida')
    if except_id is None:
        return one(connection, f'''SELECT "Id" FROM public."{table}"
            WHERE LOWER("Email") = LOWER(%s)''', (email,)) is not None
    return one(connection, f'''SELECT "Id" FROM public."{table}"
        WHERE LOWER("Email") = LOWER(%s) AND "Id" <> %s''', (email, except_id)) is not None


def plans(active_only=False):
    with transaction() as c:
        return all_rows(c, '''SELECT "Id", "Nome", "ValorMensal", "Ativo", "Categoria", "Descricao"
            FROM public."PlanoAssinatura" WHERE (NOT %s OR "Ativo") ORDER BY "Nome"''', (active_only,))


def save_plan(user, data, plan_id=None):
    require_master(user)
    name = required(data, 'nome', 100)
    value = amount(data.get('valorMensal'))
    description = data.get('descricao')
    if 'descricao' in data and (not isinstance(description, str) or len(description.strip()) > 4000):
        raise RuleError('Descrição do plano deve ter até 4000 caracteres')
    description = description.strip() if isinstance(description, str) else None
    category = data.get('categoria')
    if category is not None and category not in ('Basico', 'Premium'):
        raise RuleError('Categoria de plano inválida')
    with transaction() as c:
        execute(c, 'SELECT pg_advisory_xact_lock(79132001)')
        if plan_id:
            current = one(c, '''SELECT "Categoria" FROM public."PlanoAssinatura" WHERE "Id"=%s''', (plan_id,))
            if not current:
                raise RuleError('Plano não encontrado', 404)
            category = category or current['Categoria']
            # Serializa a troca de categoria com convites e cadastro de funcionários.
            businesses = all_rows(c, '''SELECT "Id" FROM public."AssistenciaTecnica" WHERE "IdPlanoAssinatura"=%s ORDER BY "Id" FOR UPDATE''', (plan_id,))
            if category == 'Basico':
                for business in businesses:
                    check_basic_capacity(c, business['Id'])
            row = one(c, '''UPDATE public."PlanoAssinatura" SET "Nome" = %s, "ValorMensal" = %s,
                "Ativo" = %s, "Categoria" = %s, "Descricao" = COALESCE(%s,"Descricao")
                WHERE "Id" = %s RETURNING "Id", "Nome", "ValorMensal", "Ativo", "Categoria", "Descricao"''',
                (name, value, bool(data.get('ativo', True)), category, description, plan_id))
        else:
            category = category or 'Basico'
            row = one(c, '''INSERT INTO public."PlanoAssinatura" ("Nome", "ValorMensal", "Categoria", "Descricao")
                VALUES (%s, %s, %s, %s) RETURNING "Id", "Nome", "ValorMensal", "Ativo", "Categoria", "Descricao"''', (name, value, category, description or ''))
        if not row:
            raise RuleError('Plano não encontrado', 404)
        return row


def create_invite(user, data, kind, send_mail):
    if kind == 'Administrador':
        require_master(user)
    target = email_value(data)
    admin_type = required(data, 'tipo', 10) if kind == 'Administrador' else None
    if admin_type and admin_type not in ('Master', 'Comum'):
        raise RuleError('Tipo de administrador inválido')
    token = secrets.token_urlsafe(32)
    with transaction() as c:
        table = 'Administrador' if kind == 'Administrador' else 'GerenteAssistencia'
        if _has_email(c, table, target):
            raise RuleError('Email já cadastrado', 409)
        # Convites anteriores ainda não usados para o mesmo destino são invalidados.
        execute(c, '''UPDATE public."ConviteCadastro" SET "UsadoEm" = NOW()
            WHERE LOWER("Email") = LOWER(%s) AND "Tipo" = %s AND "UsadoEm" IS NULL''',
            (target, kind))
        one(c, '''INSERT INTO public."ConviteCadastro"
            ("IdAdministrador", "Email", "Tipo", "TipoAdministrador", "TokenHash")
            VALUES (%s, %s, %s, %s, %s) RETURNING "Id"''',
            (user['id'], target, kind, admin_type, auth.hash_token(token)))
        send_mail(target, kind, token)
    return {'mensagem': 'Convite enviado com sucesso'}


def invitation(token):
    with transaction() as c:
        row = one(c, '''SELECT "Email", "Tipo", "TipoAdministrador" FROM public."ConviteCadastro"
            WHERE "TokenHash" = %s AND "UsadoEm" IS NULL''', (auth.hash_token(token),))
    if not row:
        raise RuleError('Convite inválido ou já utilizado', 404)
    return row


def accept_invite(token, data):
    name = required(data, 'nome', 150)
    target = email_value(data)
    if target != email_value(data, 'confirmacaoEmail'):
        raise RuleError('Os emails não conferem')
    password = password_value(data)
    if password != data.get('confirmacaoSenha'):
        raise RuleError('As senhas não conferem')
    password_digest = auth.password_hash(password)
    phone = required(data, 'celular', 30)
    with transaction() as c:
        invite = one(c, '''SELECT "Id", "Email", "Tipo", "TipoAdministrador"
            FROM public."ConviteCadastro" WHERE "TokenHash" = %s AND "UsadoEm" IS NULL FOR UPDATE''',
            (auth.hash_token(token),))
        if not invite:
            raise RuleError('Convite inválido ou já utilizado', 404)
        if target != invite['Email'].lower():
            raise RuleError('Use o email para o qual o convite foi enviado')
        if invite['Tipo'] == 'Administrador':
            if _has_email(c, 'Administrador', target):
                raise RuleError('Email já cadastrado', 409)
            one(c, '''INSERT INTO public."Administrador"
                ("Nome", "Email", "Celular", "SenhaHash", "Master", "Tipo")
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING "Id"''',
                (name, target, phone, password_digest, invite['TipoAdministrador'] == 'Master', invite['TipoAdministrador']))
        else:
            execute(c, 'SELECT pg_advisory_xact_lock_shared(79132001)')
            from tenant_services import cpf
            manager_cpf = cpf(data.get('cpf'), 'CPF do gerente')
            if _has_email(c, 'GerenteAssistencia', target):
                raise RuleError('Email já cadastrado', 409)
            business = data.get('assistencia')
            if not isinstance(business, dict):
                raise RuleError('Informe os dados da assistência')
            plan_id = positive_id(business.get('planoId'), 'Plano')
            plan = one(c, '''SELECT "Id" FROM public."PlanoAssinatura" WHERE "Id" = %s AND "Ativo"''', (plan_id,))
            if not plan:
                raise RuleError('Plano inválido ou inativo')
            business_name = required(business, 'nome', 150)
            document = required(business, 'documento', 30)
            business_email = email_value(business)
            if business_email != email_value(business, 'confirmacaoEmail'):
                raise RuleError('Os emails da assistência não conferem')
            business_phone = required(business, 'telefone', 30)
            address_fields = {key: (str(business.get(key, '')).strip() if key == 'complemento' else required(business, key, 100))
                              for key in ('logradouro','numero','complemento','bairro','cep','cidade','estado')}
            address = ', '.join(value for value in address_fields.values() if value)
            if len(address) > 255:
                raise RuleError('Endereço deve ter no máximo 255 caracteres')
            document = re.sub(r'\D', '', document)
            if len(document) != 14 or len(set(document)) == 1:
                raise RuleError('CNPJ inválido')
            for length, weights in ((12, (5,4,3,2,9,8,7,6,5,4,3,2)), (13, (6,5,4,3,2,9,8,7,6,5,4,3,2))):
                remainder = sum(int(document[i]) * weights[i] for i in range(length)) % 11
                if int(document[length]) != (0 if remainder < 2 else 11 - remainder):
                    raise RuleError('CNPJ inválido')
            business_row = one(c, '''INSERT INTO public."AssistenciaTecnica"
                ("Nome", "Documento", "Email", "Telefone", "Endereco", "IdPlanoAssinatura")
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING "Id"''',
                (business_name, document, business_email, business_phone, address, plan_id))
            execute(c, '''UPDATE public."AssistenciaTecnica" SET "Logradouro"=%s,"Numero"=%s,"Complemento"=%s,
                "Bairro"=%s,"Cep"=%s,"Cidade"=%s,"Estado"=%s WHERE "Id"=%s''', (*address_fields.values(), business_row['Id']))
            one(c, '''INSERT INTO public."GerenteAssistencia"
                ("IdAssistenciaTecnica", "Nome", "Email", "Celular", "SenhaHash", "Cpf")
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING "Id"''',
                (business_row['Id'], name, target, phone, password_digest, manager_cpf))
        execute(c, '''UPDATE public."ConviteCadastro" SET "UsadoEm" = NOW() WHERE "Id" = %s''', (invite['Id'],))
    return {'mensagem': 'Cadastro concluído'}


def recover_password(data, send_mail):
    target = email_value(data)
    token = secrets.token_urlsafe(32)
    with transaction() as c:
        user = one(c, '''SELECT "Id" FROM public."Administrador" WHERE LOWER("Email") = LOWER(%s) AND "Ativo"''', (target,))
        if not user:
            raise RuleError('Email não cadastrado', 404)
        execute(c, '''UPDATE public."RecuperacaoSenha" SET "UsadoEm" = NOW()
            WHERE "IdAdministrador" = %s AND "UsadoEm" IS NULL''', (user['Id'],))
        one(c, '''INSERT INTO public."RecuperacaoSenha" ("IdAdministrador", "TokenHash", "ExpiraEm")
            VALUES (%s, %s, NOW() + INTERVAL '30 minutes') RETURNING "Id"''',
            (user['Id'], auth.hash_token(token)))
        send_mail(target, 'Recuperacao', token)
    return {'mensagem': 'Link de recuperação enviado com sucesso'}


def reset_password(token, data):
    password = password_value(data)
    if password != data.get('confirmacaoSenha'):
        raise RuleError('As senhas não conferem')
    digest = auth.password_hash(password)
    with transaction() as c:
        recovery = one(c, '''SELECT r."Id", r."IdAdministrador" FROM public."RecuperacaoSenha" r
            JOIN public."Administrador" a ON a."Id" = r."IdAdministrador"
            WHERE r."TokenHash" = %s AND r."UsadoEm" IS NULL AND r."ExpiraEm" > NOW()
              AND a."Ativo" FOR UPDATE''', (auth.hash_token(token),))
        if not recovery:
            raise RuleError('Link inválido ou expirado', 400)
        execute(c, '''UPDATE public."Administrador" SET "SenhaHash" = %s,
            "VersaoSessao" = "VersaoSessao" + 1 WHERE "Id" = %s''',
            (digest, recovery['IdAdministrador']))
        execute(c, '''UPDATE public."RecuperacaoSenha" SET "UsadoEm" = NOW() WHERE "Id" = %s''', (recovery['Id'],))
    return {'mensagem': 'Senha alterada com sucesso'}


def list_assistances(status='ativos'):
    if status not in ('ativos', 'inativos', 'todos'):
        raise RuleError('Filtro inválido')
    with transaction() as c:
        return all_rows(c, '''SELECT a."Id", a."Nome", a."Documento", a."Email", a."Telefone",
            a."Endereco", a."Ativo", a."IdPlanoAssinatura", p."Nome" AS "Plano",
            p."ValorMensal", a."CriadoEm"
            FROM public."AssistenciaTecnica" a JOIN public."PlanoAssinatura" p
              ON p."Id" = a."IdPlanoAssinatura"
            WHERE (%s = 'todos' OR (%s = 'ativos' AND a."Ativo") OR (%s = 'inativos' AND NOT a."Ativo"))
            ORDER BY a."Nome"''', (status, status, status))


def assistance_choices(search=''):
    with transaction(read_only=True) as c:
        return all_rows(c, '''SELECT "Id", "Nome" FROM public."AssistenciaTecnica"
            WHERE POSITION(LOWER(%s) IN LOWER("Nome")) > 0 ORDER BY "Nome", "Id" LIMIT 10''', (search.strip(),))


def assistance(assistance_id):
    with transaction() as c:
        row = one(c, '''SELECT a."Id", a."Nome", a."Documento", a."Email", a."Telefone",
            a."Endereco", a."Logradouro", a."Numero", a."Complemento", a."Bairro", a."Cep", a."Cidade", a."Estado",
            a."Ativo", a."IdPlanoAssinatura", p."Nome" AS "Plano", p."ValorMensal"
            FROM public."AssistenciaTecnica" a JOIN public."PlanoAssinatura" p
              ON p."Id" = a."IdPlanoAssinatura" WHERE a."Id" = %s''', (assistance_id,))
        if not row:
            raise RuleError('Assistência não encontrada', 404)
        row['Cobrancas'] = [charge_with_due_date(charge) for charge in all_rows(c, '''SELECT "Id", "Mes", "Ano", "Valor", "Paga", "DataPagamento","Tipo","Complemento","DataVencimento"
            FROM public."CobrancaAssinatura" WHERE "IdAssistenciaTecnica" = %s AND "Ativo"
            ORDER BY "Ano" DESC, "Mes" DESC''', (assistance_id,))]
        return row


def update_assistance(assistance_id, data):
    name = required(data, 'nome', 150)
    document = required(data, 'documento', 30)
    target = email_value(data)
    phone = required(data, 'telefone', 30)
    address_fields = None
    if data.get('enderecoEstruturado'):
        address_fields = {key: (str(data.get(key, '')).strip() if key == 'complemento' else required(data, key, 100))
                          for key in ('logradouro','numero','complemento','bairro','cep','cidade','estado')}
        address = ', '.join(value for value in address_fields.values() if value)
        if len(address) > 255:
            raise RuleError('Endereço deve ter no máximo 255 caracteres')
    else:
        address = required(data, 'endereco', 255)
    plan_id = positive_id(data.get('planoId'), 'Plano')
    with transaction() as c:
        execute(c, 'SELECT pg_advisory_xact_lock(79132001)')
        if not one(c, '''SELECT "Id" FROM public."AssistenciaTecnica" WHERE "Id"=%s FOR UPDATE''', (assistance_id,)):
            raise RuleError('Assistência não encontrada', 404)
        plan = one(c, '''SELECT "Id", "Categoria" FROM public."PlanoAssinatura" WHERE "Id" = %s AND "Ativo"''', (plan_id,))
        if not plan:
            raise RuleError('Plano inválido ou inativo')
        if plan['Categoria'] == 'Basico':
            check_basic_capacity(c, assistance_id)
        row = one(c, '''UPDATE public."AssistenciaTecnica" SET "Nome" = %s, "Documento" = %s,
            "Email" = %s, "Telefone" = %s, "Endereco" = %s, "IdPlanoAssinatura" = %s
            WHERE "Id" = %s RETURNING "Id"''',
            (name, document, target, phone, address, plan_id, assistance_id))
        if not row:
            raise RuleError('Assistência não encontrada', 404)
        if address_fields:
            execute(c, '''UPDATE public."AssistenciaTecnica" SET "Logradouro"=%s,"Numero"=%s,"Complemento"=%s,
                "Bairro"=%s,"Cep"=%s,"Cidade"=%s,"Estado"=%s WHERE "Id"=%s''', (*address_fields.values(), assistance_id))
    return assistance(assistance_id)


def check_basic_capacity(c, assistance_id):
    counts = all_rows(c, '''SELECT "Tipo", COUNT(*) AS n FROM public."GerenteAssistencia"
        WHERE "IdAssistenciaTecnica"=%s AND "Ativo" GROUP BY "Tipo"''', (assistance_id,))
    if any(row['n'] > (1 if row['Tipo'] == 'Gerente' else 5) for row in counts):
        raise RuleError('Reduza os funcionários ativos antes de mudar para o plano Básico (1 gerente e 5 técnicos)', 409)


def deactivate_assistance(user, assistance_id):
    require_master(user)
    with transaction() as c:
        row = one(c, '''SELECT "Id" FROM public."AssistenciaTecnica" WHERE "Id" = %s AND "Ativo" FOR UPDATE''', (assistance_id,))
        if not row:
            raise RuleError('Assistência ativa não encontrada', 404)
        outstanding = one(c, '''SELECT "Id" FROM public."CobrancaAssinatura"
            WHERE "IdAssistenciaTecnica" = %s AND "Ativo" AND NOT "Paga" LIMIT 1''', (assistance_id,))
        if outstanding:
            raise RuleError('Não é possível desativar assistência com cobrança em aberto', 409)
        execute(c, '''UPDATE public."AssistenciaTecnica" SET "Ativo" = FALSE WHERE "Id" = %s''', (assistance_id,))
    return {'mensagem': 'Assistência desativada'}


FULL_MONTHS = ('janeiro','fevereiro','março','abril','maio','junho','julho',
               'agosto','setembro','outubro','novembro','dezembro')


def monthly_charge_reference(month, year):
    return f'Mensalidade - {FULL_MONTHS[month - 1]}/{year}'


def charge_with_due_date(row, today=None):
    """O período de arrecadação vence no dia 15 do próprio mês."""
    month, year = row['Mes'], row['Ano']
    due = row.get('DataVencimento') or f'{year:04d}-{month:02d}-15'
    due = due.isoformat() if isinstance(due, date) else str(due)
    result = {**row, 'DataVencimento': due}
    # Compatibilidade com referências automáticas anteriores, sem regravar o histórico.
    previous_reference = f'Mensalidade - {FULL_MONTHS[month % 12]}/{year + (month == 12)}'
    if row.get('Tipo', 'Mensalidade') == 'Mensalidade' and row.get('Complemento') == previous_reference:
        result['Complemento'] = monthly_charge_reference(month, year)
    if 'Paga' in row:
        due_key = tuple(map(int, due.split('-')))
        today = today or datetime.now(ZoneInfo('America/Sao_Paulo')).date()
        paid = row.get('DataPagamento')
        paid_key = tuple(map(int, str(paid)[:10].split('-'))) if paid else None
        result['Status'] = ('Paga em atraso' if paid_key and paid_key > due_key else 'Paga') if row['Paga'] else (
            'Vencido' if (today.year,today.month,today.day) > due_key else 'Em aberto')
    return result


def charge_complement(value):
    if value is None:
        return ''
    if not isinstance(value, str) or len(value.strip()) > 1000:
        raise RuleError('Complemento deve ter até 1000 caracteres')
    return value.strip()



def validate_charge_period(month, year):
    if type(month) is not int or type(year) is not int or month not in range(1, 13) or year not in range(2000, 10000):
        raise RuleError('Mês ou ano inválido')


def lock_billing_changes(c):
    # Emissão, mudança de competência e exclusão devem observar o mesmo estado.
    execute(c, 'SELECT pg_advisory_xact_lock(79132002)')


def charge_period(month, year):
    validate_charge_period(month, year)
    with transaction(read_only=True) as c:
        result = one(c, '''SELECT COUNT(*)::int AS "Total",
            COUNT(*) FILTER (WHERE "Paga")::int AS "Pagas",
            COUNT(*) FILTER (WHERE NOT "Paga")::int AS "EmAberto",
            COALESCE(SUM("Valor"),0) AS "ValorTotal"
            FROM public."CobrancaAssinatura" WHERE "Mes"=%s AND "Ano"=%s''', (month, year))
        return charge_with_due_date({**result, 'Mes': month, 'Ano': year,
                                     'Excluido': False})  # Compatibilidade com interfaces anteriores.


def delete_charge_period(user, month, year, data):
    require_master(user)
    validate_charge_period(month, year)
    if data.get('confirmacaoPeriodo') != f'{month:02d}/{year}':
        raise RuleError('Digite a competência no formato MM/AAAA para confirmar a exclusão definitiva')
    with transaction() as c:
        lock_billing_changes(c)
        # Inclui cobranças inativas: nenhuma informação financeira do período
        # pode permanecer escondida após uma exclusão definitiva.
        rows = all_rows(c, '''SELECT "Id","Paga" FROM public."CobrancaAssinatura"
            WHERE "Mes"=%s AND "Ano"=%s ORDER BY "Id" FOR UPDATE''', (month, year))
        paid = sum(row['Paga'] for row in rows)
        if paid:
            raise RuleError(f'Não é possível excluir o período: há {paid} cobrança(s) paga(s). Nenhuma cobrança foi excluída.', 409)
        if not rows:
            raise RuleError('Nenhuma cobrança encontrada neste período', 409)
        count = execute(c, '''DELETE FROM public."CobrancaAssinatura"
            WHERE "Mes"=%s AND "Ano"=%s''', (month, year))
        # A exclusão total reinicia o período, inclusive exclusões selecionadas anteriores.
        execute(c, '''DELETE FROM public."CobrancaAssistenciaExcluida"
            WHERE "Mes"=%s AND "Ano"=%s''', (month, year))
    return {'excluidas': count, 'mes': month, 'ano': year,
            'mensagem': 'Cobranças do período excluídas definitivamente'}


def delete_selected_charges(user, month, year, data):
    require_master(user)
    validate_charge_period(month, year)
    ids = data.get('ids')
    if not isinstance(ids, list) or not 1 <= len(ids) <= 5000:
        raise RuleError('Selecione entre 1 e 5000 cobranças')
    if any(type(value) is not int or not 1 <= value <= 2147483647 for value in ids) or len(set(ids)) != len(ids):
        raise RuleError('Seleção de cobranças inválida')
    if data.get('confirmacaoPeriodo') != f'{month:02d}/{year}':
        raise RuleError('Digite a competência no formato MM/AAAA para confirmar a exclusão definitiva')
    with transaction() as c:
        lock_billing_changes(c)
        rows = all_rows(c, '''SELECT "Id","Mes","Ano","Ativo","Paga" FROM public."CobrancaAssinatura"
            WHERE "Id"=ANY(%s) ORDER BY "Id" FOR UPDATE''', (ids,))
        if len(rows) != len(ids) or any(not row['Ativo'] or row['Mes'] != month or row['Ano'] != year for row in rows):
            raise RuleError('A seleção está desatualizada ou contém cobranças de outro período. Atualize a lista e selecione novamente.', 409)
        if any(row['Paga'] for row in rows):
            raise RuleError('A seleção contém cobrança(s) paga(s). Nenhuma cobrança foi excluída. Atualize a lista e selecione apenas cobranças em aberto.', 409)
        execute(c, '''INSERT INTO public."CobrancaAssistenciaExcluida" ("IdAssistenciaTecnica","Mes","Ano")
            SELECT "IdAssistenciaTecnica","Mes","Ano" FROM public."CobrancaAssinatura"
            WHERE "Id"=ANY(%s) AND "Tipo"='Mensalidade' ON CONFLICT DO NOTHING''', (ids,))
        count = execute(c, 'DELETE FROM public."CobrancaAssinatura" WHERE "Id"=ANY(%s)', (ids,))
    return {'excluidas': count, 'mes': month, 'ano': year,
            'mensagem': 'Cobranças selecionadas excluídas definitivamente'}


def generate_charges(month, year):
    validate_charge_period(month, year)
    with transaction() as c:
        lock_billing_changes(c)
        count = execute(c, '''INSERT INTO public."CobrancaAssinatura"
            ("IdAssistenciaTecnica", "IdPlanoAssinatura", "Mes", "Ano", "Valor", "Complemento")
            SELECT a."Id", p."Id", %s, %s, p."ValorMensal", %s
            FROM public."AssistenciaTecnica" a JOIN public."PlanoAssinatura" p
              ON p."Id" = a."IdPlanoAssinatura" WHERE a."Ativo"
              AND NOT EXISTS (SELECT 1 FROM public."CobrancaAssistenciaExcluida" e
                  WHERE e."IdAssistenciaTecnica"=a."Id" AND e."Mes"=%s AND e."Ano"=%s)
            ON CONFLICT ("IdAssistenciaTecnica", "Mes", "Ano") WHERE "Tipo"='Mensalidade' DO NOTHING''',
            (month, year, monthly_charge_reference(month,year), month, year))
    return {'geradas': count, 'mes': month, 'ano': year}


def generate_due_charges(today=None):
    today = today or datetime.now(ZoneInfo('America/Sao_Paulo')).date()
    if today.day == monthrange(today.year, today.month)[1]:
        return generate_charges(today.month % 12 + 1, today.year + (today.month == 12))
    return {'geradas': 0, 'mes': today.month, 'ano': today.year}


def charges(month, year, assistance_id=None):
    if month not in range(1, 13) or year not in range(2000, 10000):
        raise RuleError('Mês ou ano inválido')
    with transaction() as c:
        return [charge_with_due_date(row) for row in all_rows(c, '''SELECT b."Id", b."Mes", b."Ano", b."Valor", b."Paga", b."DataPagamento",b."Tipo",b."Complemento",b."DataVencimento",
            b."GeradoEm", a."Id" AS "AssistenciaId", a."Nome" AS "Assistencia",
            a."Ativo" AS "AssistenciaAtiva", p."Nome" AS "Plano"
            FROM public."CobrancaAssinatura" b
            JOIN public."AssistenciaTecnica" a ON a."Id" = b."IdAssistenciaTecnica"
            JOIN public."PlanoAssinatura" p ON p."Id" = b."IdPlanoAssinatura"
            WHERE b."Ativo" AND b."Mes" = %s AND b."Ano" = %s
              AND (%s::int IS NULL OR a."Id" = %s) ORDER BY a."Nome"''',
            (month, year, assistance_id, assistance_id))]


def _charge_details(c, charge_id):
    row = one(c, '''SELECT b."Id", b."Mes", b."Ano", b."Valor", b."Paga", b."DataPagamento",b."Tipo",b."Complemento",b."DataVencimento",
        b."GeradoEm", a."Id" AS "AssistenciaId", a."Nome" AS "Assistencia", p."Nome" AS "Plano"
        FROM public."CobrancaAssinatura" b
        JOIN public."AssistenciaTecnica" a ON a."Id" = b."IdAssistenciaTecnica"
        JOIN public."PlanoAssinatura" p ON p."Id" = b."IdPlanoAssinatura"
        WHERE b."Id" = %s AND b."Ativo"''', (charge_id,))
    if not row:
        raise RuleError('Cobrança não encontrada', 404)
    return charge_with_due_date(row)


def charge(charge_id):
    with transaction(read_only=True) as c:
        return _charge_details(c, charge_id)


def update_charge(charge_id, data):
    value = amount(data.get('valor'))
    month = positive_id(data.get('mes'), 'Mês')
    year = positive_id(data.get('ano'), 'Ano')
    if month not in range(1, 13) or year not in range(2000, 10000):
        raise RuleError('Mês ou ano inválido')
    with transaction() as c:
        lock_billing_changes(c)
        # O mesmo bloqueio usado pelo pagamento protege a condição "ainda não paga".
        row = one(c, '''SELECT "Paga","IdAssistenciaTecnica","Tipo","Complemento","Mes","Ano","DataVencimento" FROM public."CobrancaAssinatura"
            WHERE "Id" = %s AND "Ativo" FOR UPDATE''', (charge_id,))
        if not row:
            raise RuleError('Cobrança não encontrada', 404)
        if row['Paga']:
            raise RuleError('Cobrança paga não pode ser editada', 409)
        if row['Tipo'] == 'Mensalidade' and one(c, '''SELECT 1 AS found FROM public."CobrancaAssistenciaExcluida"
            WHERE "IdAssistenciaTecnica"=%s AND "Mes"=%s AND "Ano"=%s''', (row['IdAssistenciaTecnica'], month, year)):
            raise RuleError('A cobrança desta assistência já foi excluída nesta competência e não pode ser recriada', 409)
        complement = charge_complement(data.get('complemento',row['Complemento']))
        previous_reference = f"Mensalidade - {FULL_MONTHS[row['Mes'] % 12]}/{row['Ano'] + (row['Mes'] == 12)}"
        if row['Tipo']=='Mensalidade' and complement in (monthly_charge_reference(row['Mes'],row['Ano']), previous_reference):
            complement=monthly_charge_reference(month,year)
        due = row['DataVencimento']
        if row['Tipo']=='Avulsa' and 'dataVencimento' in data:
            try:
                due=date.fromisoformat(required(data,'dataVencimento',10))
            except ValueError:
                raise RuleError('Data de vencimento inválida') from None
        execute(c, '''UPDATE public."CobrancaAssinatura" SET "Valor"=%s,"Mes"=%s,"Ano"=%s,"Complemento"=%s,"DataVencimento"=%s
            WHERE "Id"=%s''', (value,month,year,complement,due,charge_id))
        return _charge_details(c, charge_id)


def delete_charge(user, charge_id):
    require_master(user)
    with transaction() as c:
        lock_billing_changes(c)
        row = one(c, '''SELECT "Paga" FROM public."CobrancaAssinatura"
            WHERE "Id" = %s AND "Ativo" FOR UPDATE''', (charge_id,))
        if not row:
            raise RuleError('Cobrança não encontrada', 404)
        if row['Paga']:
            raise RuleError('Cobrança paga não pode ser excluída', 409)
        execute(c, '''UPDATE public."CobrancaAssinatura" SET "Ativo" = FALSE WHERE "Id" = %s''', (charge_id,))
    return {'mensagem': 'Cobrança excluída'}


def project_charges(month, year):
    if month not in range(1, 13) or year not in range(2000, 10000):
        raise RuleError('Mês ou ano inválido')
    with transaction(read_only=True) as c:
        rows = all_rows(c, '''SELECT a."Nome" AS "Assistencia", p."Nome" AS "Plano",
                b."Valor", b."DataVencimento", TRUE AS "Emitida"
            FROM public."CobrancaAssinatura" b
            JOIN public."AssistenciaTecnica" a ON a."Id"=b."IdAssistenciaTecnica"
            JOIN public."PlanoAssinatura" p ON p."Id"=b."IdPlanoAssinatura"
            WHERE b."Ativo" AND b."Mes"=%s AND b."Ano"=%s AND b."Tipo"='Mensalidade'
            UNION ALL
            SELECT a."Nome", p."Nome", p."ValorMensal", NULL::date, FALSE
            FROM public."AssistenciaTecnica" a JOIN public."PlanoAssinatura" p ON p."Id" = a."IdPlanoAssinatura"
            WHERE a."Ativo" AND NOT EXISTS (SELECT 1 FROM public."CobrancaAssistenciaExcluida" e
                WHERE e."IdAssistenciaTecnica"=a."Id" AND e."Mes"=%s AND e."Ano"=%s)
              AND NOT EXISTS (SELECT 1 FROM public."CobrancaAssinatura" b
                WHERE b."IdAssistenciaTecnica" = a."Id" AND b."Mes" = %s AND b."Ano" = %s AND b."Tipo"='Mensalidade')
            ORDER BY "Assistencia"''', (month, year, month, year, month, year))
        rows = [charge_with_due_date({**row, 'Mes':month, 'Ano':year}) for row in rows]
        result = {'Emitidas':sum(row['Emitida'] for row in rows),
                  'Novas':sum(not row['Emitida'] for row in rows),
                  'ValorEmitido':sum((row['Valor'] for row in rows if row['Emitida']), Decimal('0')),
                  'ValorAGerar':sum((row['Valor'] for row in rows if not row['Emitida']), Decimal('0')),
                  'Cobrancas':rows}
        return charge_with_due_date({**result, 'Mes': month, 'Ano': year, 'PeriodoExcluido': False, 'Total': result['Emitidas'] + result['Novas'],
                'ValorTotal': result['ValorEmitido'] + result['ValorAGerar']})


def set_charge_paid(charge_id, data):
    paid = data.get('paga')
    if not isinstance(paid, bool):
        raise RuleError('Informe paga como verdadeiro ou falso')
    payment_date = None
    if paid:
        try:
            payment_date = date.fromisoformat(required(data, 'dataPagamento', 10))
        except ValueError:
            raise RuleError('Data de pagamento inválida') from None
    with transaction() as c:
        row = one(c, '''UPDATE public."CobrancaAssinatura" SET "Paga" = %s, "DataPagamento" = %s
            WHERE "Id" = %s AND "Ativo" RETURNING "Id", "Paga", "DataPagamento"''',
            (paid, payment_date, charge_id))
        if not row:
            raise RuleError('Cobrança não encontrada', 404)
        return row


def overview():
    with transaction() as c:
        assistance_counts = one(c, '''SELECT COUNT(*)::int AS "Total",
            COUNT(*) FILTER (WHERE "Ativo")::int AS "Ativas"
            FROM public."AssistenciaTecnica"''')
        last_period = one(c, '''SELECT "Mes", "Ano" FROM public."CobrancaAssinatura" WHERE "Ativo"
            ORDER BY "Ano" DESC, "Mes" DESC LIMIT 1''')
        period = None
        if last_period:
            period = one(c, '''SELECT COUNT(*)::int AS "Total",
                COUNT(*) FILTER (WHERE "Paga")::int AS "Pagas",
                COUNT(*) FILTER (WHERE NOT "Paga")::int AS "Abertas",
                COALESCE(SUM("Valor") FILTER (WHERE "Paga"), 0) AS "Recebido",
                COALESCE(SUM("Valor") FILTER (WHERE NOT "Paga"), 0) AS "Pendente"
                FROM public."CobrancaAssinatura" WHERE "Ativo" AND "Mes" = %s AND "Ano" = %s''',
                (last_period['Mes'], last_period['Ano']))
            period.update(charge_with_due_date(last_period))
        return {'assistencias': assistance_counts, 'periodo': period}


def dashboard(year, month=None):
    if year not in range(2000, 10000):
        raise RuleError('Ano inválido')
    if month is not None and month not in range(1, 13):
        raise RuleError('Mês inválido')
    with transaction() as c:
        monthly = all_rows(c, '''SELECT "Mes", COUNT(*)::int AS "Total",
            COUNT(*) FILTER (WHERE "Paga")::int AS "Pagas",
            COALESCE(SUM("Valor") FILTER (WHERE "Paga"), 0) AS "Recebido",
            COALESCE(SUM("Valor") FILTER (WHERE NOT "Paga"), 0) AS "Pendente"
            FROM public."CobrancaAssinatura" WHERE "Ativo" AND "Ano" = %s
                AND (%s::int IS NULL OR "Mes" = %s) GROUP BY "Mes" ORDER BY "Mes"''', (year, month, month))
        by_plan = all_rows(c, '''SELECT p."Nome" AS "Plano", COUNT(a."Id")::int AS "Assistencias"
            FROM public."PlanoAssinatura" p LEFT JOIN public."AssistenciaTecnica" a
              ON a."IdPlanoAssinatura" = p."Id" AND a."Ativo"
            GROUP BY p."Id", p."Nome" ORDER BY "Assistencias" DESC''')
        return {'mensal': [charge_with_due_date({**row, 'Ano': year}) for row in monthly], 'porPlano': by_plan}


def administrators(status='ativos', kind='todos'):
    if status not in ('ativos', 'inativos', 'todos') or kind not in ('todos', 'Master', 'Comum'):
        raise RuleError('Filtro inválido')
    with transaction() as c:
        return all_rows(c, '''SELECT "Id", "Nome", "Email", "Celular", "Master", "Tipo", "Ativo"
            FROM public."Administrador"
            WHERE (%s = 'todos' OR (%s = 'ativos' AND "Ativo") OR (%s = 'inativos' AND NOT "Ativo"))
              AND (%s = 'todos' OR "Tipo" = %s)
            ORDER BY "Nome"''', (status, status, status, kind, kind))


def _preserve_master(c, admin_id, new_master=False):
    old = one(c, '''SELECT "Master", "Ativo" FROM public."Administrador" WHERE "Id" = %s FOR UPDATE''', (admin_id,))
    if not old:
        raise RuleError('Administrador não encontrado', 404)
    if old['Master'] and old['Ativo'] and not new_master:
        remaining = one(c, '''SELECT COUNT(*)::int AS "Total" FROM public."Administrador"
            WHERE "Master" AND "Ativo" AND "Id" <> %s''', (admin_id,))
        if not remaining['Total']:
            raise RuleError('É necessário manter pelo menos um Administrador Master ativo', 409)
    return old


def update_administrator(user, admin_id, data):
    require_master(user)
    name = required(data, 'nome', 150)
    target = email_value(data)
    phone = required(data, 'celular', 30)
    kind = required(data, 'tipo', 10)
    if kind not in ('Master', 'Comum'):
        raise RuleError('Tipo inválido')
    with transaction() as c:
        _preserve_master(c, admin_id, kind == 'Master')
        if _has_email(c, 'Administrador', target, admin_id):
            raise RuleError('Email já cadastrado', 409)
        return one(c, '''UPDATE public."Administrador" SET "Nome" = %s, "Email" = %s,
            "Celular" = %s, "Tipo" = %s, "Master" = %s, "VersaoSessao" = "VersaoSessao" + 1
            WHERE "Id" = %s RETURNING "Id", "Nome", "Email", "Celular", "Master", "Tipo", "Ativo"''',
            (name, target, phone, kind, kind == 'Master', admin_id))


def deactivate_administrator(user, admin_id):
    require_master(user)
    with transaction() as c:
        _preserve_master(c, admin_id, False)
        execute(c, '''UPDATE public."Administrador" SET "Ativo" = FALSE,
            "VersaoSessao" = "VersaoSessao" + 1 WHERE "Id" = %s''', (admin_id,))
    return {'mensagem': 'Administrador desativado'}


def update_profile(user, data):
    name = required(data, 'nome', 150)
    target = email_value(data)
    phone = required(data, 'celular', 30)
    with transaction() as c:
        if _has_email(c, 'Administrador', target, user['id']):
            raise RuleError('Email já cadastrado', 409)
        row = one(c, '''UPDATE public."Administrador" SET "Nome" = %s, "Email" = %s,
            "Celular" = %s WHERE "Id" = %s RETURNING "Id", "Nome", "Email", "Celular", "Master", "Tipo"''',
            (name, target, phone, user['id']))
        return auth.public_user(row)


def deactivate_profile(user, data):
    password = password_value(data)
    with transaction() as c:
        record = one(c, '''SELECT "SenhaHash" FROM public."Administrador" WHERE "Id" = %s FOR UPDATE''', (user['id'],))
        if not auth.verify_password(password, record['SenhaHash']):
            raise RuleError('Senha incorreta', 403)
        _preserve_master(c, user['id'], False)
        execute(c, '''UPDATE public."Administrador" SET "Ativo" = FALSE,
            "VersaoSessao" = "VersaoSessao" + 1 WHERE "Id" = %s''', (user['id'],))
    return {'mensagem': 'Perfil desativado'}
