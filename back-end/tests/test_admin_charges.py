"""QA administrativo em PostgreSQL LOCAL descartável ergon_admin_test, com esquema até 010."""
import os
from datetime import date
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Event
from uuid import uuid4
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlparse

import app as api_app
import auth
import services
import tenant_services
from db import all_rows, execute, one, transaction
from db import _connect

generate_due_charges = services.generate_due_charges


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
            execute(c, '''TRUNCATE public."PeriodoCobrancaExcluido", public."CobrancaAssinatura", public."RecuperacaoSenha",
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

    def ad_hoc_data(self, **overrides):
        return {'mes':12,'ano':2026,'valor':'125.50','dataVencimento':'2027-01-20',
                'complemento':'Atendimento extraordinário','chaveCriacao':str(uuid4()),**overrides}

    def legacy_ad_hoc(self, business, data):
        # Historical avulsas remain readable/payable; there is no creation feature.
        with transaction() as c:
            row = one(c, '''INSERT INTO public."CobrancaAssinatura"
                ("IdAssistenciaTecnica","IdPlanoAssinatura","Mes","Ano","Valor","Tipo","Complemento","DataVencimento")
                VALUES (%s,1,%s,%s,%s,'Avulsa',%s,%s) RETURNING "Id"''',
                (business,data['mes'],data['ano'],Decimal(data['valor']),data['complemento'],data['dataVencimento']))
        return services.charge(row['Id'])

    def test_ad_hoc_creation_removed_for_both_admins_and_protected_from_tenants(self):
        path='/assistencias/1/cobrancas'
        self.assertEqual(self.request('POST',path,data=self.ad_hoc_data())[0],401)
        with patch('auth.principal',return_value={'kind':'tenant','master':True}):
            self.assertEqual(self.request('POST',path,'tenant',self.ad_hoc_data())[0],403)
        for token in (self.master,self.common):
            self.assertEqual(self.request('POST',path,token,self.ad_hoc_data())[0],410)
        self.assertEqual(services.charges(12,2026),[])

    def test_finance_filter_validates_period_and_preserves_tenant_isolation(self):
        self.new_charge(month=12)
        self.new_charge(month=11)
        self.new_charge(business=2,month=12)
        rows=tenant_services.subscription_charges(self.manager,{'mes':'12','ano':'2026'})
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]['Mes'],rows[0]['DataVencimento']),(12,'2026-12-15'))
        for filters in ({'mes':'13','ano':'2026'},{'mes':'12'},{'mes':'1','ano':'1999'}):
            with self.assertRaises(services.RuleError):tenant_services.subscription_charges(self.manager,filters)
        self.assertEqual(tenant_services.subscription_charges(self.manager,{'mes':'1','ano':'2027'}),[])

    def test_complement_custom_due_status_and_paid_protection_reach_all_consumers(self):
        row=self.legacy_ad_hoc(1,self.ad_hoc_data(dataVencimento='2026-12-01'))
        target=row['Id']
        self.assertEqual(row['Status'],'Vencido')
        services.set_charge_paid(target,{'paga':True,'dataPagamento':'2026-12-02'})
        consumers=[services.charge(target),services.charges(12,2026)[0],
                   services.assistance(1)['Cobrancas'][0],tenant_services.subscription_charges(self.manager)[0]]
        for charge in consumers:
            self.assertEqual(charge['Status'],'Paga em atraso')
            self.assertEqual(charge['Complemento'],'Atendimento extraordinário')
            self.assertEqual(charge['Tipo'],'Avulsa')
        self.assertEqual(self.request('PUT',f'/cobrancas/{target}',self.master,
                                     {'mes':12,'ano':2026,'valor':'1','complemento':'alterado'})[0],409)
        self.assertEqual(self.request('DELETE','/cobrancas/selecionadas?mes=12&ano=2026',self.master,
                                     {'ids':[target],'confirmacaoPeriodo':'12/2026'})[0],409)

    def test_unpaid_complement_is_editable_and_auto_reference_tracks_competence(self):
        services.generate_charges(11,2026)
        row=services.charges(11,2026,1)[0]
        changed=services.update_charge(row['Id'],{'mes':12,'ano':2026,'valor':'100'})
        self.assertEqual(changed['Complemento'],'Mensalidade - dezembro/2026')
        changed=services.update_charge(row['Id'],{'mes':12,'ano':2026,'valor':'100','complemento':''})
        self.assertEqual(changed['Complemento'],'')
        custom=self.legacy_ad_hoc(1,self.ad_hoc_data())
        changed=services.update_charge(custom['Id'],{'mes':12,'ano':2026,'valor':'130',
                                                    'complemento':'Revisão ajustada','dataVencimento':'2026-12-01'})
        self.assertEqual(changed['DataVencimento'],'2026-12-01')
        self.assertEqual(changed['Status'],'Vencido')

    def test_migration_reapply_preserves_finances_custom_due_and_blank_complement(self):
        services.generate_charges(11,2026)
        monthly=services.charges(11,2026,1)[0]
        services.update_charge(monthly['Id'],{'mes':11,'ano':2026,'valor':'100','complemento':''})
        avulsa=self.legacy_ad_hoc(1,self.ad_hoc_data())
        connection=_connect();self.addCleanup(connection.close)
        connection.autocommit=True;cursor=connection.cursor();self.addCleanup(cursor.close)
        query='SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"'
        cursor.execute(query);before=cursor.fetchall()
        script=Path(__file__).resolve().parents[2]/'data-base/script/migracao-009-cobrancas-avulsas-complemento.sql'
        for _ in range(2):cursor.execute(script.read_text(encoding='utf-8'))
        cursor.execute(query);self.assertEqual(before,cursor.fetchall())
        self.assertEqual(services.charge(monthly['Id'])['Complemento'],'')
        self.assertEqual(services.charge(avulsa['Id'])['DataVencimento'],'2027-01-20')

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
        self.assertEqual(history[0]['DataVencimento'], '2027-11-15')

    def test_due_date_in_list_details_history_tenant_and_projection(self):
        charge = self.new_charge(month=12, year=2026, paid=True)
        consumers = [
            self.request('GET', '/cobrancas?mes=12&ano=2026', self.master)[1][0],
            self.request('GET', f'/cobrancas/{charge}', self.common)[1],
            self.request('GET', '/assistencias/1', self.common)[1]['Cobrancas'][0],
            tenant_services.subscription_charges(self.manager)[0],
            self.request('GET', '/cobrancas/projecao?mes=12&ano=2026', self.master)[1],
            self.request('GET', '/resumo', self.master)[1]['periodo'],
            self.request('GET', '/dashboard?mes=12&ano=2026', self.master)[1]['mensal'][0],
        ]
        for row in consumers:
            self.assertEqual(row['DataVencimento'], '2026-12-15')
        self.assertEqual(services.charge(charge)['DataPagamento'], date(2026, 12, 8))

    def test_concurrent_generators_keep_one_charge_per_tenant_and_month(self):
        # Cron, tela e comando manual compartilham o mesmo INSERT real.
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: services.generate_charges(11, 2026), range(4)))
        self.assertEqual(sum(r['geradas'] for r in results), 2)
        with transaction() as c:
            counts = all_rows(c, '''SELECT "IdAssistenciaTecnica", COUNT(*) AS n
                FROM public."CobrancaAssinatura" GROUP BY "IdAssistenciaTecnica"''')
        self.assertEqual(sorted(r['n'] for r in counts), [1, 1])
        self.assertTrue(all(row['DataVencimento'] == '2026-11-15' for row in services.charges(11, 2026)))

    def test_automatic_month_closing_persists_once(self):
        self.assertEqual(generate_due_charges(date(2026, 11, 29))['geradas'], 0)
        self.assertEqual(generate_due_charges(date(2026, 11, 30))['geradas'], 2)
        self.assertEqual(generate_due_charges(date(2026, 11, 30))['geradas'], 0)
        self.assertEqual(generate_due_charges(date(2026, 12, 1))['geradas'], 0)
        self.assertTrue(all(row['DataVencimento'] == '2026-12-15' for row in services.charges(12, 2026)))
        self.assertEqual(services.charges(11, 2026), [])

    def test_period_delete_physically_removes_hidden_and_visible_charges(self):
        ids = [self.new_charge(), self.new_charge(business=2, active=False)]
        survivor = self.new_charge(month=11, paid=True)
        info = self.request('GET', '/cobrancas/periodo?mes=12&ano=2026', self.master)[1]
        self.assertEqual((info['Total'], info['Pagas'], info['EmAberto']), (2, 0, 2))
        status, result = self.request('DELETE', '/cobrancas/periodo?mes=12&ano=2026', self.master,
                                      {'confirmacaoPeriodo': '12/2026'})
        self.assertEqual(status, 200)
        self.assertEqual(result['excluidas'], 2)
        with transaction() as c:
            self.assertEqual([r['Id'] for r in all_rows(c, 'SELECT "Id" FROM public."CobrancaAssinatura"')], [survivor])
            self.assertEqual(one(c, 'SELECT COUNT(*) AS n FROM public."PeriodoCobrancaExcluido"')['n'], 0)
        self.assertEqual(self.request('GET', '/cobrancas?mes=12&ano=2026', self.master)[1], [])
        self.assertEqual([r['Id'] for r in services.assistance(1)['Cobrancas']], [survivor])
        self.assertEqual([r['Id'] for r in tenant_services.subscription_charges(self.manager)], [survivor])
        self.assertEqual(services.dashboard(2026, 12)['mensal'], [])
        for record_id in ids:
            self.assertEqual(self.request('GET', f'/cobrancas/{record_id}', self.master)[0], 404)
            self.assertEqual(self.request('PUT', f'/cobrancas/{record_id}/pagamento', self.master,
                                         {'paga': True, 'dataPagamento': '2026-12-08'})[0], 404)
        with self.assertRaises(services.RuleError) as error:
            tenant_services.pay_subscription(self.manager, ids[0], {'dataPagamento': '2026-12-08'})
        self.assertEqual(error.exception.status, 404)

    def test_master_can_delete_regenerate_and_delete_the_same_period_again(self):
        self.new_charge(month=1,year=2027)
        path='/cobrancas/periodo?mes=1&ano=2027'
        for _ in range(2):
            old_ids={row['Id'] for row in services.charges(1,2027)}
            status,result=self.request('DELETE',path,self.master,{'confirmacaoPeriodo':'01/2027'})
            self.assertEqual(status,200)
            self.assertEqual(result['excluidas'],len(old_ids))
            info=services.charge_period(1,2027)
            self.assertFalse(info['Excluido']);self.assertEqual(info['Total'],0)
            projection=services.project_charges(1,2027)
            self.assertFalse(projection['PeriodoExcluido'])
            self.assertEqual((projection['Novas'],projection['ValorAGerar']),(2,Decimal('350')))
            self.assertEqual(projection['DataVencimento'],'2027-01-15')
            status,result=self.request('POST','/cobrancas/gerar?mes=1&ano=2027',self.master)
            self.assertEqual((status,result['geradas']),(200,2))
            self.assertEqual(services.generate_charges(1,2027)['geradas'],0)
            self.assertTrue(old_ids.isdisjoint(row['Id'] for row in services.charges(1,2027)))

    def test_deleted_period_can_receive_moved_charge_and_automatic_generation(self):
        self.new_charge()
        services.delete_charge_period({'master':True},12,2026,{'confirmacaoPeriodo':'12/2026'})
        another=self.new_charge(month=11)
        status,row=self.request('PUT',f'/cobrancas/{another}',self.master,{'mes':12,'ano':2026,'valor':'100'})
        self.assertEqual((status,row['DataVencimento']),(200,'2026-12-15'))
        self.assertEqual(generate_due_charges(date(2026,11,30))['geradas'],1)
        self.assertEqual(generate_due_charges(date(2026,11,30))['geradas'],0)
        self.assertEqual(len(services.charges(12,2026)),2)

    def test_legacy_period_marker_does_not_block_reads_updates_or_generation(self):
        with transaction() as c:
            execute(c,'''INSERT INTO public."PeriodoCobrancaExcluido" ("Mes","Ano") VALUES (1,2027)''')
        self.assertFalse(services.charge_period(1,2027)['Excluido'])
        self.assertEqual(services.project_charges(1,2027)['Novas'],2)
        self.assertEqual(services.generate_charges(1,2027)['geradas'],2)
        moved=self.new_charge(month=11)
        services.delete_charge_period({'master':True},1,2027,{'confirmacaoPeriodo':'01/2027'})
        self.assertEqual(services.update_charge(moved,{'mes':1,'ano':2027,'valor':'100'})['Mes'],1)

    def test_full_period_delete_resets_selected_exclusions_only_for_its_period(self):
        services.generate_charges(12,2026);services.generate_charges(11,2026)
        for month in (11,12):
            target=services.charges(month,2026,1)[0]
            services.delete_selected_charges({'master':True},month,2026,{'ids':[target['Id']],'confirmacaoPeriodo':f'{month}/2026'})
        services.delete_charge_period({'master':True},12,2026,{'confirmacaoPeriodo':'12/2026'})
        self.assertEqual(services.project_charges(12,2026)['Novas'],2)
        self.assertEqual(services.generate_charges(12,2026)['geradas'],2)
        self.assertEqual(services.generate_charges(11,2026)['geradas'],0)
        self.assertEqual(len(services.charges(11,2026)),1)

    def test_migration_010_releases_old_periods_without_modifying_financial_records(self):
        self.new_charge(paid=True)
        with transaction() as c:
            execute(c,'''INSERT INTO public."PeriodoCobrancaExcluido" ("Mes","Ano") VALUES (1,2027)''')
            execute(c,'''INSERT INTO public."CobrancaAssistenciaExcluida" ("IdAssistenciaTecnica","Mes","Ano") VALUES (1,1,2027),(2,11,2026)''')
            before=all_rows(c,'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"')
        connection=_connect();self.addCleanup(connection.close)
        connection.autocommit=True;cursor=connection.cursor();self.addCleanup(cursor.close)
        script=Path(__file__).resolve().parents[2]/'data-base/script/migracao-010-reemissao-periodo-cobrancas.sql'
        for _ in range(2):cursor.execute(script.read_text(encoding='utf-8'))
        with transaction() as c:
            self.assertEqual(before,all_rows(c,'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"'))
            self.assertEqual(one(c,'SELECT COUNT(*) AS n FROM public."PeriodoCobrancaExcluido"')['n'],0)
            rows=all_rows(c,'SELECT "IdAssistenciaTecnica","Mes","Ano" FROM public."CobrancaAssistenciaExcluida"')
            self.assertEqual(rows,[{'IdAssistenciaTecnica':2,'Mes':11,'Ano':2026}])
        self.assertEqual(services.project_charges(1,2027)['Novas'],2)

    def test_any_paid_charge_blocks_whole_period_including_hidden_payments(self):
        for month, visible in ((12, True), (11, False)):
            with self.subTest(visible=visible):
                self.new_charge(month=month)
                self.new_charge(business=2, month=month, paid=True, active=visible)
                with transaction() as c:
                    before = all_rows(c, 'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"')
                status, result = self.request('DELETE', f'/cobrancas/periodo?mes={month}&ano=2026', self.master,
                                              {'confirmacaoPeriodo': f'{month:02d}/2026'})
                self.assertEqual(status, 409)
                self.assertIn('paga(s)', result['erro'])
                with transaction() as c:
                    self.assertEqual(before, all_rows(c, 'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"'))
                    self.assertEqual(one(c, 'SELECT COUNT(*) AS n FROM public."PeriodoCobrancaExcluido"')['n'], 0)

    def test_period_delete_requires_master_valid_period_and_explicit_confirmation(self):
        self.new_charge()
        path = '/cobrancas/periodo?mes=12&ano=2026'
        self.assertEqual(self.request('DELETE', path, data={'confirmacaoPeriodo': '12/2026'})[0], 401)
        self.assertEqual(self.request('DELETE', path, self.common, {'confirmacaoPeriodo': '12/2026'})[0], 403)
        for confirmation in ('', '11/2026', '12/2027'):
            self.assertEqual(self.request('DELETE', path, self.master, {'confirmacaoPeriodo': confirmation})[0], 400)
        for query in ('mes=0&ano=2026', 'mes=12&ano=1999', 'mes=x&ano=2026'):
            self.assertEqual(self.request('DELETE', '/cobrancas/periodo?' + query, self.master,
                                         {'confirmacaoPeriodo': '12/2026'})[0], 400)
        self.assertEqual(self.request('DELETE', '/cobrancas/periodo?mes=11&ano=2026', self.master,
                                     {'confirmacaoPeriodo': '11/2026'})[0], 409)
        self.assertEqual(len(services.charges(12, 2026)), 1)

    def test_selected_delete_removes_only_selected_unpaid_charges(self):
        target = self.new_charge()
        unpaid = self.new_charge(business=2)
        paid = self.new_charge(business=3, paid=True)
        another_month = self.new_charge(month=11)
        status, result = self.request('DELETE', '/cobrancas/selecionadas?mes=12&ano=2026', self.master,
                                      {'ids': [target], 'confirmacaoPeriodo': '12/2026'})
        self.assertEqual((status, result['excluidas']), (200, 1))
        with transaction() as c:
            self.assertEqual({r['Id'] for r in all_rows(c, 'SELECT "Id" FROM public."CobrancaAssinatura"')},
                             {unpaid, paid, another_month})
            self.assertEqual(one(c, 'SELECT COUNT(*) AS n FROM public."CobrancaAssistenciaExcluida"')['n'], 1)
            self.assertEqual(one(c, 'SELECT COUNT(*) AS n FROM public."PeriodoCobrancaExcluido"')['n'], 0)
        self.assertTrue(services.charge(paid)['Paga'])
        self.assertEqual(self.request('GET', f'/cobrancas/{target}', self.master)[0], 404)
        self.assertEqual(self.request('PUT', f'/cobrancas/{target}/pagamento', self.master,
                                     {'paga': True, 'dataPagamento': '2026-12-08'})[0], 404)
        # A exclusão total permanece bloqueada pela cobrança paga remanescente.
        self.assertEqual(self.request('DELETE', '/cobrancas/periodo?mes=12&ano=2026', self.master,
                                     {'confirmacaoPeriodo': '12/2026'})[0], 409)

    def test_selected_paid_charge_rolls_back_entire_selection(self):
        unpaid, paid = self.new_charge(), self.new_charge(business=2, paid=True)
        status, result = self.request('DELETE', '/cobrancas/selecionadas?mes=12&ano=2026', self.master,
                                      {'ids': [unpaid, paid], 'confirmacaoPeriodo': '12/2026'})
        self.assertEqual(status, 409)
        self.assertIn('Nenhuma cobrança foi excluída', result['erro'])
        self.assertEqual(len(services.charges(12, 2026)), 2)
        with transaction() as c:
            self.assertEqual(one(c, 'SELECT COUNT(*) AS n FROM public."CobrancaAssistenciaExcluida"')['n'], 0)

    def test_selected_delete_requires_master_explicit_confirmation_and_valid_ids(self):
        target = self.new_charge()
        path = '/cobrancas/selecionadas?mes=12&ano=2026'
        body = {'ids': [target], 'confirmacaoPeriodo': '12/2026'}
        self.assertEqual(self.request('DELETE', path, data=body)[0], 401)
        self.assertEqual(self.request('DELETE', path, self.common, body)[0], 403)
        with patch('auth.principal', return_value={'kind': 'tenant', 'master': True}):
            self.assertEqual(self.request('DELETE', path, 'tenant', body)[0], 403)
        for ids in (None, [], 'todos', [target, target], [True], ['1'], [1.0], [0], [-1], [2147483648], [{}]):
            self.assertEqual(self.request('DELETE', path, self.master,
                                         {'ids': ids, 'confirmacaoPeriodo': '12/2026'})[0], 400)
        self.assertEqual(self.request('DELETE', path, self.master,
                                     {'ids': [target], 'confirmacaoPeriodo': '11/2026'})[0], 400)
        self.assertEqual(len(services.charges(12, 2026)), 1)

    def test_selected_delete_rejects_missing_inactive_or_other_period_without_partial_delete(self):
        target = self.new_charge()
        hidden = self.new_charge(business=2, active=False)
        other_period = self.new_charge(month=11)
        for other in (999999, hidden, other_period):
            self.assertEqual(self.request('DELETE', '/cobrancas/selecionadas?mes=12&ano=2026', self.master,
                                         {'ids': [target, other], 'confirmacaoPeriodo': '12/2026'})[0], 409)
            self.assertEqual(services.charge(target)['Id'], target)
        with transaction() as c:
            self.assertEqual(one(c, 'SELECT COUNT(*) AS n FROM public."CobrancaAssistenciaExcluida"')['n'], 0)

    def test_selected_delete_blocks_only_that_assistance_and_competence(self):
        target = self.new_charge()
        paid = self.new_charge(business=2, paid=True)
        services.delete_selected_charges({'master': True}, 12, 2026,
                                        {'ids': [target], 'confirmacaoPeriodo': '12/2026'})
        with transaction() as c:
            execute(c, 'UPDATE public."AssistenciaTecnica" SET "Ativo"=TRUE WHERE "Id"=3')
        projection = services.project_charges(12, 2026)
        self.assertEqual((projection['Novas'], projection['Total']), (1, 2))
        self.assertFalse(projection['PeriodoExcluido'])
        self.assertEqual(services.generate_charges(12, 2026)['geradas'], 1)
        self.assertEqual({r['AssistenciaId'] for r in services.charges(12, 2026)}, {2, 3})
        self.assertTrue(services.charge(paid)['Paga'])
        old = self.new_charge(month=11)
        self.assertEqual(self.request('PUT', f'/cobrancas/{old}', self.master,
                                     {'mes': 12, 'ano': 2026, 'valor': '100'})[0], 409)
        self.assertEqual(services.generate_charges(1, 2027)['geradas'], 3)

    def test_payment_during_selected_delete_preserves_the_entire_selection(self):
        target, another = self.new_charge(), self.new_charge(business=2)
        started = Event()
        def remove():
            started.set()
            try:
                services.delete_selected_charges({'master': True}, 12, 2026,
                                                {'ids': [target, another], 'confirmacaoPeriodo': '12/2026'})
            except services.RuleError as error:
                return error.status
        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction() as c:
                execute(c, '''UPDATE public."CobrancaAssinatura" SET "Paga"=TRUE,"DataPagamento"=DATE '2026-12-08'
                    WHERE "Id"=%s''', (target,))
                pending = pool.submit(remove)
                self.assertTrue(started.wait(5))
            self.assertEqual(pending.result(timeout=10), 409)
        self.assertEqual(len(services.charges(12, 2026)), 2)

    def test_selected_delete_racing_generation_cannot_recreate_deleted_charge(self):
        services.generate_charges(12, 2026)
        target = services.charges(12, 2026)[0]
        with ThreadPoolExecutor(max_workers=2) as pool:
            generating = pool.submit(services.generate_charges, 12, 2026)
            deleting = pool.submit(services.delete_selected_charges, {'master': True}, 12, 2026,
                                   {'ids': [target['Id']], 'confirmacaoPeriodo': '12/2026'})
            generating.result(timeout=10)
            self.assertEqual(deleting.result(timeout=10)['excluidas'], 1)
        self.assertEqual(services.generate_charges(12, 2026)['geradas'], 0)
        remaining = services.charges(12, 2026)
        self.assertEqual(len(remaining), 1)
        self.assertNotEqual(remaining[0]['Id'], target['Id'])

    def test_payment_committed_during_period_delete_blocks_every_deletion(self):
        charge = self.new_charge()
        self.new_charge(business=2)
        started = Event()
        def remove():
            started.set()
            try:
                services.delete_charge_period({'master': True}, 12, 2026, {'confirmacaoPeriodo': '12/2026'})
            except services.RuleError as error:
                return error.status
        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction() as c:
                execute(c, '''UPDATE public."CobrancaAssinatura" SET "Paga"=TRUE,"DataPagamento"=DATE '2026-12-08'
                    WHERE "Id"=%s''', (charge,))
                pending = pool.submit(remove)
                self.assertTrue(started.wait(5))
            self.assertEqual(pending.result(timeout=10), 409)
        self.assertEqual(len(services.charges(12, 2026)), 2)
        self.assertTrue(services.charge(charge)['Paga'])

    def test_generation_racing_period_delete_is_serialized_and_can_regenerate(self):
        services.generate_charges(12,2026)
        old_ids={row['Id'] for row in services.charges(12,2026)}
        with ThreadPoolExecutor(max_workers=2) as pool:
            generating=pool.submit(services.generate_charges,12,2026)
            deleting=pool.submit(services.delete_charge_period,{'master':True},12,2026,{'confirmacaoPeriodo':'12/2026'})
            self.assertIn(generating.result(timeout=10)['geradas'],(0,2))
            self.assertEqual(deleting.result(timeout=10)['excluidas'],2)
        self.assertIn(len(services.charges(12,2026)),(0,2))
        services.generate_charges(12,2026)
        rows=services.charges(12,2026)
        self.assertEqual(len(rows),2)
        self.assertEqual(len({row['AssistenciaId'] for row in rows}),2)
        self.assertTrue(old_ids.isdisjoint(row['Id'] for row in rows))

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
        # A projeção não passa pelo gerador automático, inclusive no fechamento.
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

    def test_manual_generation_is_respected_by_cron_and_rolls_to_next_year(self):
        self.new_charge(month=1,year=2027,value='77.50')
        result=generate_due_charges(date(2026,12,31))
        self.assertEqual((result['mes'],result['ano'],result['geradas']),(1,2027,1))
        self.assertEqual(generate_due_charges(date(2026,12,31))['geradas'],0)
        self.assertEqual(sorted(row['Valor'] for row in services.charges(1,2027)),[Decimal('77.50'),Decimal('250')])
        self.assertTrue(all(row['DataVencimento']=='2027-01-15' for row in services.charges(1,2027)))

    def test_ordinary_projection_details_match_totals_and_exclude_historical_avulsas(self):
        self.new_charge(value='75.50')
        self.legacy_ad_hoc(1,self.ad_hoc_data())
        result=services.project_charges(12,2026)
        rows=result['Cobrancas']
        self.assertEqual((result['Emitidas'],result['Novas'],result['Total']),(1,1,2))
        self.assertEqual(sum(row['Valor'] for row in rows),result['ValorTotal'])
        self.assertEqual(sum(row['Valor'] for row in rows if not row['Emitida']),result['ValorAGerar'])
        self.assertTrue(all(row['DataVencimento']=='2026-12-15' for row in rows))
        self.assertEqual([(row['Assistencia'],row['Emitida']) for row in rows],[('Alfa',True),('Beta',False)])
