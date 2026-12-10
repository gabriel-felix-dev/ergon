"""Integração real com PostgreSQL descartável: isolamento, perfis e regras da operação."""
import os
from datetime import date, datetime, timezone
from decimal import Decimal
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from urllib.parse import urlparse

import app as api_app
import auth
import db
from db import execute, one, transaction

PASSWORD = 'Teste1!a'


class TenantSystemTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        url = urlparse(os.environ.get('DATABASE_URL', ''))
        if url.path != '/ergon_tenant_test' or url.hostname not in ('127.0.0.1', 'localhost'):
            raise RuntimeError('Use somente PostgreSQL LOCAL descartável ergon_tenant_test')
        cls.digest = auth.password_hash(PASSWORD)

    def setUp(self):
        self.client = api_app.app.test_client()
        self.sent = []
        self.notifications = []
        for name, target in (('send_link', self.sent), ('send_message', self.notifications)):
            p = patch.object(api_app, name, side_effect=lambda *args, target=target: target.append(args))
            p.start(); self.addCleanup(p.stop)
        with transaction() as c:
            execute(c, '''TRUNCATE public."PeriodoCobrancaExcluido",public."AssistenciaTecnica",public."Administrador",public."PlanoAssinatura",public."ClienteConta" RESTART IDENTITY CASCADE''')
            execute(c, '''INSERT INTO public."PlanoAssinatura" ("Nome","ValorMensal","Categoria") VALUES ('Premium',500,'Premium'),('Básico',300,'Basico')''')
            for i in (1,2):
                execute(c, '''INSERT INTO public."AssistenciaTecnica" ("Nome","Documento","Email","Telefone","Endereco","IdPlanoAssinatura")
                    VALUES (%s,%s,%s,'11999999999','Rua Teste',%s)''', (f'Oficina {i}', f'doc-{i}', f'oficina{i}@test.local', i))
            for tenant, name, role in ((1,'gerente1','Gerente'),(2,'gerente2','Gerente'),(1,'tecnico1','Tecnico'),(1,'tecnico2','Tecnico')):
                execute(c, '''INSERT INTO public."GerenteAssistencia" ("IdAssistenciaTecnica","Nome","Email","Celular","SenhaHash","Tipo","Cpf")
                    VALUES (%s,%s,%s,'11999999999',%s,%s,'52998224725')''', (tenant,name,f'{name}@test.local',self.digest,role))
            execute(c, '''INSERT INTO public."Administrador" ("Nome","Email","Celular","SenhaHash","Master","Tipo") VALUES ('Master','master@test.local','11999999999',%s,TRUE,'Master')''', (self.digest,))
        self.manager = self.login('gerente1')
        self.other = self.login('gerente2')
        self.tech = self.login('tecnico1')
        self.tech2 = self.login('tecnico2')

    def req(self, method, path, token=None, data=None, expected=None):
        result = self.client.open('/api' + path, method=method, json=data, headers={'Authorization':f'Bearer {token}'} if token else {})
        value = result.get_json(silent=True)
        if expected is not None:
            self.assertEqual(result.status_code, expected, value)
        return result.status_code, value

    def login(self, name):
        return self.req('POST','/auth/login',data={'area':'assistencia','email':f'{name}@test.local','senha':PASSWORD},expected=200)[1]['token']

    def order(self, token=None, **overrides):
        data = {'cliente':{'nome':'Cliente Teste','email':'cliente@test.local','confirmacaoEmail':'cliente@test.local','celular':'11999999999'},
                'dispositivo':{'marca':'Marca','modelo':'Modelo','tipo':'Notebook'},'IdResponsavel':3,
                'Diagnostico':'Não liga','ValorMaoObra':'100.00','ValorPeca':'0','DataRecebimento':'2026-12-01','DataPrevista':'2026-12-09'}
        data.update(overrides)
        return self.req('POST','/operacao/os',token or self.manager,data,201)[1]

    def test_tenant_and_admin_boundaries(self):
        order = self.order()
        oid = order['Id']
        for method, suffix, payload in [('GET','',None),('PUT','',{'Diagnostico':'invadido'}),('DELETE','',None),('POST','/pagamento',{'data':'2026-12-05','forma':'Pix'})]:
            self.req(method,f'/operacao/os/{oid}{suffix}',self.other,payload,404)
        self.req('GET','/assistencias',self.manager,expected=403)
        self.req('GET','/resumo',self.tech,expected=403)
        admin = self.req('POST','/auth/login',data={'email':'master@test.local','senha':PASSWORD},expected=200)[1]['token']
        self.req('GET','/operacao/os',admin,expected=403)
        self.req('GET','/operacao/os',expected=401)
        self.req('GET',f'/operacao/os/{oid}',self.tech,expected=200)
        self.req('GET',f'/operacao/os/{oid}',self.tech2,expected=404)
        self.req('PUT',f'/operacao/os/{oid}',self.tech,{'IdResponsavel':4},403)
        # Identifique por ID mesmo quando dois funcionários têm o mesmo nome.
        with transaction() as c:
            execute(c, '''UPDATE public."GerenteAssistencia" SET "Nome"='gerente1' WHERE "Id"=4''')
        summary = self.req('GET','/operacao/resumo',self.manager,expected=200)[1]
        self.assertEqual({r['Id'] for r in summary['porResponsavel']},{1,3,4})
        self.assertEqual(sum(r['Quantidade'] for r in summary['porResponsavel']),1)
        technical_summary = self.req('GET','/operacao/resumo',self.tech,expected=200)[1]
        self.assertEqual([r['Id'] for r in technical_summary['porResponsavel']],[3])

    def test_cross_tenant_foreign_keys_and_rollback(self):
        order = self.order()
        self.req('POST','/operacao/os',self.other,{**order,'IdCliente':order['IdCliente'],'IdDispositivo':order['IdDispositivo'],'IdResponsavel':2},400)
        self.req('POST','/operacao/dispositivos',self.other,{'IdCliente':order['IdCliente'],'Marca':'X','Modelo':'Y','Tipo':'Z'},400)
        with transaction() as c:
            self.assertEqual(one(c,'SELECT COUNT(*) AS n FROM public."OrdemServico"')['n'],1)

    def test_atomic_creation_and_first_password(self):
        bad = {'cliente':{'nome':'X','email':'novo@test.local','confirmacaoEmail':'novo@test.local','celular':'11999999999'},
               'dispositivo':{'marca':'X','modelo':'Y','tipo':'Notebook'},'IdResponsavel':2,'Diagnostico':'x','ValorMaoObra':'10',
               'ValorPeca':'0','DataRecebimento':'2026-12-01','DataPrevista':'2026-12-05'}
        self.req('POST','/operacao/os',self.manager,bad,400)
        with transaction() as c:
            self.assertEqual(one(c,'SELECT COUNT(*) AS n FROM public."ClienteConta"')['n'],0)
        order = self.order()
        token = self.sent[-1][2]
        self.req('POST',f'/auth/redefinir/{token}',data={'senha':PASSWORD,'confirmacaoSenha':PASSWORD},expected=200)
        self.req('POST',f'/auth/redefinir/{token}',data={'senha':PASSWORD,'confirmacaoSenha':PASSWORD},expected=404)
        client = self.login('cliente')
        self.req('GET',f'/operacao/os/{order["Id"]}',client,expected=200)
        self.req('PUT',f'/operacao/os/{order["Id"]}',client,{'Status':'Cancelada'},403)
        self.req('GET','/operacao/pecas',client,expected=403)
        self.req('DELETE','/operacao/perfil',client,{'senha':PASSWORD},409)
        # Outro cliente da mesma assistência não vê os dispositivos ou OSs deste.
        with transaction() as c:
            account = one(c, '''INSERT INTO public."ClienteConta" ("Email","SenhaHash") VALUES ('outro@test.local',%s) RETURNING "Id"''',(self.digest,))
            execute(c, '''INSERT INTO public."ClienteAssistencia" ("IdAssistenciaTecnica","IdConta","Nome","Celular") VALUES (1,%s,'Outro','11999999999')''',(account['Id'],))
        other_client = self.login('outro')
        self.req('GET',f'/operacao/os/{order["Id"]}',other_client,expected=404)
        self.req('GET',f'/operacao/dispositivos/{order["IdDispositivo"]}',other_client,expected=404)

    def test_payment_is_idempotent_and_generates_revenue(self):
        order = self.order()
        self.req('POST',f'/operacao/os/{order["Id"]}/pagamento',self.manager,{'data':'2026-12-05','forma':'Pix'},409)
        self.req('PUT',f'/operacao/os/{order["Id"]}',self.manager,{'Status':'Paga'},400)
        self.req('PUT',f'/operacao/os/{order["Id"]}',self.manager,{'Status':'Concluída'},200)
        self.assertEqual(len(self.notifications),1)
        for expected in (200,409):
            self.req('POST',f'/operacao/os/{order["Id"]}/pagamento',self.tech,{'data':'2026-12-05','forma':'Pix'},expected)
        revenues = self.req('GET','/operacao/receitas?mes=12&ano=2026',self.manager,expected=200)[1]
        self.assertEqual(len(revenues),1)
        self.assertEqual(revenues[0]['Valor'],'100.00')
        self.req('DELETE',f'/operacao/receitas/{revenues[0]["Id"]}',self.manager,expected=409)
        self.req('PUT',f'/operacao/os/{order["Id"]}',self.manager,{'ValorMaoObra':'0'},409)

    def test_paid_order_manager_can_edit_information_without_changing_payment(self):
        order = self.order()
        path = f'/operacao/os/{order["Id"]}'
        self.req('PUT',path,self.manager,{'Status':'Concluída'},200)
        self.req('POST',path+'/pagamento',self.manager,{'data':'2026-12-08','forma':'Pix'},200)
        before = self.req('GET',path,self.manager,expected=200)[1]
        self.req('PUT',path,self.tech,{'Diagnostico':'Alteração de técnico'},403)
        self.req('PUT',path,self.other,{'Diagnostico':'Outra assistência'},404)
        for status in ('Em aberto','Concluída','Cancelada'):
            self.req('PUT',path,self.manager,{'Status':status},409)
        self.req('PUT',path,self.manager,{'Pagamento':{'Valor':'101.00'}},409)
        edited = self.req('PUT',path,self.manager,{'Diagnostico':'Diagnóstico corrigido','IdResponsavel':4,'DataPrevista':'2026-12-15'},200)[1]
        self.assertEqual(edited['Diagnostico'],'Diagnóstico corrigido')
        self.assertEqual(edited['IdResponsavel'],4)
        self.assertEqual(edited['DataConclusao'],before['DataConclusao'])
        client = self.req('POST','/operacao/clientes',self.manager,{'nome':'Cliente corrigido','email':'corrigido@test.local','confirmacaoEmail':'corrigido@test.local','celular':'11999999999'},201)[1]
        device = self.req('POST','/operacao/dispositivos',self.manager,{'IdCliente':client['Id'],'Marca':'Outra marca','Modelo':'Outro modelo','Tipo':'Notebook'},201)[1]
        self.req('PUT',path,self.manager,{'IdCliente':client['Id'],'IdDispositivo':device['Id'],'DataConclusao':'2026-12-07'},200)
        after = self.req('GET',path,self.manager,expected=200)[1]
        self.assertEqual(after['Status'],'Paga')
        self.assertEqual(after['IdCliente'],client['Id'])
        self.assertEqual(after['DataConclusao'],'2026-12-07')
        self.assertEqual(after['Pagamento'],before['Pagamento'])
        self.assertEqual(len(self.notifications),2)  # Conclusão e pagamento, sem novo aviso de status.

    def test_paid_order_values_must_balance_and_stock_changes_are_atomic(self):
        def piece(name,price):
            return self.req('POST','/operacao/pecas',self.manager,{'Nome':name,'Marca':'X','Modelo':'Y','Quantidade':10,'ValorUnitario':price},201)[1]['Id']
        a,b = piece('Tela paga','20'),piece('Cabo pago','10')
        order = self.order(Pecas=[{'IdPeca':a,'Quantidade':2}],ValorMaoObra='60')
        path = f'/operacao/os/{order["Id"]}'
        self.req('PUT',path,self.manager,{'Status':'Concluída'},200)
        self.req('POST',path+'/pagamento',self.manager,{'data':'2026-12-08','forma':'Pix'},200)
        payment = self.req('GET',path,self.manager,expected=200)[1]['Pagamento']
        receipts = self.req('GET','/operacao/receitas?mes=12&ano=2026',self.manager,expected=200)[1]
        self.req('PUT',path,self.manager,{'Pecas':[{'IdPeca':a,'Quantidade':3}],'ValorMaoObra':'40'},200)
        self.assertEqual(self.req('GET',f'/operacao/pecas/{a}',self.manager,expected=200)[1]['Quantidade'],7)
        self.req('PUT',path,self.manager,{'Pecas':[{'IdPeca':b,'Quantidade':4}],'ValorMaoObra':'60'},200)
        for quantity in (3,5):
            self.req('PUT',path,self.manager,{'Pecas':[{'IdPeca':b,'Quantidade':quantity,'ValorUnitario':'0.01'}],'ValorPeca':'40','ValorMaoObra':'60'},409)
            self.assertEqual(self.req('GET',f'/operacao/pecas/{a}',self.manager,expected=200)[1]['Quantidade'],10)
            self.assertEqual(self.req('GET',f'/operacao/pecas/{b}',self.manager,expected=200)[1]['Quantidade'],6)
        after = self.req('GET',path,self.manager,expected=200)[1]
        self.assertEqual(after['ValorPeca'],'40.00')
        self.assertEqual(after['ValorMaoObra'],'60.00')
        self.assertEqual(after['Pagamento'],payment)
        self.assertEqual(self.req('GET','/operacao/receitas?mes=12&ano=2026',self.manager,expected=200)[1],receipts)
        self.req('POST',path+'/pagamento',self.manager,{'data':'2026-12-08','forma':'Pix'},409)

    def test_paid_order_uses_exact_cents_and_requires_registered_payment(self):
        piece = self.req('POST','/operacao/pecas',self.manager,{'Nome':'Centavos','Marca':'X','Modelo':'Y','Quantidade':10,'ValorUnitario':'0.10'},201)[1]['Id']
        order = self.order(Pecas=[{'IdPeca':piece,'Quantidade':3}],ValorMaoObra='0.70')
        path = f'/operacao/os/{order["Id"]}'
        self.req('PUT',path,self.manager,{'Status':'Concluída'},200)
        self.req('POST',path+'/pagamento',self.manager,{'data':'2026-12-08','forma':'Pix'},200)
        edited = self.req('PUT',path,self.manager,{'Pecas':[{'IdPeca':piece,'Quantidade':7}],'ValorMaoObra':'0.30'},200)[1]
        self.assertEqual(edited['ValorPeca'],'0.70')
        self.req('PUT',path,self.manager,{'Pecas':[{'IdPeca':piece,'Quantidade':8}],'ValorMaoObra':'0.30'},409)
        with transaction() as c:
            execute(c, '''DELETE FROM public."PagamentoOS" WHERE "IdOrdemServico"=%s''',(order['Id'],))
        self.req('PUT',path,self.manager,{'Diagnostico':'Sem pagamento para conferir'},409)

    def test_paid_order_legacy_unknown_piece_price_can_keep_historical_total(self):
        piece = self.req('POST','/operacao/pecas',self.manager,{'Nome':'Histórica','Marca':'X','Modelo':'Y','Quantidade':10,'ValorUnitario':'20'},201)[1]['Id']
        order = self.order(Pecas=[{'IdPeca':piece,'Quantidade':2}],ValorMaoObra='60')
        path = f'/operacao/os/{order["Id"]}'
        self.req('PUT',path,self.manager,{'Status':'Concluída'},200)
        self.req('POST',path+'/pagamento',self.manager,{'data':'2026-12-08','forma':'Pix'},200)
        with transaction() as c:
            execute(c, '''UPDATE public."OrdemServicoPeca" SET "ValorUnitario"=NULL WHERE "IdOrdemServico"=%s''',(order['Id'],))
        edited = self.req('PUT',path,self.manager,{'Diagnostico':'Histórico corrigido'},200)[1]
        self.assertEqual(edited['ValorPeca'],'40.00')
        self.assertIsNone(edited['Pecas'][0]['ValorUnitario'])
        self.assertEqual(self.req('GET',path,self.manager,expected=200)[1]['Pagamento']['Valor'],'100.00')

    def test_service_catalog_permissions_and_tenant_boundaries(self):
        data={'Nome':'Limpeza','Descricao':'Limpeza interna','ValorUnitario':'25.50'}
        service=self.req('POST','/operacao/servicos',self.manager,data,201)[1]
        self.assertNotIn('Quantidade',service)
        self.req('GET','/operacao/servicos',self.tech,expected=200)
        self.req('POST','/operacao/servicos',self.tech,data,403)
        self.req('PUT',f'/operacao/servicos/{service["Id"]}',self.tech,{'Nome':'Negado'},403)
        self.req('DELETE',f'/operacao/servicos/{service["Id"]}',self.tech,expected=403)
        self.req('GET',f'/operacao/servicos/{service["Id"]}',self.other,expected=404)
        self.req('PUT',f'/operacao/servicos/{service["Id"]}',self.other,data,404)
        self.req('POST','/operacao/servicos',self.other,data,201)  # Também no Básico.
        for invalid in ('-1','0.001','NaN',None):
            self.req('PUT',f'/operacao/servicos/{service["Id"]}',self.manager,{'ValorUnitario':invalid},400)
        self.order()
        self.req('POST',f'/auth/redefinir/{self.sent[-1][2]}',data={'senha':PASSWORD,'confirmacaoSenha':PASSWORD},expected=200)
        self.req('GET','/operacao/servicos',self.login('cliente'),expected=403)

    def test_services_add_to_parts_and_labor_and_keep_historical_prices(self):
        def service(name,price,token=None):
            return self.req('POST','/operacao/servicos',token or self.manager,{'Nome':name,'Descricao':'Atividade','ValorUnitario':price},201)[1]['Id']
        a,b=service('Limpeza','19.90'),service('Configuração','30.10')
        part=self.req('POST','/operacao/pecas',self.manager,{'Nome':'Cabo','Marca':'X','Modelo':'Y','Quantidade':10,'ValorUnitario':'5'},201)[1]['Id']
        order=self.order(Servicos=[{'IdServico':a,'ValorUnitario':'999'},{'IdServico':b}],Pecas=[{'IdPeca':part,'Quantidade':2}],ValorMaoObra='100',ValorServico='0.01')
        self.assertEqual(order['ValorServico'],'50.00')
        self.assertEqual(order['ValorMaoObra'],'100.00')
        self.assertEqual(order['ValorPeca'],'10.00')
        path=f'/operacao/os/{order["Id"]}'
        self.req('PUT',f'/operacao/servicos/{a}',self.manager,{'ValorUnitario':'40'},200)
        edited=self.req('PUT',path,self.manager,{'Diagnostico':'Preço histórico'},200)[1]
        self.assertEqual(edited['Servicos'][0]['ValorUnitario'],'19.90')
        self.req('PUT',path,self.manager,{'Servicos':[{'IdServico':a},{'IdServico':a}]},400)
        foreign=service('Outra assistência','10',self.other)
        self.req('PUT',path,self.manager,{'Servicos':[{'IdServico':foreign}]},400)
        self.req('DELETE',f'/operacao/servicos/{a}',self.manager,expected=409)
        edited=self.req('PUT',path,self.manager,{'Servicos':[{'IdServico':a}]},200)[1]
        self.assertEqual(edited['ValorServico'],'19.90')
        self.req('DELETE',f'/operacao/servicos/{b}',self.manager,expected=200)
        self.req('PUT',path,self.manager,{'Servicos':[{'IdServico':b}]},400)
        another=self.order(cliente={'nome':'Outro','email':'outro-servico@test.local','confirmacaoEmail':'outro-servico@test.local','celular':'11999999999'},Servicos=[{'IdServico':a}],ValorMaoObra='0')
        self.assertEqual(another['ValorServico'],'40.00')

    def test_services_payment_and_paid_edits_preserve_the_received_total(self):
        def service(name,price):
            return self.req('POST','/operacao/servicos',self.manager,{'Nome':name,'Descricao':'Atividade','ValorUnitario':price},201)[1]['Id']
        a,b=service('Serviço A','20'),service('Serviço B','30')
        order=self.order(Servicos=[{'IdServico':a}],ValorMaoObra='80')
        path=f'/operacao/os/{order["Id"]}'
        self.req('PUT',path,self.manager,{'Status':'Concluída'},200)
        self.req('POST',path+'/pagamento',self.manager,{'data':'2026-12-08','forma':'Pix'},200)
        payment=self.req('GET',path,self.manager,expected=200)[1]['Pagamento']
        self.assertEqual(payment['Valor'],'100.00')
        self.req('PUT',path,self.manager,{'Servicos':[{'IdServico':a},{'IdServico':b}],'ValorMaoObra':'50'},200)
        self.req('PUT',path,self.manager,{'Servicos':[{'IdServico':a}],'ValorMaoObra':'50'},409)
        edited=self.req('PUT',path,self.manager,{'Servicos':[],'ValorMaoObra':'100'},200)[1]
        self.assertEqual(edited['ValorServico'],'0.00')
        self.assertEqual(edited['Servicos'],[])
        after=self.req('GET',path,self.manager,expected=200)[1]
        self.assertEqual(after['Status'],'Paga');self.assertEqual(after['Pagamento'],payment)
        self.assertEqual(self.req('GET','/operacao/receitas?mes=12&ano=2026',self.manager,expected=200)[1][0]['Valor'],'100.00')

    def test_services_are_included_in_reminders_and_total_limit(self):
        service=self.req('POST','/operacao/servicos',self.manager,{'Nome':'Serviço','Descricao':'Atividade','ValorUnitario':'25'},201)[1]['Id']
        order=self.order(Servicos=[{'IdServico':service}],ValorMaoObra='75')
        path=f'/operacao/os/{order["Id"]}'
        self.req('PUT',path,self.manager,{'Status':'Concluída'},200)
        reminder=f'/operacao/clientes/{order["IdCliente"]}/lembrete'
        preview=self.req('GET',reminder,self.manager,expected=200)[1]
        self.assertEqual(preview['ordens'][0]['ValorServico'],'25.00')
        self.req('POST',reminder,self.manager,{'osIds':[order['Id']]},200)
        self.assertIn('R$ 100,00',self.notifications[-1][2])
        self.req('PUT',f'/operacao/servicos/{service}',self.manager,{'ValorUnitario':'9999999999.99'},200)
        self.req('POST','/operacao/os',self.manager,{'IdCliente':order['IdCliente'],'IdDispositivo':order['IdDispositivo'],'IdResponsavel':3,'Diagnostico':'Limite','DataRecebimento':'2026-12-01','DataPrevista':'2026-12-09','Servicos':[{'IdServico':service}],'ValorMaoObra':'1'},400)

    def test_request_revision_detects_edits_and_replies_without_leaking_other_scopes(self):
        path='/operacao/solicitacoes/sincronizacao'
        version=lambda token:self.req('GET',path,token,expected=200)[1]['versao']
        original=version(self.manager);other=version(self.other);second=version(self.tech2)
        self.assertEqual(original,version(self.manager))
        request=self.req('POST','/operacao/solicitacoes',self.tech,{'Assunto':'Revisão','Descricao':'Teste'},201)[1]
        created=version(self.manager);self.assertNotEqual(original,created)
        self.assertEqual(other,version(self.other));self.assertEqual(second,version(self.tech2))
        self.req('POST',f'/operacao/solicitacoes/{request["Id"]}/respostas',self.manager,{'mensagem':'Mensagem'},201)
        replied=version(self.manager);self.assertNotEqual(created,replied)
        self.req('PUT',f'/operacao/solicitacoes/{request["Id"]}',self.manager,{'Status':'Em andamento'},200)
        changed=version(self.manager);self.assertNotEqual(replied,changed)
        self.req('PUT',f'/operacao/solicitacoes/{request["Id"]}',self.manager,{'Descricao':'Texto corrigido'},200)
        self.assertNotEqual(changed,version(self.manager))
        self.assertEqual(other,version(self.other));self.assertEqual(second,version(self.tech2))
        self.assertEqual(set(self.req('GET',path,self.manager,expected=200)[1]),{'versao'})

    def test_basic_plan_and_role_permissions(self):
        for resource in ('receitas','despesas','fornecedores','dashboard'):
            self.req('GET',f'/operacao/{resource}',self.other,expected=403)
        self.req('POST','/operacao/chat',self.other,{'mensagem':'OS abertas'},403)
        self.req('POST','/operacao/pecas',self.tech,{'Nome':'X'},403)
        self.req('GET','/operacao/clientes',self.tech,expected=403)
        self.req('POST','/operacao/convites',self.other,{'email':'outro@test.local','tipo':'Gerente'},409)
        for i in range(5):
            email=f'techbasic{i}@test.local'
            self.req('POST','/operacao/convites',self.other,{'email':email,'tipo':'Tecnico'},201)
            token=self.sent[-1][2]
            self.req('POST',f'/convites/{token}/aceitar',data={'nome':email,'email':email,'confirmacaoEmail':email,'celular':'11999999999','senha':PASSWORD,'confirmacaoSenha':PASSWORD},expected=201)
        self.req('POST','/operacao/convites',self.other,{'email':'sexto@test.local','tipo':'Tecnico'},409)

    def test_manager_invitation_requires_cpf_and_can_be_corrected(self):
        email = 'novo-gerente@test.local'
        self.req('POST', '/operacao/convites', self.manager, {'email': email, 'tipo': 'Gerente'}, 201)
        token = self.sent[-1][2]
        self.assertEqual(self.req('GET', f'/convites/{token}', expected=200)[1]['Tipo'], 'Gerente')
        payload = {'nome': 'Novo Gerente', 'email': email, 'confirmacaoEmail': email,
                   'celular': '11999999999', 'senha': PASSWORD, 'confirmacaoSenha': PASSWORD}
        for value, message in ((None, 'Informe o CPF do gerente'), ('11111111111', 'CPF do gerente inválido')):
            with self.subTest(cpf=value):
                error = self.req('POST', f'/convites/{token}/aceitar', data={**payload, 'cpf': value}, expected=400)[1]
                self.assertEqual(error['erro'], message)
                self.req('GET', f'/convites/{token}', expected=200)
        self.req('POST', f'/convites/{token}/aceitar', data={**payload, 'cpf': '529.982.247-25'}, expected=201)
        self.req('GET', f'/convites/{token}', expected=404)
        with transaction() as c:
            self.assertEqual(one(c, 'SELECT "Cpf" FROM public."GerenteAssistencia" WHERE "Email"=%s', (email,))['Cpf'], '52998224725')

    def test_employee_pending_work_and_last_manager(self):
        self.req('DELETE','/operacao/perfil',self.manager,{'senha':PASSWORD},409)
        order=self.order()
        self.req('DELETE','/operacao/usuarios/3',self.manager,expected=409)
        self.req('PUT','/operacao/os/'+str(order['Id']),self.manager,{'Status':'Cancelada'},200)
        self.req('DELETE','/operacao/usuarios/3',self.manager,expected=200)
        self.req('GET','/auth/me',self.tech,expected=401)

    def test_requests_and_replies_are_scoped(self):
        request=self.req('POST','/operacao/solicitacoes',self.tech,{'Assunto':'Peça necessária','Descricao':'Preciso de tela','DescricaoPeca':'Tela'},201)[1]
        rid=request['Id']
        self.req('POST',f'/operacao/solicitacoes/{rid}/respostas',self.other,{'mensagem':'invasão'},404)
        self.req('GET',f'/operacao/solicitacoes/{rid}',self.tech2,expected=404)
        summary=self.req('GET','/operacao/resumo',self.manager,expected=200)[1]
        self.assertEqual(summary['novasSolicitacoes'],1)
        self.req('POST',f'/operacao/solicitacoes/{rid}/respostas',self.manager,{'mensagem':'Vou comprar'},201)
        self.assertEqual(self.req('GET','/operacao/resumo',self.tech,expected=200)[1]['atualizadasSolicitacoes'],1)
        self.req('POST',f'/operacao/solicitacoes/{rid}/respostas',self.tech,{'mensagem':'Preciso de duas telas'},201)
        summary = self.req('GET','/operacao/resumo',self.manager,expected=200)[1]
        self.assertEqual(summary['novasSolicitacoes'],0)
        self.assertEqual(summary['atualizadasSolicitacoes'],1)
        self.assertEqual(self.req('GET','/operacao/resumo',self.tech,expected=200)[1]['atualizadasSolicitacoes'],0)
        self.assertEqual(self.req('GET','/operacao/resumo',self.other,expected=200)[1]['atualizadasSolicitacoes'],0)
        self.req('DELETE',f'/operacao/solicitacoes/{rid}',self.tech,expected=409)
        self.req('PUT',f'/operacao/solicitacoes/{rid}',self.tech,{'Status':'Concluída'},200)
        self.req('DELETE',f'/operacao/solicitacoes/{rid}',self.tech,expected=200)
        self.assertEqual(self.req('GET','/operacao/resumo',self.manager,expected=200)[1]['atualizadasSolicitacoes'],0)

    def test_request_starts_open_and_direct_reply_updates_manager(self):
        request = self.req('POST','/operacao/solicitacoes',self.manager,
                           {'Assunto':'Verificar aparelho','Descricao':'Confirme o diagnóstico','IdDestinatario':3,'Status':'Concluída'},201)[1]
        self.assertEqual(request['Status'],'Em aberto')
        self.assertFalse(request['DescricaoPeca'])
        rid = request['Id']
        self.assertEqual(self.req('GET','/operacao/resumo',self.tech,expected=200)[1]['novasSolicitacoes'],1)
        self.req('POST',f'/operacao/solicitacoes/{rid}/respostas',self.tech,{'mensagem':'Diagnóstico confirmado'},201)
        self.assertEqual(self.req('GET','/operacao/resumo',self.manager,expected=200)[1]['atualizadasSolicitacoes'],1)
        self.assertEqual(self.req('GET','/operacao/resumo',self.tech2,expected=200)[1]['atualizadasSolicitacoes'],0)
        self.req('POST',f'/operacao/solicitacoes/{rid}/respostas',self.manager,{'mensagem':'Obrigado'},201)
        self.assertEqual(self.req('GET','/operacao/resumo',self.manager,expected=200)[1]['atualizadasSolicitacoes'],0)

    def test_request_default_filter_includes_closed_and_history_remains_readable(self):
        done = self.req('POST','/operacao/solicitacoes',self.tech,{'Assunto':'Concluída','Descricao':'Teste'},201)[1]
        self.req('POST',f'/operacao/solicitacoes/{done["Id"]}/respostas',self.manager,{'mensagem':'Resolvido'},201)
        self.req('PUT',f'/operacao/solicitacoes/{done["Id"]}',self.manager,{'Status':'Concluída'},200)
        self.req('POST','/operacao/solicitacoes',self.tech,{'Assunto':'Aberta','Descricao':'Teste'},201)
        self.assertEqual(self.req('GET','/operacao/solicitacoes?pagina=1',self.tech,expected=200)[1]['total'],2)
        self.assertEqual(len(self.req('GET','/operacao/solicitacoes?status=abertas',self.tech,expected=200)[1]),1)
        self.req('POST',f'/operacao/solicitacoes/{done["Id"]}/respostas',self.tech,{'mensagem':'Nova'},409)
        detail = self.req('GET',f'/operacao/solicitacoes/{done["Id"]}',self.tech,expected=200)[1]
        self.assertEqual(detail['Respostas'][0]['Mensagem'],'Resolvido')

    def test_home_requests_are_scoped_and_follow_the_turn_to_reply(self):
        empty = self.req('GET','/operacao/resumo',self.manager,expected=200)[1]
        self.assertEqual(empty['solicitacoesRecentes'],[])
        self.assertIsNone(empty['proximaResposta'])
        old = self.req('POST','/operacao/solicitacoes',self.tech,{'Assunto':'Antiga','Descricao':'Peça'},201)[1]
        with transaction() as c:
            execute(c, '''UPDATE public."Solicitacao" SET "CriadoEm"=NOW()-INTERVAL '2 days' WHERE "Id"=%s''',(old['Id'],))
        outgoing = self.req('POST','/operacao/solicitacoes',self.manager,{'Assunto':'Para o técnico','Descricao':'Teste','IdDestinatario':3},201)[1]
        private = self.req('POST','/operacao/solicitacoes',self.manager,{'Assunto':'Outro técnico','Descricao':'Teste','IdDestinatario':4},201)[1]
        self.req('POST','/operacao/solicitacoes',self.other,{'Assunto':'Outra assistência','Descricao':'Segredo'},201)
        report = self.req('GET','/operacao/resumo',self.manager,expected=200)[1]
        self.assertEqual(report['aguardandoResposta'],1)
        self.assertEqual(report['proximaResposta']['Id'],old['Id'])
        self.assertEqual([r['Id'] for r in report['solicitacoesRecentes']],[private['Id'],outgoing['Id'],old['Id']])
        technical = self.req('GET','/operacao/resumo',self.tech,expected=200)[1]
        self.assertEqual({r['Id'] for r in technical['solicitacoesRecentes']},{old['Id'],outgoing['Id']})
        self.assertEqual(technical['aguardandoResposta'],1)
        listed = self.req('GET','/operacao/solicitacoes',self.manager,expected=200)[1]
        self.assertTrue(next(r for r in listed if r['Id']==old['Id'])['Nova'])
        self.req('POST',f'/operacao/solicitacoes/{old["Id"]}/respostas',self.manager,{'mensagem':'Qual modelo?'},201)
        report = self.req('GET','/operacao/resumo',self.manager,expected=200)[1]
        self.assertEqual(report['aguardandoResposta'],0)
        self.assertIsNone(report['proximaResposta'])
        self.req('POST',f'/operacao/solicitacoes/{old["Id"]}/respostas',self.tech,{'mensagem':'Modelo A'},201)
        report = self.req('GET','/operacao/resumo',self.manager,expected=200)[1]
        self.assertEqual(report['aguardandoResposta'],1)
        self.assertLess((datetime.now(timezone.utc)-datetime.fromisoformat(report['proximaResposta']['AguardandoDesde'])).total_seconds(),60)
        listed = self.req('GET','/operacao/solicitacoes?pagina=1',self.manager,expected=200)[1]['itens']
        updated = next(r for r in listed if r['Id']==old['Id'])
        self.assertFalse(updated['Nova']); self.assertTrue(updated['Atualizada'])
        self.req('PUT',f'/operacao/solicitacoes/{old["Id"]}',self.manager,{'Status':'Concluída'},200)
        self.assertEqual(self.req('GET','/operacao/resumo',self.manager,expected=200)[1]['aguardandoResposta'],0)
        for n in range(4):
            self.req('POST','/operacao/solicitacoes',self.tech,{'Assunto':f'Recente {n}','Descricao':'Teste'},201)
        report = self.req('GET','/operacao/resumo',self.manager,expected=200)[1]
        self.assertEqual([r['Assunto'] for r in report['solicitacoesRecentes']],['Recente 3','Recente 2','Recente 1'])

    def test_manager_can_record_only_own_subscription_payment_and_admin_sees_it(self):
        import services
        services.generate_charges(12,2026)
        charges = self.req('GET','/operacao/mensalidades',self.manager,expected=200)[1]
        other_charge = self.req('GET','/operacao/mensalidades',self.other,expected=200)[1][0]
        self.assertEqual(len(charges),1)
        charge = charges[0]
        self.assertEqual(charge['DataVencimento'], '2026-12-15')
        self.req('GET','/operacao/mensalidades',self.tech,expected=403)
        self.req('PUT',f'/operacao/mensalidades/{charge["Id"]}/pagamento',self.tech,{'dataPagamento':'2026-12-08'},403)
        self.req('PUT',f'/operacao/mensalidades/{other_charge["Id"]}/pagamento',self.manager,{'dataPagamento':'2026-12-08'},404)
        self.req('PUT',f'/operacao/mensalidades/{charge["Id"]}/pagamento',self.manager,{'dataPagamento':'inválida'},400)
        paid = self.req('PUT',f'/operacao/mensalidades/{charge["Id"]}/pagamento',self.manager,{'dataPagamento':'2026-12-08'},200)[1]
        self.assertTrue(paid['Paga'])
        master = self.req('POST','/auth/login',data={'area':'admin','email':'master@test.local','senha':PASSWORD},expected=200)[1]['token']
        admin_list = self.req('GET','/cobrancas?mes=12&ano=2026',master,expected=200)[1]
        self.assertTrue(next(r for r in admin_list if r['Id']==charge['Id'])['Paga'])
        self.req('PUT',f'/cobrancas/{charge["Id"]}/pagamento',master,{'paga':False},200)
        self.assertFalse(self.req('GET','/operacao/mensalidades',self.manager,expected=200)[1][0]['Paga'])
        self.req('PUT',f'/cobrancas/{charge["Id"]}/pagamento',master,{'paga':True,'dataPagamento':'2026-12-09'},200)
        listed = self.req('GET','/operacao/mensalidades',self.manager,expected=200)[1][0]
        self.assertTrue(listed['Paga'])
        self.req('PUT',f'/operacao/mensalidades/{charge["Id"]}/pagamento',self.manager,{'dataPagamento':'2026-12-08'},409)

    def test_pagination_search_and_totals_remain_tenant_scoped(self):
        with transaction() as c:
            execute(c, '''INSERT INTO public."Solicitacao" ("IdAssistenciaTecnica","IdAutor","Assunto","Descricao")
                SELECT 1,3,'Solicitação ' || n,'Diagnóstico' FROM generate_series(1,121) n''')
            execute(c, '''INSERT INTO public."Solicitacao" ("IdAssistenciaTecnica","IdAutor","Assunto","Descricao")
                VALUES (2,2,'Solicitação externa','Diagnóstico'),(1,4,'Reservada','Outro técnico'),(1,3,'Peça 100%','Literal')''')
        first = self.req('GET','/operacao/solicitacoes?pagina=1&limite=50',self.tech,expected=200)[1]
        second = self.req('GET','/operacao/solicitacoes?pagina=2&limite=50',self.tech,expected=200)[1]
        self.assertEqual(first['total'],122)
        self.assertEqual(len(first['itens']),50)
        self.assertEqual(len(second['itens']),50)
        self.assertFalse({r['Id'] for r in first['itens']} & {r['Id'] for r in second['itens']})
        empty = self.req('GET','/operacao/solicitacoes?pagina=10',self.tech,expected=200)[1]
        self.assertEqual(empty['itens'],[])
        self.assertEqual(empty['total'],122)
        literal = self.req('GET','/operacao/solicitacoes?pagina=1&busca=%25',self.tech,expected=200)[1]
        self.assertEqual(literal['total'],1)
        self.assertEqual(literal['itens'][0]['Assunto'],'Peça 100%')
        self.assertEqual(self.req('GET','/operacao/solicitacoes?pagina=1',self.other,expected=200)[1]['total'],1)
        for query in ('pagina=0','pagina=x','pagina=1&limite=101','pagina=1&limite=0'):
            self.req('GET','/operacao/solicitacoes?'+query,self.manager,expected=400)

    def test_summary_and_clients_use_constant_queries_and_one_connection(self):
        with transaction() as c:
            execute(c, '''INSERT INTO public."ClienteConta" ("Email") SELECT 'cliente' || n || '@bulk.local' FROM generate_series(1,120) n''')
            execute(c, '''INSERT INTO public."ClienteAssistencia" ("IdAssistenciaTecnica","IdConta","Nome","Celular")
                SELECT 1,"Id",'Cliente ' || "Id",'11999999999' FROM public."ClienteConta"''')
            execute(c, '''INSERT INTO public."Solicitacao" ("IdAssistenciaTecnica","IdAutor","Assunto","Descricao")
                SELECT 1,3,'Solicitação ' || n,'Diagnóstico' FROM generate_series(1,120) n''')
            execute(c, '''INSERT INTO public."RespostaSolicitacao" ("IdAssistenciaTecnica","IdSolicitacao","IdAutor","Mensagem")
                SELECT 1,"Id",3,'Atualização' FROM public."Solicitacao"''')
        for path, expected_queries in (('/operacao/resumo',2),('/operacao/clientes?pagina=1',2),('/operacao/opcoes',2)):
            with self.subTest(path=path), patch.object(db,'_connect',wraps=db._connect) as connect, patch.object(db,'_query',wraps=db._query) as query:
                value=self.req('GET',path,self.manager,expected=200)[1]
                self.assertEqual(connect.call_count,1)
                self.assertEqual(query.call_count,expected_queries)
            if path.endswith('resumo'):
                self.assertEqual(value['atualizadasSolicitacoes'],120)
            elif 'clientes?' in path:
                self.assertEqual(value['total'],120)
                self.assertEqual(len(value['itens']),50)
                self.assertTrue(all(r['Email'].endswith('@bulk.local') for r in value['itens']))
            else:
                self.assertEqual(len(value['clientes']),120)
                self.assertEqual(value['fornecedores'],[])
        found=self.req('GET','/operacao/clientes?pagina=1&busca=cliente120%40bulk.local',self.manager,expected=200)[1]
        self.assertEqual(found['total'],1)

    def test_read_pipeline_preserves_binding_types_and_recovers_from_sql_errors(self):
        text = "Acentos: peça ' ; SELECT 9; -- %s \\ $1"
        with transaction(read_only=True) as c:
            with patch.object(db.core, '_flush', wraps=db.core._flush) as flush:
                row = one(c, '''SELECT %s::text AS text, %s::numeric AS amount, %s::date AS day,
                    %s::boolean AS active, %s::text AS missing, %s::jsonb AS document''',
                    (text, Decimal('1234567.89'), date(2026,12,6), True, None, '{"numero": 123}'))
                self.assertEqual(flush.call_count,1)
            self.assertEqual(row, {'text':text,'amount':Decimal('1234567.89'),'day':date(2026,12,6),
                                   'active':True,'missing':None,'document':{'numero':123}})
            with self.assertRaises(db.pg8000.dbapi.DatabaseError):
                one(c,'SELECT %s::integer AS invalid',('texto',))
            self.assertEqual(one(c,'SELECT %s::integer AS n',(7,))['n'],7)
            with patch.object(db.ReadConnection,'execute_unnamed',db.pg8000.dbapi.Connection.execute_unnamed):
                with patch.object(db.core, '_flush', wraps=db.core._flush) as flush:
                    self.assertEqual(one(c,'SELECT %s::integer AS n',(7,))['n'],7)
                    self.assertEqual(flush.call_count,3)

    def test_inventory_reservation_and_release(self):
        piece=self.req('POST','/operacao/pecas',self.manager,{'Nome':'Tela','Marca':'X','Modelo':'Y','Quantidade':1,'ValorUnitario':'0'},201)[1]
        order=self.order(IdPeca=piece['Id'])
        self.assertEqual(self.req('GET',f'/operacao/pecas/{piece["Id"]}',self.tech,expected=200)[1]['Quantidade'],0)
        self.req('PUT',f'/operacao/os/{order["Id"]}',self.manager,{'IdPeca':None},200)
        self.assertEqual(self.req('GET',f'/operacao/pecas/{piece["Id"]}',self.tech,expected=200)[1]['Quantidade'],1)
        self.req('PUT',f'/operacao/os/{order["Id"]}',self.manager,{'IdPeca':piece['Id']},200)
        self.req('PUT',f'/operacao/os/{order["Id"]}',self.manager,{'Status':'Cancelada'},200)
        self.req('PUT',f'/operacao/os/{order["Id"]}',self.manager,{'Status':'Cancelada'},200)
        self.assertEqual(self.req('GET',f'/operacao/pecas/{piece["Id"]}',self.tech,expected=200)[1]['Quantidade'],1)
        self.req('POST','/operacao/pecas',self.manager,{'Nome':'X','Marca':'X','Modelo':'X','Quantidade':1.5,'ValorUnitario':'0'},400)

    def test_multiple_pieces_stock_changes_cancel_and_rollback(self):
        def piece(name, quantity, token=None):
            return self.req('POST','/operacao/pecas',token or self.manager,{'Nome':name,'Marca':'X','Modelo':'Y','Quantidade':quantity,'ValorUnitario':'25' if name == 'Tela' else '20'},201)[1]['Id']
        a, b = piece('Tela',5), piece('Cabo',3)
        order = self.order(Pecas=[{'IdPeca':a,'Quantidade':2,'ValorUnitario':'25'},{'IdPeca':b,'Quantidade':1,'ValorUnitario':'20'}],ValorPeca='70')
        path = f'/operacao/os/{order["Id"]}'
        stock = lambda id: self.req('GET',f'/operacao/pecas/{id}',self.manager,expected=200)[1]['Quantidade']
        self.assertEqual((stock(a),stock(b)),(3,2))
        self.assertEqual(len(self.req('GET',path,self.tech,expected=200)[1]['Pecas']),2)
        self.req('DELETE',f'/operacao/pecas/{b}',self.manager,expected=409)
        self.req('PUT',path,self.tech,{'Pecas':[{'IdPeca':a,'Quantidade':1},{'IdPeca':b,'Quantidade':4}]},409)
        self.assertEqual((stock(a),stock(b)),(3,2))
        for invalid in ([{'IdPeca':a,'Quantidade':0}], [{'IdPeca':a,'Quantidade':1.5}],
                        [{'IdPeca':a,'Quantidade':1},{'IdPeca':a,'Quantidade':2}],
                        [{'IdPeca':piece('Outra',1,self.other),'Quantidade':1}]):
            self.req('PUT',path,self.manager,{'Pecas':invalid},400)
        self.req('PUT',path,self.manager,{'Pecas':[{'IdPeca':b,'Quantidade':3}]},200)
        self.assertEqual((stock(a),stock(b)),(5,0))
        self.req('PUT',path,self.manager,{'Status':'Cancelada'},200)
        self.req('PUT',path,self.manager,{'Status':'Cancelada'},200)
        self.assertEqual(stock(b),3)
        self.req('PUT',path,self.manager,{'Status':'Em aberto'},200)
        self.assertEqual(stock(b),0)
        removed = self.req('PUT',path,self.manager,{'Pecas':[]},200)[1]
        self.assertEqual(removed['ValorPeca'],'0.00')
        self.assertEqual(stock(b),3)

    def test_catalog_prices_determine_order_totals_and_remain_historical(self):
        def piece(name,price):
            return self.req('POST','/operacao/pecas',self.manager,{'Nome':name,'Marca':'X','Modelo':'Y','Quantidade':10,'ValorUnitario':price},201)[1]['Id']
        a,b = piece('Tela','10'),piece('Cabo','5.25')
        items = [{'IdPeca':a,'Quantidade':2,'ValorUnitario':'999'}, {'IdPeca':b,'Quantidade':3,'ValorUnitario':'0.01'}]
        order = self.order(Pecas=items,ValorPeca='0.01')
        self.assertEqual(order['ValorPeca'],'35.75')
        self.assertEqual(order['Pecas'][1]['Subtotal'],'15.75')
        path = f'/operacao/os/{order["Id"]}'
        self.req('PUT',f'/operacao/pecas/{b}',self.manager,{'ValorUnitario':'7.10'},200)
        items[1]['ValorUnitario']='123.45'
        edited = self.req('PUT',path,self.manager,{'Pecas':items,'ValorPeca':'999'},200)[1]
        self.assertEqual(edited['ValorPeca'],'35.75')
        self.assertEqual(edited['Pecas'][1]['ValorUnitario'],'5.25')
        self.assertEqual(self.req('GET',f'/operacao/pecas/{b}',self.manager,expected=200)[1]['Quantidade'],7)
        another = self.order(cliente={'nome':'Novo','email':'novo-preco@test.local','confirmacaoEmail':'novo-preco@test.local','celular':'11999999999'},Pecas=[{'IdPeca':b,'Quantidade':1}])
        self.assertEqual(another['Pecas'][0]['ValorUnitario'],'7.10')
        self.req('PUT',path,self.manager,{'Status':'Concluída'},200)
        self.req('POST',path+'/pagamento',self.manager,{'data':'2026-12-09','forma':'Pix'},200)
        detail = self.req('GET',path,self.manager,expected=200)[1]
        self.assertEqual(detail['Pagamento']['Valor'],'135.75')
        self.assertEqual(detail['Pecas'][1]['ValorUnitario'],'5.25')

    def test_catalog_price_validation_and_missing_prices(self):
        base = {'Nome':'Tela','Marca':'X','Modelo':'Y','Quantidade':4}
        self.req('POST','/operacao/pecas',self.manager,base,400)
        for invalid in ('','-1','0.001','NaN','Infinity','10000000000'):
            self.req('POST','/operacao/pecas',self.manager,{**base,'ValorUnitario':invalid},400)
        piece = self.req('POST','/operacao/pecas',self.manager,{**base,'ValorUnitario':'0'},201)[1]
        self.assertEqual(piece['ValorUnitario'],'0.00')
        self.req('PUT',f'/operacao/pecas/{piece["Id"]}',self.manager,{'ValorUnitario':'9999999999.99'},200)
        data = {'cliente':{'nome':'Teste','email':'limite@test.local','confirmacaoEmail':'limite@test.local','celular':'11999999999'},'dispositivo':{'marca':'X','modelo':'Y','tipo':'Notebook'},'IdResponsavel':3,'Diagnostico':'Teste','DataRecebimento':'2026-12-01','DataPrevista':'2026-12-09','Pecas':[{'IdPeca':piece['Id'],'Quantidade':2}]}
        self.req('POST','/operacao/os',self.manager,data,400)
        with transaction() as c:
            execute(c, 'UPDATE public."Peca" SET "ValorUnitario"=NULL WHERE "Id"=%s', (piece['Id'],))
        error = self.req('POST','/operacao/os',self.manager,{**data,'Pecas':[{'IdPeca':piece['Id'],'Quantidade':1,'ValorUnitario':'123'}]},400)[1]
        self.assertIn('cadastro da peça',error['erro'])
        with transaction() as c:
            self.assertEqual(one(c,'SELECT COUNT(*) AS n FROM public."OrdemServico"')['n'],0)
            self.assertEqual(one(c,'SELECT "Quantidade" FROM public."Peca" WHERE "Id"=%s',(piece['Id'],))['Quantidade'],4)

    def test_unknown_legacy_piece_prices_preserve_total_until_items_change(self):
        piece = self.req('POST','/operacao/pecas',self.manager,{'Nome':'Tela','Marca':'X','Modelo':'Y','Quantidade':4,'ValorUnitario':'25'},201)[1]['Id']
        order = self.order(Pecas=[{'IdPeca':piece,'Quantidade':2}])
        with transaction() as c:
            execute(c, 'UPDATE public."OrdemServicoPeca" SET "ValorUnitario"=NULL WHERE "IdOrdemServico"=%s', (order['Id'],))
        path = f'/operacao/os/{order["Id"]}'
        self.req('PUT',f'/operacao/pecas/{piece}',self.manager,{'ValorUnitario':'30.10'},200)
        kept = self.req('PUT',path,self.manager,{'Diagnostico':'Revisado'},200)[1]
        self.assertEqual(kept['ValorPeca'],'50.00')
        self.assertIsNone(kept['Pecas'][0]['ValorUnitario'])
        repriced = self.req('PUT',path,self.manager,{'Pecas':[{'IdPeca':piece,'Quantidade':3}]},200)[1]
        self.assertEqual(repriced['ValorPeca'],'90.30')
        self.assertEqual(self.req('GET',f'/operacao/pecas/{piece}',self.manager,expected=200)[1]['Quantidade'],1)

    def test_order_prices_and_completion_date(self):
        self.req('POST','/operacao/os',self.manager,{'ValorPeca':'50'},400)
        order = self.order(ValorMaoObra='',ValorPeca='')
        self.assertEqual(order['ValorMaoObra'],'0.00')
        path = f'/operacao/os/{order["Id"]}'
        self.assertIsNone(order['DataConclusao'])
        self.req('PUT',path,self.manager,{'ValorPeca':'10'},400)
        self.req('PUT',path,self.manager,{'Status':'Aguardando pagamento'},400)
        done = self.req('PUT',path,self.manager,{'Status':'Concluída','DataConclusao':'1999-01-01'},200)[1]
        from datetime import datetime
        from zoneinfo import ZoneInfo
        completed = datetime.now(ZoneInfo('America/Sao_Paulo')).date().isoformat()
        self.assertEqual(done['DataConclusao'],completed)
        self.assertEqual(self.req('PUT',path,self.manager,{'Diagnostico':'Resolvido'},200)[1]['DataConclusao'],completed)
        self.assertEqual(len(self.req('GET','/operacao/os',self.manager,expected=200)[1]),1)
        self.assertEqual(self.req('GET','/operacao/os?status=abertas',self.manager,expected=200)[1],[])
        self.req('POST',path+'/pagamento',self.manager,{'data':completed,'forma':'Pix'},200)
        self.assertEqual(self.req('GET',path,self.manager,expected=200)[1]['DataConclusao'],completed)
        another = self.order(cliente={'nome':'Outro','email':'outro2@test.local','confirmacaoEmail':'outro2@test.local','celular':'11999999999'})
        path = f'/operacao/os/{another["Id"]}'
        self.req('PUT',path,self.manager,{'Status':'Concluída'},200)
        self.assertIsNone(self.req('PUT',path,self.manager,{'Status':'Em andamento'},200)[1]['DataConclusao'])

    def test_legacy_price_is_preserved_during_status_updates(self):
        order = self.order()
        with transaction() as c:
            execute(c, '''UPDATE public."OrdemServico" SET "ValorPeca"=50 WHERE "Id"=%s''', (order['Id'],))
        path = f'/operacao/os/{order["Id"]}'
        self.req('PUT',path,self.manager,{'Status':'Concluída','Pecas':[]},200)
        self.req('PUT',path,self.manager,{'ValorPeca':'60'},400)

    def test_recovery_and_logout_revoke_sessions(self):
        self.req('POST','/auth/recuperar',data={'area':'assistencia','email':'gerente1@test.local'},expected=200)
        token=self.sent[-1][2]
        self.req('POST',f'/auth/redefinir/{token}',data={'senha':'Outra2!a','confirmacaoSenha':'Outra2!a'},expected=200)
        self.req('GET','/auth/me',self.manager,expected=401)
        token2=self.req('POST','/auth/login',data={'area':'assistencia','email':'gerente1@test.local','senha':'Outra2!a'},expected=200)[1]['token']
        self.req('POST','/auth/logout',token2,expected=204)
        self.req('GET','/auth/me',token2,expected=401)

    def test_client_multiple_assistances_selection(self):
        order=self.order()
        token=self.sent[-1][2]
        self.req('POST',f'/auth/redefinir/{token}',data={'senha':PASSWORD,'confirmacaoSenha':PASSWORD},expected=200)
        self.order(self.other,IdResponsavel=2)
        choices=self.req('POST','/auth/login',data={'area':'assistencia','email':'cliente@test.local','senha':PASSWORD},expected=200)[1]['assistencias']
        self.assertEqual(len(choices),2)
        chosen=self.req('POST','/auth/selecionar-assistencia',data={'ticket':choices[0]['ticket']},expected=200)[1]
        self.assertEqual(chosen['usuario']['assistenciaId'],1)
        self.req('POST','/auth/selecionar-assistencia',data={'ticket':chosen['token']},expected=401)
        self.req('GET','/operacao/os',choices[0]['ticket'],expected=401)
        self.req('GET',f'/operacao/os/{order["Id"]}',chosen['token'],expected=200)

    def test_chat_respects_role_and_tenant(self):
        self.order()
        result=self.req('POST','/operacao/chat',self.tech,{'mensagem':'Quantas OS estão abertas?'},200)[1]
        self.assertIn('1 OS',result['resposta'])
        self.req('POST','/operacao/chat',self.tech,{'mensagem':'Qual é o saldo financeiro?'},403)
        self.req('POST','/operacao/chat',self.manager,{'mensagem':'saldo financeiro'},200)

    def test_off_topic_chat_returns_suggestions_without_loading_data_or_calling_ai(self):
        with patch.dict(os.environ,{'CHATBOT_API_KEY':'fake-test-key','CHATBOT_MODEL':'test-model'}), \
             patch('chatbot.answer') as answer, patch('tenant_services.overview') as overview, \
             patch('tenant_services.listing') as listing, patch('tenant_services.dashboard') as dashboard:
            for token in (self.manager,self.tech):
                result = self.req('POST','/operacao/chat',token,{'mensagem':'Quais os planetas do sistema solar?'},200)[1]
                self.assertEqual(result['modo'],'orientacao')
                self.assertIn('Não posso responder',result['resposta'])
                self.assertGreaterEqual(len(result['sugestoes']),3)
                if token == self.tech:
                    self.assertNotIn('financeiro',str(result['sugestoes']))
            answer.assert_not_called(); overview.assert_not_called(); listing.assert_not_called(); dashboard.assert_not_called()
            self.req('POST','/operacao/chat',self.tech,{'mensagem':'Qual é o saldo financeiro?'},403)

    def test_stock_and_customer_os_rollback_on_email_failure(self):
        from services import RuleError
        with patch.object(api_app,'send_link',side_effect=RuleError('smtp offline',503)):
            payload = {'cliente':{'nome':'X','email':'x@test.local','confirmacaoEmail':'x@test.local','celular':'11999999999'},
                       'dispositivo':{'marca':'Marca','modelo':'Modelo','tipo':'Notebook'}, 'IdResponsavel':3,
                       'Diagnostico':'Não liga','ValorMaoObra':'100','ValorPeca':'0','DataRecebimento':'2026-12-01','DataPrevista':'2026-12-05'}
            self.req('POST','/operacao/os',self.manager,payload,503)
        with transaction() as c:
            self.assertEqual(one(c,'SELECT COUNT(*) AS n FROM public."ClienteConta"')['n'],0)

    def test_plan_downgrade_preserves_limits(self):
        with transaction() as c:
            for i in range(4):
                execute(c, '''INSERT INTO public."GerenteAssistencia" ("IdAssistenciaTecnica","Nome","Email","Celular","SenhaHash","Tipo")
                    VALUES (1,'Técnico',%s,'11999999999',%s,'Tecnico')''',(f'extra{i}@test.local',self.digest))
        admin=self.req('POST','/auth/login',data={'email':'master@test.local','senha':PASSWORD},expected=200)[1]['token']
        self.req('PUT','/assistencias/1',admin,{'nome':'Oficina 1','documento':'doc-1','email':'oficina1@test.local','telefone':'11999999999','endereco':'Rua Teste','planoId':2},409)
        self.req('PUT','/planos/1',admin,{'nome':'Premium','valorMensal':'500','categoria':'Basico'},409)
        self.assertEqual(self.req('PUT','/planos/1',admin,{'nome':'Premium','valorMensal':'501'},200)[1]['Categoria'],'Premium')

    def test_confirming_client_email_changes_only_one_membership(self):
        order=self.order()
        token=self.sent[-1][2]
        self.req('POST',f'/auth/redefinir/{token}',data={'senha':PASSWORD,'confirmacaoSenha':PASSWORD},expected=200)
        self.order(self.other,IdResponsavel=2)
        choices=self.req('POST','/auth/login',data={'area':'assistencia','email':'cliente@test.local','senha':PASSWORD},expected=200)[1]['assistencias']
        client=self.req('POST','/auth/selecionar-assistencia',data={'ticket':choices[0]['ticket']},expected=200)[1]['token']
        profile=self.req('GET','/operacao/perfil',client,expected=200)[1]
        self.req('PUT','/operacao/perfil',client,{**profile,'Email':'novocliente@test.local'},200)
        change=self.sent[-1][2]
        # Até confirmar, o email e a sessão antigos continuam válidos.
        self.req('GET','/auth/me',client,expected=200)
        self.req('POST',f'/auth/redefinir/{change}',data={'senha':PASSWORD,'confirmacaoSenha':PASSWORD},expected=200)
        self.req('GET','/auth/me',client,expected=401)
        self.assertEqual(self.login('novocliente') is not None,True)
        old=self.req('POST','/auth/login',data={'area':'assistencia','email':'cliente@test.local','senha':PASSWORD},expected=200)[1]
        self.assertEqual(old['usuario']['assistenciaId'],2)
        self.req('GET',f'/operacao/os/{order["Id"]}',old['token'],expected=404)

    def test_concurrent_payments_create_one_receipt(self):
        order=self.order()
        self.req('PUT',f'/operacao/os/{order["Id"]}',self.manager,{'Status':'Concluída'},200)
        def worker(_):
            with api_app.app.test_client() as client:
                response=client.post(f'/api/operacao/os/{order["Id"]}/pagamento',json={'data':'2026-12-05','forma':'Pix'},headers={'Authorization':f'Bearer {self.manager}'})
                return response.status_code
        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(worker,range(2))),[200,409])
        with transaction() as c:
            self.assertEqual(one(c,'SELECT COUNT(*) AS n FROM public."PagamentoOS"')['n'],1)
            self.assertEqual(one(c,'SELECT COUNT(*) AS n FROM public."Lancamento"')['n'],1)

    def test_chat_ia_receives_no_other_tenant_or_financial_data_for_technician(self):
        self.order()
        with patch.dict(os.environ,{'CHATBOT_API_KEY':'fake-test-key','CHATBOT_MODEL':'test-model'}), patch('chatbot.answer',return_value='Há 1 OS aberta.') as answer:
            self.req('POST','/operacao/chat',self.tech,{'mensagem':'Resumo'},200)
            context=answer.call_args.args[1]
            self.assertNotIn('financeiroDoMes',context)
            self.assertNotIn('Email',str(context))
            self.assertEqual(context['resumo']['osAbertas'],1)

    def test_financial_month_filter_and_report_permissions(self):
        for when,value in (('2026-11-30','10'),('2026-12-01','20')):
            self.req('POST','/operacao/receitas',self.manager,{'Nome':'Receita','Data':when,'Valor':value},201)
        rows=self.req('GET','/operacao/receitas?mes=12&ano=2026',self.manager,expected=200)[1]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['Valor'],'20.00')
        self.req('GET','/operacao/relatorios/receitas',self.tech,expected=403)
        self.req('GET','/operacao/relatorios/os',self.other,expected=403)
        self.req('GET','/operacao/relatorios/os',self.tech,expected=200)
        self.req('PUT',f'/operacao/receitas/{rows[0]["Id"]}',self.manager,{'Descricao':'Corrigido'},200)

    def test_technician_can_edit_but_not_delete_or_create_parts(self):
        piece=self.req('POST','/operacao/pecas',self.manager,{'Nome':'Tela','Marca':'X','Modelo':'Y','Quantidade':3,'ValorUnitario':'0'},201)[1]
        self.req('PUT',f'/operacao/pecas/{piece["Id"]}',self.tech,{'Quantidade':2},200)
        self.req('DELETE',f'/operacao/pecas/{piece["Id"]}',self.tech,expected=403)

    def test_client_payment_reminder_is_manager_only_and_tenant_scoped(self):
        order = self.order()
        cid = order['IdCliente']
        endpoint = f'/operacao/clientes/{cid}/lembrete'
        for method in ('GET', 'POST'):
            self.req(method, endpoint, expected=401)
            self.req(method, endpoint, self.tech, {'osIds':[order['Id']]} if method == 'POST' else None, 403)
            self.req(method, endpoint, self.other, {'osIds':[order['Id']]} if method == 'POST' else None, 404)
        self.req('POST', '/auth/redefinir/' + self.sent[-1][2], data={'senha':PASSWORD,'confirmacaoSenha':PASSWORD}, expected=200)
        client = self.login('cliente')
        self.req('POST', endpoint, client, {'osIds':[order['Id']]}, 403)
        self.req('GET', endpoint, self.manager, expected=409)
        listing = self.req('GET', '/operacao/clientes?pagina=1', self.manager, expected=200)[1]
        self.assertEqual(listing['itens'][0]['OsAguardandoPagamento'], 0)
        self.assertEqual(self.notifications, [])

    def test_client_payment_reminder_consolidates_only_eligible_orders(self):
        first = self.order(Status='Concluída')
        cid = first['IdCliente']
        shared = {'IdCliente':cid, 'IdDispositivo':first['IdDispositivo']}
        second = self.order(**shared, Status='Concluída', ValorMaoObra='20.15')
        excluded = [self.order(**shared, Status=status) for status in ('Em aberto', 'Em andamento', 'Aguardando peças', 'Cancelada')]
        paid = self.order(**shared, Status='Concluída')
        self.req('POST', f'/operacao/os/{paid["Id"]}/pagamento', self.manager, {'data':'2026-12-08','forma':'Pix'}, 200)
        inactive = self.order(**shared, Status='Concluída')
        self.req('DELETE', f'/operacao/os/{inactive["Id"]}', self.manager, expected=200)
        self.notifications.clear()
        endpoint = f'/operacao/clientes/{cid}/lembrete'
        preview = self.req('GET', endpoint, self.manager, expected=200)[1]
        self.assertEqual([row['Id'] for row in preview['ordens']], [first['Id'], second['Id']])
        self.assertEqual(preview['cliente']['Email'], 'cliente@test.local')
        self.assertEqual(self.notifications, [])
        listing = self.req('GET', '/operacao/clientes?pagina=1', self.manager, expected=200)[1]
        self.assertEqual(listing['itens'][0]['OsAguardandoPagamento'], 2)
        for invalid in ({}, {'osIds':[]}, {'osIds':'1'}, {'osIds':[True]}):
            self.req('POST', endpoint, self.manager, invalid, 400)
        for invalid in ([first['Id']], [first['Id'], second['Id'], second['Id']], [first['Id'], paid['Id']]):
            self.req('POST', endpoint, self.manager, {'osIds':invalid}, 409)
        self.assertEqual(self.notifications, [])
        result = self.req('POST', endpoint, self.manager, {'osIds':[second['Id'], first['Id']]}, 200)[1]
        self.assertEqual(result['quantidade'], 2)
        self.assertEqual(len(self.notifications), 1)
        target, subject, message = self.notifications[0]
        self.assertEqual(target, 'cliente@test.local')
        self.assertIn('Lembrete', subject)
        self.assertIn('Total: R$ 120,15', message)
        for row in (first, second):
            self.assertIn(f'OS #{row["Id"]}:', message)
            self.assertEqual(self.req('GET', f'/operacao/os/{row["Id"]}', self.manager, expected=200)[1]['Status'], 'Concluída')
        for row in [*excluded, paid, inactive]:
            self.assertNotIn(f'OS #{row["Id"]}:', message)
        self.assertEqual(len(self.req('GET','/operacao/receitas?mes=12&ano=2026',self.manager,expected=200)[1]), 1)

    def test_client_payment_reminder_rechecks_preview_and_inactive_client(self):
        order = self.order(Status='Concluída')
        cid = order['IdCliente']
        endpoint = f'/operacao/clientes/{cid}/lembrete'
        self.req('GET', endpoint, self.manager, expected=200)
        new = self.order(IdCliente=cid, IdDispositivo=order['IdDispositivo'], Status='Concluída')
        self.req('POST', endpoint, self.manager, {'osIds':[order['Id']]}, 409)
        self.req('POST', f'/operacao/os/{new["Id"]}/pagamento', self.manager, {'data':'2026-12-08','forma':'Pix'}, 200)
        self.notifications.clear()
        self.req('POST', endpoint, self.manager, {'osIds':[order['Id'], new['Id']]}, 409)
        self.req('POST', endpoint, self.manager, {'osIds':[order['Id']]}, 200)
        self.req('DELETE', f'/operacao/clientes/{cid}', self.manager, expected=200)
        self.req('GET', endpoint, self.manager, expected=409)
        self.req('POST', endpoint, self.manager, {'osIds':[order['Id']]}, 409)
        self.assertEqual(len(self.notifications), 1)
        listing = self.req('GET','/operacao/clientes?ativo=inativos',self.manager,expected=200)[1]
        self.assertEqual(listing[0]['OsAguardandoPagamento'], 0)


if __name__ == '__main__':
    unittest.main()
