"""Redefine localmente a senha do Master quando o email está indisponível."""

from getpass import getpass
import os
from pathlib import Path

import auth
from db import execute, one, transaction


def database_url_from_private_file():
    path = Path(__file__).with_name('.env.production')
    try:
        line = next(
            line for line in path.read_text(encoding='utf-8').splitlines()
            if line.startswith('DATABASE_URL=')
        )
    except (FileNotFoundError, StopIteration) as error:
        raise SystemExit('DATABASE_URL não encontrada em back-end/.env.production') from error
    value = line.partition('=')[2].strip().strip('"')
    if not value.startswith('postgresql://'):
        raise SystemExit('DATABASE_URL inválida em back-end/.env.production')
    return value


def main():
    os.environ['DATABASE_URL'] = database_url_from_private_file()
    email = input('Email cadastrado do Master: ').strip().lower()
    password = getpass('Nova senha do Master: ')
    confirmation = getpass('Repita a nova senha: ')
    if password != confirmation:
        raise SystemExit('As senhas não conferem; nada foi alterado')
    try:
        digest = auth.password_hash(password)
    except auth.AccessError as error:
        raise SystemExit(str(error)) from error

    with transaction() as connection:
        master = one(connection, '''SELECT "Id" FROM public."Administrador"
            WHERE LOWER("Email") = LOWER(%s) AND "Master" AND "Ativo" FOR UPDATE''', (email,))
        if not master:
            raise SystemExit('Master ativo não encontrado para esse email; nada foi alterado')
        execute(connection, '''UPDATE public."Administrador"
            SET "SenhaHash" = %s, "VersaoSessao" = "VersaoSessao" + 1
            WHERE "Id" = %s''', (digest, master['Id']))
    print('Senha do Master atualizada; entre novamente no site')


if __name__ == '__main__':
    main()
