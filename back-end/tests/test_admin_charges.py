"""QA administrativo em PostgreSQL LOCAL descartável ergon_admin_test, com migração 005."""
import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Event
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlparse

import app as api_app
import auth
import services
import tenant_services
from db import all_rows, execute, one, transaction


class AdminChargesTest(TestCase):
    @classmethod
    def setUpClass(cls):
        url = urlparse(os.environ.get('DATABASE_URL', ''))
        if url.path != '/ergon_admin_test' or url.hostname not in ('localhost', '127.0.0.1'):
            raise RuntimeError('Use somente PostgreSQL LOCAL descartável ergon_admin_test')
        cls.digest = auth.password_hash('Teste1!a')

    def setUp(self):
        self.client = api_app.app.test_client()
        auto = patch('services.generate_due_charges', return_value={'geradas': 0})
        auto.start()
        self.addCleanup(auto.stop)
        with transaction() as c:
            execute(c, '''TRUNCATE public."CobrancaAssinatura", public."RecuperacaoSenha",
                public."ConviteCadastro", public."GerenteAssistencia", public."AssistenciaTecnica",
                public."PlanoAssinatura", public."Administrador" RESTART IDENTITY CASCADE''')
            execute(c, '''INSERT INTO public."Administrador" ("Nome","Email","Celular","SenhaHash","Master","Tipo")
                VALUES ('Master','master@test.local','11',%s,TRUE,'Master'),
                       ('Comum','comum@test.local','11',%s,FALSE,'Comum')''', (self.digest, self.digest))
            execute(c, '''INSERT INTO public."PlanoAssinatura" ("Nome","ValorMensal")
                VALUES ('Básico',100),('Premium',250)''')
            execute(c, '''INSERT INTO public."AssistenciaTecnica"
                ("Nome","Documento","Email","Telefone","Endereco","IdPlanoAssinatura","Ativo")
                VALUES ('Alfa','1','alfa@test.local','11','Rua',1,TRUE),
                       ('Beta','2','beta@test.local','11','Rua',2,TRUE),
                       ('Inativa','3','inativa@test.local','11','Rua',1,FALSE)''')
            execute(c, '''INSERT INTO public."GerenteAssistencia"
                ("IdAssistenciaTecnica","Nome","Email","Celular","SenhaHash","Tipo")
                VALUES (1,'Gerente','gerente@test.local','11',%s,'Gerente')''', (self.digest,))
        self.master = auth.login('master@test.local', 'Teste1!a')['token']
        self.common = auth.login('comum@test.local', 'Teste1!a')['token']
        self.manager = {'id': 1, 'tipo': 'Gerente', 'assistenciaId': 1}

    def request(self, method, path, token=None, data=None):
        response = self.client.open('/api' + path, method=method, json=data,
                                    headers={'Authorization': f'Bearer {token}'} if token else {})
        return response.status_code, response.get_json(silent=True)

    def new_charge(self, business=1, month=12, year=2026, value='100', paid=False, active=True):
        with transaction() as c:
            return one(c, '''INSERT INTO public."CobrancaAssinatura"
                ("IdAssistenciaTecnica","IdPlanoAssinatura","Mes","Ano","Valor","Paga","DataPagamento","Ativo")
                VALUES (%s,1,%s,%s,%s,%s,CASE WHEN %s THEN DATE '2026-12-08' END,%s) RETURNING "Id"''',
                (business, month, year, Decimal(value), paid, paid, active))['Id']

    def test_both_admins_edit_unpaid_and_keep_historical_links(self):
        charge = self.new_charge()
        for token, value in ((self.common, '123.45'), (self.master, '210.00')):
            status, row = self.request('PUT', f'/cobrancas/{charge}', token,
                                       {'valor': value, 'mes': 11, 'ano': 2027, 'assistenciaId': 2, 'planoId': 2})
            self.assertEqual(status, 200)
            self.assertEqual(row['Valor'], value)
            self.assertEqual((row['Mes'], row['Ano'], row['AssistenciaId'], row['Plano']), (11, 2027, 1, 'Básico'))
        history = self.request('GET', '/assistencias/1', self.common)[1]['Cobrancas']
        self.assertEqual(history[0]['Id'], charge)
        self.assertEqual(history[0]['Valor'], '210.00')

    def test_paid_records_cannot_be_edited_or_deleted(self):
        charge = self.new_charge(paid=True)
        for token in (self.common, self.master):
            self.assertEqual(self.request('PUT', f'/cobrancas/{charge}', token,
                                         {'valor': '10', 'mes': 12, 'ano': 2026})[0], 409)
        self.assertEqual(self.request('DELETE', f'/cobrancas/{charge}', self.master)[0], 409)
        self.assertEqual(self.request('DELETE', f'/cobrancas/{charge}', self.common)[0], 403)

    def test_soft_delete_is_master_only_and_disappears_from_every_consumer(self):
        charge = self.new_charge()
        self.assertEqual(self.request('DELETE', f'/cobrancas/{charge}', self.common)[0], 403)
        self.assertEqual(self.request('DELETE', f'/cobrancas/{charge}', self.master)[0], 200)
        self.assertEqual(self.request('GET', f'/cobrancas/{charge}', self.master)[0], 404)
        self.assertEqual(self.request('GET', '/cobrancas?mes=12&ano=2026', self.master)[1], [])
        self.assertEqual(self.request('GET', '/assistencias/1', self.master)[1]['Cobrancas'], [])
        self.assertEqual(self.request('GET', '/dashboard?mes=12&ano=2026', self.master)[1]['mensal'], [])
        self.assertIsNone(self.request('GET', '/resumo', self.master)[1]['periodo'])
        self.assertEqual(tenant_services.subscription_charges(self.manager), [])
        self.assertEqual(self.request('PUT', f'/cobrancas/{charge}/pagamento', self.master,
                                     {'paga': True, 'dataPagamento': '2026-12-08'})[0], 404)
        with self.assertRaises(services.RuleError) as error:
            tenant_services.pay_subscription(self.manager, charge, {'dataPagamento': '2026-12-08'})
        self.assertEqual(error.exception.status, 404)
        services.generate_charges(12, 2026)
        with transaction() as c:
            row = one(c, 'SELECT "Ativo","Valor","Paga" FROM public."CobrancaAssinatura" WHERE "Id"=%s', (charge,))
            self.assertEqual(row, {'Ativo': False, 'Valor': Decimal('100'), 'Paga': False})
            self.assertEqual(one(c, '''SELECT COUNT(*) AS n FROM public."CobrancaAssinatura"
                WHERE "IdAssistenciaTecnica"=1 AND "Mes"=12 AND "Ano"=2026''')['n'], 1)

    def test_projection_respects_month_year_actual_values_and_does_not_write(self):
        self.new_charge(value='75.50', paid=True)
        self.new_charge(business=2, month=11, value='999')
        self.new_charge(business=3, value='30')
        self.new_charge(month=1, year=2027, active=False)
        with transaction() as c:
            before = all_rows(c, 'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"')
        # A projeção não passa pelo gerador automático, mesmo após o dia 15.
        with patch('services.generate_due_charges', side_effect=AssertionError('não emitir')):
            status, result = self.request('GET', '/cobrancas/projecao?mes=12&ano=2026', self.common)
            self.assertEqual(status, 200)
            self.assertEqual((result['Emitidas'], result['Novas'], result['ValorTotal']), (2, 1, '355.50'))
            next_period = self.request('GET', '/cobrancas/projecao?mes=1&ano=2027', self.master)[1]
            self.assertEqual((next_period['Emitidas'], next_period['Novas'], next_period['ValorTotal']), (0, 1, '250.00'))
        with transaction() as c:
            self.assertEqual(before, all_rows(c, 'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"'))

    def test_invalid_values_duplicate_period_and_deleted_records_are_rejected(self):
        charge = self.new_charge()
        self.new_charge(month=11)
        for values in ({'valor': '-1', 'mes': 12, 'ano': 2026}, {'valor': 'NaN', 'mes': 12, 'ano': 2026},
                       {'valor': '1.001', 'mes': 12, 'ano': 2026}, {'valor': '1', 'mes': 13, 'ano': 2026},
                       {'valor': '1', 'mes': 12, 'ano': 1999}, {'valor': '1', 'mes': True, 'ano': 2026}):
            self.assertEqual(self.request('PUT', f'/cobrancas/{charge}', self.common, values)[0], 400)
        self.assertEqual(self.request('PUT', f'/cobrancas/{charge}', self.master,
                                     {'valor': '20', 'mes': 11, 'ano': 2026})[0], 409)
        self.assertEqual(services.charge(charge)['Valor'], Decimal('100'))
        self.request('DELETE', f'/cobrancas/{charge}', self.master)
        self.assertEqual(self.request('PUT', f'/cobrancas/{charge}', self.master,
                                     {'valor': '20', 'mes': 10, 'ano': 2026})[0], 404)

    def test_filter_choices_are_limited_searchable_and_include_inactive(self):
        with transaction() as c:
            for index in range(15):
                execute(c, '''INSERT INTO public."AssistenciaTecnica"
                    ("Nome","Documento","Email","Telefone","Endereco","IdPlanoAssinatura")
                    VALUES (%s,%s,%s,'11','Rua',1)''', (f'Oficina {index:02}', f'doc-{index}', f'{index}@test.local'))
        self.assertEqual(len(self.request('GET', '/assistencias/opcoes', self.common)[1]), 10)
        rows = self.request('GET', '/assistencias/opcoes?busca=OFICINA%2014', self.common)[1]
        self.assertEqual([row['Nome'] for row in rows], ['Oficina 14'])
        self.assertEqual(len(self.request('GET', '/assistencias/opcoes?busca=Inativa', self.common)[1]), 1)
        self.new_charge()
        self.new_charge(business=2)
        rows = self.request('GET', '/cobrancas?mes=12&ano=2026&assistencia=2', self.common)[1]
        self.assertEqual([row['AssistenciaId'] for row in rows], [2])
        self.assertEqual(self.request('GET', '/cobrancas?assistencia=abc', self.common)[0], 400)
        self.assertEqual(self.request('GET', '/resumo', self.common)[1]['assistencias']['Ativas'], 17)

    def test_monthly_dashboard_and_administration_access(self):
        charge = self.new_charge()
        self.new_charge(month=11, value='20')
        self.assertEqual([r['Mes'] for r in self.request('GET', '/dashboard?mes=11&ano=2026', self.common)[1]['mensal']], [11])
        self.assertEqual(len(self.request('GET', '/dashboard?ano=2026', self.common)[1]['mensal']), 2)
        self.assertEqual(self.request('GET', '/dashboard?mes=13&ano=2026', self.common)[0], 400)
        for path in ('/cobrancas/projecao?mes=0&ano=2026', '/cobrancas/projecao?mes=1&ano=1999'):
            self.assertEqual(self.request('GET', path, self.master)[0], 400)
        self.assertEqual(self.request('GET', '/cobrancas/projecao')[0], 401)
        with patch('auth.principal', return_value={'kind': 'tenant', 'master': True}):
            for method, path in (('GET', '/cobrancas/projecao'), ('GET', f'/cobrancas/{charge}'),
                                 ('PUT', f'/cobrancas/{charge}'), ('DELETE', f'/cobrancas/{charge}')):
                self.assertEqual(self.request(method, path, 'tenant')[0], 403)

    def test_payment_wins_race_before_edit_or_delete(self):
        for action in ('edit', 'delete'):
            charge = self.new_charge(month=10 if action == 'edit' else 9)
            started = Event()
            def mutate():
                started.set()
                try:
                    if action == 'edit':
                        services.update_charge(charge, {'valor': '1', 'mes': 8, 'ano': 2026})
                    else:
                        services.delete_charge({'master': True}, charge)
                except services.RuleError as error:
                    return error.status
            with ThreadPoolExecutor(max_workers=1) as pool:
                with transaction() as c:
                    execute(c, '''UPDATE public."CobrancaAssinatura" SET "Paga"=TRUE,"DataPagamento"=DATE '2026-12-08'
                        WHERE "Id"=%s''', (charge,))
                    pending = pool.submit(mutate)
                    self.assertTrue(started.wait(5))
                self.assertEqual(pending.result(timeout=10), 409)
            self.assertTrue(services.charge(charge)['Paga'])
