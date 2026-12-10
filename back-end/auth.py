"""Autenticação dos administradores do Ergon."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets

import jwt

from db import execute, one, transaction
from config import setting

SESSION_HOURS = 12
PASSWORD_RULE = re.compile(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^\w\s]).{8,12}$', re.UNICODE)


class AccessError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def validate_password(password):
    if not isinstance(password, str) or not PASSWORD_RULE.fullmatch(password):
        raise AccessError('A senha deve ter 8 a 12 caracteres, com maiúscula, minúscula, número e caractere especial')
    return password


def pbkdf2_sha256(password, salt, rounds):
    if hasattr(hashlib, 'pbkdf2_hmac'):
        return hashlib.pbkdf2_hmac('sha256', password.encode(), salt, rounds)

    # Pyodide no Cloudflare Workers não inclui hashlib.pbkdf2_hmac.
    # WebCrypto implementa o mesmo PBKDF2-HMAC-SHA256 sem mudar os hashes salvos.
    from js import Array, Object, TextEncoder, Uint8Array, crypto
    from pyodide.ffi import run_sync

    salt_bytes = Uint8Array.new(len(salt))
    for index, value in enumerate(salt):
        salt_bytes[index] = value
    usages = Array.new()
    usages.push('deriveBits')
    key = run_sync(crypto.subtle.importKey(
        'raw', TextEncoder.new().encode(password), 'PBKDF2', False, usages,
    ))
    parameters = Object.new()
    parameters.name = 'PBKDF2'
    parameters.salt = salt_bytes
    parameters.iterations = rounds
    parameters.hash = 'SHA-256'
    bits = run_sync(crypto.subtle.deriveBits(parameters, key, 256))
    result = Uint8Array.new(bits)
    return bytes(result[index] for index in range(result.length))


def password_hash(password):
    validate_password(password)
    salt = secrets.token_bytes(16)
    rounds = 100_000  # Limite de PBKDF2 do WebCrypto no Cloudflare Workers.
    digest = pbkdf2_sha256(password, salt, rounds)
    return f'pbkdf2_sha256${rounds}${salt.hex()}${digest.hex()}'


def verify_password(password, stored):
    try:
        algorithm, rounds, salt, digest = stored.split('$')
        if algorithm != 'pbkdf2_sha256' or int(rounds) < 100_000:
            return False
        if int(rounds) > 100_000 and not hasattr(hashlib, 'pbkdf2_hmac'):
            # Cloudflare WebCrypto não verifica os hashes antigos de 600k.
            # A conta precisa usar a recuperação de senha uma vez.
            return False
        actual = pbkdf2_sha256(password, bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(actual, bytes.fromhex(digest))
    except (AttributeError, TypeError, ValueError):
        return False


def secret():
    value = setting('JWT_SECRET', '')
    if len(value) < 32:
        raise RuntimeError('Configure JWT_SECRET com pelo menos 32 caracteres')
    return value


def hash_token(token):
    return hmac.new(secret().encode(), token.encode(), hashlib.sha256).hexdigest()


def login(email, password):
    with transaction() as connection:
        user = one(connection, '''SELECT "Id", "Nome", "Email", "Celular", "SenhaHash", "Master", "Tipo", "Ativo", "VersaoSessao"
            FROM public."Administrador" WHERE LOWER("Email") = LOWER(%s)''', (email,))
    if not user or not user['Ativo'] or not verify_password(password, user['SenhaHash']):
        raise AccessError('Credenciais inválidas', 401)
    now = datetime.now(timezone.utc)
    token = jwt.encode({'sub': str(user['Id']), 'kind': 'admin', 'version': user['VersaoSessao'],
                        'iat': now, 'exp': now + timedelta(hours=SESSION_HOURS)}, secret(), algorithm='HS256')
    return {'token': token, 'usuario': public_user(user)}


def public_user(user):
    return {'id': user['Id'], 'nome': user['Nome'], 'email': user['Email'],
            'celular': user.get('Celular'), 'master': user['Master'], 'tipo': user['Tipo'], 'kind': 'admin'}


def principal(token):
    try:
        payload = jwt.decode(token, secret(), algorithms=['HS256'],
                             options={'require': ['sub', 'kind', 'version', 'iat', 'exp']})
        if payload['kind'] == 'tenant':
            from tenant_auth import principal as tenant_principal
            return tenant_principal(token)
        if payload['kind'] != 'admin':
            raise ValueError('tipo inválido')
        account_id = int(payload['sub'])
        version = int(payload['version'])
    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
        raise AccessError('Sessão inválida ou expirada', 401) from None
    with transaction(read_only=True) as connection:
        user = one(connection, '''SELECT "Id", "Nome", "Email", "Celular", "Master", "Tipo", "Ativo", "VersaoSessao"
            FROM public."Administrador" WHERE "Id" = %s''', (account_id,))
    if not user or not user['Ativo'] or user['VersaoSessao'] != version:
        raise AccessError('Sessão inválida ou expirada', 401)
    return public_user(user)


def logout(token):
    user = principal(token)
    if user.get('kind') == 'tenant':
        from tenant_auth import logout as tenant_logout
        return tenant_logout(user)
    with transaction() as connection:
        execute(connection, '''UPDATE public."Administrador" SET "VersaoSessao" = "VersaoSessao" + 1
            WHERE "Id" = %s''', (user['id'],))


def change_password(token, data):
    user = principal(token)
    password = validate_password(data.get('novaSenha'))
    if password != data.get('confirmacaoSenha'):
        raise AccessError('A nova senha e a confirmação não conferem')
    current = data.get('senhaAtual')
    if not isinstance(current, str) or not current or len(current) > 1024:
        raise AccessError('Informe a senha atual')
    table = 'Administrador' if user['kind'] == 'admin' else (
        'ClienteConta' if user['tipo'] == 'Cliente' else 'GerenteAssistencia')
    with transaction() as connection:
        row = one(connection, f'''SELECT "SenhaHash","Email" FROM public."{table}"
            WHERE "Id"=%s FOR UPDATE''', (user['id'],))
        # Confere a versão da sessão novamente depois do lock para tratar trocas simultâneas.
        principal(token)
        if not row or not verify_password(current, row['SenhaHash']):
            raise AccessError('Senha atual incorreta', 403)
        digest = password_hash(password)
        execute(connection, f'''UPDATE public."{table}" SET "SenhaHash"=%s,
            "VersaoSessao"="VersaoSessao"+1 WHERE "Id"=%s''', (digest,user['id']))
        if table == 'Administrador':
            execute(connection, '''UPDATE public."RecuperacaoSenha" SET "UsadoEm"=NOW()
                WHERE "IdAdministrador"=%s AND "UsadoEm" IS NULL''', (user['id'],))
        else:
            execute(connection, '''UPDATE public."TokenAssistencia" SET "UsadoEm"=NOW()
                WHERE LOWER("Email")=LOWER(%s) AND "Finalidade" IN ('Recuperacao','PrimeiraSenha')
                  AND "UsadoEm" IS NULL''', (row['Email'],))
    return {'mensagem':'Senha alterada. Entre novamente com a nova senha.'}
