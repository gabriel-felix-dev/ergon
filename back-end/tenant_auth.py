"""Sessões operacionais vinculadas a uma única assistência."""
from datetime import datetime, timedelta, timezone
import secrets

import jwt

import auth
from db import all_rows, execute, one, transaction
from services import RuleError, email_value, password_value, required


def public_user(row):
    return {'id': row['Id'], 'nome': row['Nome'], 'email': row['Email'],
            'celular': row['Celular'], 'tipo': row['Tipo'], 'master': row['Tipo'] == 'Gerente',
            'kind': 'tenant', 'assistenciaId': row['IdAssistenciaTecnica'],
            'assistencia': row['Assistencia'], 'categoria': row['Categoria']}


def session(row):
    now = datetime.now(timezone.utc)
    token = jwt.encode({'sub': str(row['Id']), 'kind': 'tenant', 'role': row['Tipo'],
                        'tenant': row['IdAssistenciaTecnica'], 'version': row['VersaoSessao'],
                        'iat': now, 'exp': now + timedelta(hours=auth.SESSION_HOURS)}, auth.secret(), algorithm='HS256')
    return {'token': token, 'usuario': public_user(row)}


def accounts(c, email=None, account_id=None, tenant=None, role=None):
    """Retorna somente vínculos ativos. IDs nunca escolhem o tenant fora do JWT."""
    args = (email, email, account_id, account_id, tenant, tenant)
    staff = [] if role == 'Cliente' else all_rows(c, '''SELECT f.*, a."Nome" AS "Assistencia", p."Categoria"
        FROM public."GerenteAssistencia" f JOIN public."AssistenciaTecnica" a ON a."Id" = f."IdAssistenciaTecnica"
        JOIN public."PlanoAssinatura" p ON p."Id" = a."IdPlanoAssinatura"
        WHERE f."Ativo" AND a."Ativo" AND (%s::text IS NULL OR LOWER(f."Email") = %s)
          AND (%s::integer IS NULL OR f."Id" = %s) AND (%s::integer IS NULL OR a."Id" = %s)''', args)
    clients = [] if role and role != 'Cliente' else all_rows(c, '''SELECT c."Id", c."Email", c."SenhaHash", c."VersaoSessao",
        v."Nome", v."Celular", v."IdAssistenciaTecnica", 'Cliente' AS "Tipo", a."Nome" AS "Assistencia", p."Categoria"
        FROM public."ClienteConta" c JOIN public."ClienteAssistencia" v ON v."IdConta" = c."Id"
        JOIN public."AssistenciaTecnica" a ON a."Id" = v."IdAssistenciaTecnica"
        JOIN public."PlanoAssinatura" p ON p."Id" = a."IdPlanoAssinatura"
        WHERE v."Ativo" AND a."Ativo" AND (%s::text IS NULL OR LOWER(c."Email") = %s)
          AND (%s::integer IS NULL OR c."Id" = %s) AND (%s::integer IS NULL OR a."Id" = %s)''', args)
    return staff + clients


def login(email, password):
    with transaction() as c:
        matches = [r for r in accounts(c, email=email) if auth.verify_password(password, r['SenhaHash'])]
    if not matches:
        raise auth.AccessError('Credenciais inválidas', 401)
    if len(matches) == 1:
        return session(matches[0])
    now = datetime.now(timezone.utc)
    choices = []
    for row in matches:
        ticket = jwt.encode({'sub': str(row['Id']), 'kind': 'selection', 'role': row['Tipo'],
                             'tenant': row['IdAssistenciaTecnica'], 'version': row['VersaoSessao'],
                             'iat': now, 'exp': now + timedelta(minutes=5)}, auth.secret(), algorithm='HS256')
        choices.append({'nome': row['Assistencia'], 'tipo': row['Tipo'], 'ticket': ticket})
    return {'assistencias': choices}


def decode(token, kind):
    try:
        data = jwt.decode(token, auth.secret(), algorithms=['HS256'],
                          options={'require': ['sub', 'kind', 'role', 'tenant', 'version', 'iat', 'exp']})
        if data['kind'] != kind or data['role'] not in ('Gerente', 'Tecnico', 'Cliente'):
            raise ValueError()
        with transaction(read_only=True) as c:
            rows = accounts(c, account_id=int(data['sub']), tenant=int(data['tenant']), role=data['role'])
        row = next((r for r in rows if r['Tipo'] == data['role'] and r['VersaoSessao'] == data['version']), None)
        if not row:
            raise ValueError()
        return row
    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
        raise auth.AccessError('Sessão inválida ou expirada', 401) from None


def principal(token):
    return public_user(decode(token, 'tenant'))


def choose(data):
    return session(decode(required(data, 'ticket', 4096), 'selection'))


def logout(user):
    table = 'ClienteConta' if user['tipo'] == 'Cliente' else 'GerenteAssistencia'
    with transaction() as c:
        execute(c, f'''UPDATE public."{table}" SET "VersaoSessao" = "VersaoSessao" + 1 WHERE "Id" = %s''', (user['id'],))


def issue_token(c, email, role, purpose, send_mail, tenant=None, user_id=None):
    token = 'op.' + secrets.token_urlsafe(32)
    execute(c, '''UPDATE public."TokenAssistencia" SET "UsadoEm" = NOW()
        WHERE LOWER("Email") = %s AND "Finalidade" = %s AND "Tipo" = %s
        AND "IdAssistenciaTecnica" IS NOT DISTINCT FROM %s AND "UsadoEm" IS NULL''', (email, purpose, role, tenant))
    execute(c, '''INSERT INTO public."TokenAssistencia"
        ("TokenHash", "Finalidade", "IdAssistenciaTecnica", "Tipo", "IdUsuario", "Email", "ExpiraEm")
        VALUES (%s,%s,%s,%s,%s,%s, NOW() + %s * INTERVAL '1 minute')''',
        (auth.hash_token(token), purpose, tenant, role, user_id, email, 1440 if purpose == 'Convite' else 30))
    send_mail(email, 'ConviteOperacional' if purpose == 'Convite' else 'Recuperacao', token)


def recover(data, send_mail):
    email = email_value(data)
    with transaction() as c:
        rows = accounts(c, email=email)
        if not rows:
            raise RuleError('Email não cadastrado', 404)
        # Um link altera as contas operacionais deste email; a seleção ocorre no login.
        issue_token(c, email, rows[0]['Tipo'], 'Recuperacao', send_mail)
    return {'mensagem': 'Link de recuperação enviado com sucesso'}


def token_info(c, token, lock=False):
    row = one(c, '''SELECT * FROM public."TokenAssistencia" WHERE "TokenHash" = %s
        AND "UsadoEm" IS NULL AND "ExpiraEm" > NOW()''' + (' FOR UPDATE' if lock else ''), (auth.hash_token(token),))
    if not row:
        raise RuleError('Link inválido ou expirado', 404)
    return row


def invitation(token):
    with transaction() as c:
        row = token_info(c, token)
    if row['Finalidade'] != 'Convite':
        raise RuleError('Convite inválido', 404)
    return {'Email': row['Email'], 'Tipo': row['Tipo'], 'Operacional': True}


def reset(token, data):
    password = password_value(data)
    if password != data.get('confirmacaoSenha'):
        raise RuleError('As senhas não conferem')
    digest = auth.password_hash(password)
    with transaction() as c:
        preliminary = token_info(c, token)
        if preliminary['IdAssistenciaTecnica']:
            if not one(c, '''SELECT "Id" FROM public."AssistenciaTecnica" WHERE "Id"=%s AND "Ativo" FOR UPDATE''', (preliminary['IdAssistenciaTecnica'],)):
                raise RuleError('Assistência inativa', 403)
        row = token_info(c, token, lock=True)
        if row['Finalidade'] not in ('Recuperacao', 'PrimeiraSenha', 'AlteracaoEmail'):
            raise RuleError('Link inválido', 400)
        if row['Finalidade'] == 'AlteracaoEmail':
            # O link foi enviado ao NOVO endereço. Outros vínculos do cliente permanecem intactos.
            member = one(c, '''SELECT "Id", "Ativo" FROM public."ClienteAssistencia"
                WHERE "Id"=%s AND "IdAssistenciaTecnica"=%s FOR UPDATE''', (row['IdUsuario'], row['IdAssistenciaTecnica']))
            if not member or not member['Ativo']:
                raise RuleError('Vínculo do cliente não está ativo', 409)
            account = one(c, '''INSERT INTO public."ClienteConta" ("Email","SenhaHash") VALUES (%s,%s)
                ON CONFLICT (LOWER("Email")) DO UPDATE SET "SenhaHash"=EXCLUDED."SenhaHash",
                    "VersaoSessao"="ClienteConta"."VersaoSessao"+1 RETURNING "Id"''', (row['Email'], digest))
            execute(c, '''UPDATE public."ClienteAssistencia" SET "IdConta"=%s WHERE "IdAssistenciaTecnica"=%s AND "Id"=%s''', (account['Id'], row['IdAssistenciaTecnica'], member['Id']))
            execute(c, '''UPDATE public."TokenAssistencia" SET "UsadoEm"=NOW() WHERE "Id"=%s''', (row['Id'],))
            return {'mensagem':'Email confirmado e senha configurada. Entre com o novo email.'}
        elif row['Finalidade'] == 'PrimeiraSenha':
            execute(c, '''UPDATE public."ClienteConta" SET "SenhaHash"=%s, "VersaoSessao"="VersaoSessao"+1
                WHERE "Id"=%s AND "SenhaHash" IS NULL''', (digest, row['IdUsuario']))
        else:
            for table in ('ClienteConta', 'GerenteAssistencia'):
                execute(c, f'''UPDATE public."{table}" SET "SenhaHash"=%s, "VersaoSessao"="VersaoSessao"+1
                    WHERE LOWER("Email")=%s''', (digest, row['Email']))
        execute(c, '''UPDATE public."TokenAssistencia" SET "UsadoEm"=NOW()
            WHERE LOWER("Email")=%s AND "Finalidade" IN ('Recuperacao','PrimeiraSenha') AND "UsadoEm" IS NULL''', (row['Email'],))
    return {'mensagem': 'Senha alterada com sucesso'}
