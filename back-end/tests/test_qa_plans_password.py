"""QA de planos e troca de senha, somente no PostgreSQL LOCAL ergon_admin_test."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from unittest.mock import patch
import json
import auth
import app as api_app
import test_admin_charges as fixtures
from db import transaction,one,execute,all_rows,_connect

OLD='Teste1!a'
NEW='Nova2!Aa'

class PlansPasswordTest(TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.AdminChargesTest.setUpClass()

    def setUp(self):
        self.fixture=fixtures.AdminChargesTest();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.client=api_app.app.test_client()
        with transaction() as c:
            execute(c,'TRUNCATE public."ClienteConta" RESTART IDENTITY CASCADE')
            execute(c,'''INSERT INTO public."GerenteAssistencia" ("IdAssistenciaTecnica","Nome","Email","Celular","SenhaHash","Tipo")
                VALUES (1,'Técnico','tecnico@test.local','11',%s,'Tecnico'),(2,'Outro gerente','outro@test.local','11',%s,'Gerente')''',(self.fixture.digest,self.fixture.digest))
            execute(c,'''INSERT INTO public."ClienteConta" ("Email","SenhaHash") VALUES ('cliente@test.local',%s)''',(self.fixture.digest,))
            execute(c,'''INSERT INTO public."ClienteAssistencia" ("IdAssistenciaTecnica","IdConta","Nome","Celular") VALUES (1,1,'Cliente','11')''')
        self.master=self.fixture.master;self.common=self.fixture.common
        self.manager=self.login('gerente@test.local',True)
        self.tech=self.login('tecnico@test.local',True)
        self.customer=self.login('cliente@test.local',True)
        self.other=self.login('outro@test.local',True)

    def request(self,method,path,token=None,data=None):
        response=self.client.open('/api'+path,method=method,json=data,headers={'Authorization':'Bearer '+token} if token else {})
        return response.status_code,response.get_json(silent=True)

    def login(self,email,tenant=False,password=OLD):
        status,result=self.request('POST','/auth/login',data={'email':email,'senha':password,'area':'assistencia' if tenant else 'admin'})
        self.assertEqual(status,200,result)
        if 'assistencias' in result:
            status,result=self.request('POST','/auth/selecionar-assistencia',data={'ticket':result['assistencias'][0]['ticket']})
            self.assertEqual(status,200,result)
        return result['token']

    def accounts(self):
        with transaction(read_only=True) as c:
            return {table:all_rows(c,f'SELECT "Id","SenhaHash","VersaoSessao" FROM public."{table}" ORDER BY "Id"') for table in ('Administrador','GerenteAssistencia','ClienteConta')}

    def test_master_can_create_edit_clear_and_preserve_plan_description(self):
        data={'nome':'Premium detalhado','categoria':'Premium','valorMensal':'750.00','descricao':'Sem limite de funcionários.\nRelatórios e assistente de IA.'}
        status,plan=self.request('POST','/planos',self.master,data)
        self.assertEqual(status,201);self.assertEqual(plan['Descricao'],data['descricao'])
        for token in (self.master,self.common):
            rows=self.request('GET','/planos',token)[1]
            self.assertEqual(next(r for r in rows if r['Id']==plan['Id'])['Descricao'],data['descricao'])
        data.pop('descricao')
        self.assertEqual(self.request('PUT',f'/planos/{plan["Id"]}',self.master,data)[1]['Descricao'],plan['Descricao'])
        self.assertEqual(self.request('PUT',f'/planos/{plan["Id"]}',self.master,{**data,'descricao':''})[1]['Descricao'],'')
        self.assertEqual(self.request('POST','/planos',self.common,data)[0],403)
        self.assertEqual(self.request('PUT','/planos/1',self.manager,data)[0],403)
        for description in ('a'*4001,None,False,{'x':'y'}):
            self.assertEqual(self.request('PUT','/planos/1',self.master,{**data,'descricao':description})[0],400)

    def test_contracted_plan_is_scoped_and_matches_the_admin_edit(self):
        data={'nome':'Básico detalhado','categoria':'Basico','valorMensal':'300','descricao':'Até 1 gerente e 5 técnicos.\nSem IA.'}
        self.assertEqual(self.request('PUT','/planos/1',self.master,data)[0],200)
        status,business=self.request('GET','/operacao/assistencia',self.manager)
        self.assertEqual(status,200)
        plan=business['PlanoContratado']
        self.assertEqual((plan['Id'],plan['Nome'],plan['Descricao'],plan['Categoria']),(1,data['nome'],data['descricao'],'Basico'))
        other=self.request('GET','/operacao/assistencia',self.other)[1]['PlanoContratado']
        self.assertEqual(other['Id'],2);self.assertNotEqual(other['Descricao'],data['descricao'])
        for token in (self.tech,self.customer):
            self.assertEqual(self.request('GET','/operacao/assistencia',token)[0],403)
        public=self.request('GET','/planos/publicos')[1]
        self.assertEqual(next(r for r in public if r['Id']==1)['Descricao'],data['descricao'])

    def test_description_migration_reapply_preserves_edits_blank_values_and_financials(self):
        self.fixture.new_charge(paid=True)
        with transaction() as c:
            execute(c,'''UPDATE public."PlanoAssinatura" SET "Descricao"=CASE "Id" WHEN 1 THEN '' ELSE 'Descrição editada' END''')
            plans=all_rows(c,'SELECT * FROM public."PlanoAssinatura" ORDER BY "Id"')
            charges=all_rows(c,'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"')
        connection=_connect();self.addCleanup(connection.close);connection.autocommit=True
        cursor=connection.cursor();self.addCleanup(cursor.close)
        sql=(Path(__file__).resolve().parents[2]/'data-base/script/migracao-011-descricao-planos.sql').read_text(encoding='utf-8')
        for _ in range(2):cursor.execute(sql)
        with transaction() as c:
            self.assertEqual(plans,all_rows(c,'SELECT * FROM public."PlanoAssinatura" ORDER BY "Id"'))
            self.assertEqual(charges,all_rows(c,'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"'))

    def test_all_profiles_change_only_their_password_and_invalidate_old_sessions(self):
        cases=[('Administrador',1,self.master,'master@test.local',False),('Administrador',2,self.common,'comum@test.local',False),
               ('GerenteAssistencia',1,self.manager,'gerente@test.local',True),('GerenteAssistencia',2,self.tech,'tecnico@test.local',True),
               ('ClienteConta',1,self.customer,'cliente@test.local',True)]
        for table,account_id,token,email,tenant in cases:
            with self.subTest(profile=email):
                before=self.accounts()
                status,result=self.request('PUT','/auth/senha',token,{'senhaAtual':OLD,'novaSenha':NEW,'confirmacaoSenha':NEW,'id':999,'tipo':'Master'})
                self.assertEqual(status,200,result);self.assertNotIn('SenhaHash',json.dumps(result))
                self.assertEqual(self.request('GET','/auth/me',token)[0],401)
                new_token=self.login(email,tenant,NEW)
                self.assertEqual(self.request('GET','/auth/me',new_token)[0],200)
                self.assertEqual(self.request('POST','/auth/login',data={'email':email,'senha':OLD,'area':'assistencia' if tenant else 'admin'})[0],401)
                after=self.accounts()
                for current_table,rows in before.items():
                    for row in rows:
                        changed=next(r for r in after[current_table] if r['Id']==row['Id'])
                        if current_table==table and row['Id']==account_id:
                            self.assertNotEqual(row['SenhaHash'],changed['SenhaHash'])
                            self.assertEqual(changed['VersaoSessao'],row['VersaoSessao']+1)
                            self.assertTrue(auth.verify_password(NEW,changed['SenhaHash']))
                        else:self.assertEqual(row,changed)

    def test_wrong_current_confirmation_and_password_policy_leave_account_unchanged(self):
        before=self.accounts()
        valid={'senhaAtual':OLD,'novaSenha':NEW,'confirmacaoSenha':NEW}
        self.assertEqual(self.request('PUT','/auth/senha',data=valid)[0],401)
        self.assertEqual(self.request('PUT','/auth/senha',self.master,{**valid,'senhaAtual':'Errada1!'})[0],403)
        self.assertEqual(self.request('PUT','/auth/senha',self.master,{**valid,'confirmacaoSenha':'Outra2!A'})[0],400)
        for password in ('curta1!','somenteletra','SEM_MINUS1!','sem_maius1!','SemNumero!','SemSimbolo1','MuitoLonga123!A',''):
            self.assertEqual(self.request('PUT','/auth/senha',self.master,{**valid,'novaSenha':password,'confirmacaoSenha':password})[0],400,password)
        self.assertEqual(before,self.accounts());self.assertEqual(self.request('GET','/auth/me',self.master)[0],200)

    def test_customer_password_change_invalidates_sessions_in_all_own_memberships(self):
        with transaction() as c:execute(c,'''INSERT INTO public."ClienteAssistencia" ("IdAssistenciaTecnica","IdConta","Nome","Celular") VALUES (2,1,'Cliente em outra assistência','11')''')
        status,choices=self.request('POST','/auth/login',data={'area':'assistencia','email':'cliente@test.local','senha':OLD})
        self.assertEqual(status,200)
        sessions=[self.request('POST','/auth/selecionar-assistencia',data={'ticket':item['ticket']})[1]['token'] for item in choices['assistencias']]
        self.assertEqual(len(sessions),2)
        self.assertEqual(self.request('PUT','/auth/senha',sessions[0],{'senhaAtual':OLD,'novaSenha':NEW,'confirmacaoSenha':NEW})[0],200)
        for token in sessions:self.assertEqual(self.request('GET','/auth/me',token)[0],401)
        for item in choices['assistencias']:self.assertEqual(self.request('POST','/auth/selecionar-assistencia',data={'ticket':item['ticket']})[0],401)

    def test_password_change_invalidates_previous_recovery_links(self):
        for email,tenant,token in [('master@test.local',False,self.master),('gerente@test.local',True,self.manager)]:
            with self.subTest(email=email),patch.object(api_app,'send_link') as send:
                self.assertEqual(self.request('POST','/auth/recuperar',data={'email':email,'area':'assistencia' if tenant else 'admin'})[0],200)
                recovery=send.call_args.args[2]
                self.assertEqual(self.request('PUT','/auth/senha',token,{'senhaAtual':OLD,'novaSenha':NEW,'confirmacaoSenha':NEW})[0],200)
                self.assertIn(self.request('POST','/auth/redefinir/'+recovery,data={'senha':OLD,'confirmacaoSenha':OLD})[0],(400,404))
                self.login(email,tenant,NEW)

    def test_concurrent_changes_cannot_reuse_a_revoked_session(self):
        def change():
            client=api_app.app.test_client()
            r=client.put('/api/auth/senha',json={'senhaAtual':OLD,'novaSenha':NEW,'confirmacaoSenha':NEW},headers={'Authorization':'Bearer '+self.master})
            return r.status_code
        with ThreadPoolExecutor(max_workers=2) as pool:statuses=list(pool.map(lambda _:change(),range(2)))
        self.assertEqual(sorted(statuses),[200,401])
        self.login('master@test.local',False,NEW)

    def test_description_initial_migration_populates_existing_plans_and_preserves_prices(self):
        self.fixture.new_charge(paid=True)
        with transaction() as c:
            plans=all_rows(c,'SELECT "Id","Nome","ValorMensal","Categoria","Ativo" FROM public."PlanoAssinatura" ORDER BY "Id"')
            charges=all_rows(c,'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"')
            execute(c,'ALTER TABLE public."PlanoAssinatura" DROP COLUMN "Descricao"')
        connection=_connect();self.addCleanup(connection.close);connection.autocommit=True
        cursor=connection.cursor();self.addCleanup(cursor.close)
        sql=(Path(__file__).resolve().parents[2]/'data-base/script/migracao-011-descricao-planos.sql').read_text(encoding='utf-8')
        cursor.execute(sql)
        with transaction() as c:
            self.assertEqual(plans,all_rows(c,'SELECT "Id","Nome","ValorMensal","Categoria","Ativo" FROM public."PlanoAssinatura" ORDER BY "Id"'))
            self.assertEqual(charges,all_rows(c,'SELECT * FROM public."CobrancaAssinatura" ORDER BY "Id"'))
            rows=all_rows(c,'SELECT "Categoria","Descricao" FROM public."PlanoAssinatura" ORDER BY "Id"')
        self.assertIn('5 técnicos',rows[0]['Descricao'])
        self.assertIn('assistente de IA',rows[1]['Descricao'])
