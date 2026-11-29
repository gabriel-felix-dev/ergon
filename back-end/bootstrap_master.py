"""Cria o primeiro Administrador Master sem abrir cadastro público."""
import os

import auth
from db import one, transaction


def main():
    name = os.environ.get('ADMIN_MASTER_NAME', '').strip()
    email = os.environ.get('ADMIN_MASTER_EMAIL', '').strip().lower()
    phone = os.environ.get('ADMIN_MASTER_CELULAR', '').strip()
    password = os.environ.get('ADMIN_MASTER_PASSWORD', '')
    if not all((name, email, phone, password)):
        raise SystemExit('Defina ADMIN_MASTER_NAME, ADMIN_MASTER_EMAIL, ADMIN_MASTER_CELULAR e ADMIN_MASTER_PASSWORD')
    digest = auth.password_hash(password)
    with transaction() as connection:
        existing = one(connection, 'SELECT "Id" FROM public."Administrador" LIMIT 1')
        if existing:
            raise SystemExit('Já existe um administrador; primeiro acesso não será recriado')
        one(connection, '''INSERT INTO public."Administrador"
            ("Nome", "Email", "Celular", "SenhaHash", "Master", "Tipo")
            VALUES (%s, %s, %s, %s, TRUE, 'Master') RETURNING "Id"''',
            (name, email, phone, digest))
    print('Administrador Master inicial criado')


if __name__ == '__main__':
    main()
