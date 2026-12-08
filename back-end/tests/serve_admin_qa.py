"""Servidor de QA: somente banco LOCAL descartável ergon_admin_test, esquema até 005.

PYTHONPATH=. DATABASE_URL=... JWT_SECRET=... python tests/serve_admin_qa.py
Recria fixtures locais. Contas master@test.local e comum@test.local: Teste1!a.
"""
from test_admin_charges import AdminChargesTest
from db import execute, transaction
import app

if __name__ == '__main__':
    AdminChargesTest.setUpClass()  # Recusa host remoto/nome de banco indevido antes de qualquer escrita.
    fixture = AdminChargesTest()
    fixture.setUp()
    fixture.new_charge()
    fixture.new_charge(business=2, value='250', paid=True)
    fixture.new_charge(month=11, value='80')
    with transaction() as c:
        for index in range(15):
            execute(c, '''INSERT INTO public."AssistenciaTecnica"
                ("Nome","Documento","Email","Telefone","Endereco","IdPlanoAssinatura")
                VALUES (%s,%s,%s,'11','Rua',1)''', (f'Oficina {index:02}', f'doc-{index}', f'{index}@test.local'))
    app.app.run(host='127.0.0.1', port=5019, debug=False, use_reloader=False)
