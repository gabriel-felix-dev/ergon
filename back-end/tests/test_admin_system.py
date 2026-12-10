"""Jornada de integração da área administrativa em banco descartável.

Execute somente com DATABASE_URL apontando para um banco chamado ergon_admin_test.
"""
import os
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlparse

import app as api_app
import auth
from db import execute, one, transaction


class AdminSystemTest(TestCase):
    @classmethod
    def setUpClass(cls):
        url = urlparse(os.environ.get('DATABASE_URL', ''))
        if url.path != '/ergon_admin_test' or url.hostname not in ('localhost','127.0.0.1'):
            raise RuntimeError('Use somente um banco LOCAL descartável chamado ergon_admin_test')
        with transaction() as c:
            execute(c, '''TRUNCATE public."PeriodoCobrancaExcluido", public."CobrancaAssinatura", public."RecuperacaoSenha",
                public."ConviteCadastro", public."GerenteAssistencia", public."AssistenciaTecnica",
                public."PlanoAssinatura", public."Administrador" RESTART IDENTITY CASCADE''')
            one(c, '''INSERT INTO public."Administrador"
                ("Nome", "Email", "Celular", "SenhaHash", "Master", "Tipo")
                VALUES ('Master Inicial', 'master@example.test', '71999999999', %s, TRUE, 'Master')
                RETURNING "Id"''', (auth.password_hash('Aa1!aaaa'),))

    def setUp(self):
        self.client = api_app.app.test_client()
        self.sent = []
        self.mail_patch = patch.object(api_app, 'send_link', side_effect=lambda email, kind, token: self.sent.append((email, kind, token)))
        self.mail_patch.start()
        self.addCleanup(self.mail_patch.stop)
        auto_patch = patch('services.generate_due_charges', return_value={'geradas': 0})
        auto_patch.start()
        self.addCleanup(auto_patch.stop)

    def request(self, method, path, token=None, data=None):
        headers = {'Authorization': f'Bearer {token}'} if token else {}
        response = self.client.open(path, method=method, json=data, headers=headers)
        return response.status_code, response.get_json(silent=True)

    def test_full_admin_journey(self):
        self.assertEqual(self.request('POST', '/api/auth/login', data={'email': 'master@example.test', 'senha': 'errada'})[0], 401)
        status, result = self.request('POST', '/api/auth/login', data={'email': 'master@example.test', 'senha': 'Aa1!aaaa'})
        self.assertEqual(status, 200)
        master = result['token']
        self.assertEqual(self.request('GET', '/api/auth/me', master)[1]['tipo'], 'Master')

        status, plan = self.request('POST', '/api/planos', master, {'nome': 'Essencial', 'valorMensal': '99.90'})
        self.assertEqual(status, 201)
        self.assertEqual(plan['ValorMensal'], '99.90')
        self.assertEqual(self.request('POST', '/api/planos', master,
                                      {'nome': 'Essencial', 'valorMensal': '99.90'})[0], 409)

        status, _ = self.request('POST', '/api/convites/administrador', master, {'email': 'comum@example.test', 'tipo': 'Comum'})
        self.assertEqual(status, 201)
        common_token = self.sent[-1][2]
        payload = {'nome': 'Admin Comum', 'email': 'comum@example.test', 'confirmacaoEmail': 'comum@example.test',
                   'celular': '71988888888', 'senha': 'Bb2@bbbb', 'confirmacaoSenha': 'Bb2@bbbb'}
        self.assertEqual(self.request('POST', f'/api/convites/{common_token}/aceitar', data=payload)[0], 201)
        self.assertEqual(self.request('POST', f'/api/convites/{common_token}/aceitar', data=payload)[0], 404)
        common = self.request('POST', '/api/auth/login', data={'email': 'comum@example.test', 'senha': 'Bb2@bbbb'})[1]['token']
        self.assertEqual(self.request('GET', '/api/administradores', common)[0], 403)
        self.assertEqual(self.request('POST', '/api/planos', common, {'nome': 'Outro', 'valorMensal': '20.00'})[0], 403)
        self.assertEqual(len(self.request('GET', '/api/administradores', master)[1]), 2)
        self.assertEqual(self.request('DELETE', '/api/administradores/1', master)[0], 409)
        self.assertEqual(self.request('PUT', '/api/administradores/1', master, {
            'nome': 'Master Inicial', 'email': 'master@example.test', 'celular': '71999999999', 'tipo': 'Comum'})[0], 409)

        self.assertEqual(self.request('POST', '/api/convites/assistencia', common, {'email': 'gerente@example.test'})[0], 201)
        invite = self.sent[-1][2]
        self.assertEqual(self.request('GET', f'/api/convites/{invite}')[1]['Tipo'], 'Assistencia')
        manager = {'nome': 'Gerente Um', 'email': 'gerente@example.test', 'confirmacaoEmail': 'gerente@example.test',
                   'cpf': '52998224725',
                   'celular': '71977777777', 'senha': 'Cc3#cccc', 'confirmacaoSenha': 'Cc3#cccc',
                   'assistencia': {'nome': 'Oficina Teste', 'documento': '11222333000181',
                                   'email': 'contato@example.test', 'telefone': '7133333333',
                                   'confirmacaoEmail': 'contato@example.test', 'logradouro': 'Rua Teste', 'numero': '1',
                                   'bairro': 'Centro', 'cep': '59000000', 'cidade': 'Natal', 'estado': 'RN',
                                   'endereco': 'Rua Teste 1', 'planoId': plan['Id']}}
        for value, message in ((None, 'Informe o CPF do gerente'), ('11111111111', 'CPF do gerente inválido')):
            with self.subTest(cpf=value):
                status, error = self.request('POST', f'/api/convites/{invite}/aceitar', data={**manager, 'cpf': value})
                self.assertEqual(status, 400)
                self.assertEqual(error['erro'], message)
                self.assertEqual(self.request('GET', f'/api/convites/{invite}')[0], 200)
                self.assertEqual(self.request('GET', '/api/assistencias', common)[1], [])
        manager['cpf'] = '529.982.247-25'
        self.assertEqual(self.request('POST', f'/api/convites/{invite}/aceitar', data=manager)[0], 201)
        status, businesses = self.request('GET', '/api/assistencias', common)
        self.assertEqual(status, 200)
        self.assertEqual(len(businesses), 1)
        business_id = businesses[0]['Id']
        edited = self.request('PUT', f'/api/assistencias/{business_id}', common, {
            'nome': 'Oficina Atualizada', 'documento': '12345678901234', 'email': 'contato@example.test',
            'telefone': '7133333333', 'endereco': 'Rua Teste 2', 'enderecoEstruturado': True,
            'logradouro': 'Rua Alterada', 'numero': '2', 'bairro': 'Centro', 'cep': '59000000', 'cidade': 'Natal', 'estado': 'RN',
            'planoId': plan['Id']})
        self.assertEqual(edited[0], 200)
        self.assertEqual(edited[1]['Nome'], 'Oficina Atualizada')
        self.assertEqual(edited[1]['Logradouro'], 'Rua Alterada')
        self.assertTrue(edited[1]['Endereco'].startswith('Rua Alterada, 2'))

        status, first = self.request('POST', '/api/cobrancas/gerar?mes=11&ano=2026', common)
        self.assertEqual(status, 200)
        self.assertEqual(first['geradas'], 1)
        self.assertEqual(self.request('POST', '/api/cobrancas/gerar?mes=11&ano=2026', common)[1]['geradas'], 0)
        charge = self.request('GET', '/api/cobrancas?mes=11&ano=2026', common)[1][0]
        self.assertFalse(charge['Paga'])
        self.assertEqual(self.request('GET', '/api/resumo', common)[1]['periodo']['Abertas'], 1)
        self.assertEqual(self.request('GET', '/api/dashboard?ano=2026', common)[1]['mensal'][0]['Total'], 1)
        self.assertEqual(self.request('DELETE', f'/api/assistencias/{business_id}', common)[0], 403)
        self.assertEqual(self.request('DELETE', f'/api/assistencias/{business_id}', master)[0], 409)
        self.assertEqual(self.request('PUT', f"/api/cobrancas/{charge['Id']}/pagamento", common,
                                      {'paga': True, 'dataPagamento': '2026-11-29'})[0], 200)
        self.assertEqual(self.request('DELETE', f'/api/assistencias/{business_id}', master)[0], 200)
        self.assertFalse(self.request('GET', f'/api/assistencias/{business_id}', common)[1]['Ativo'])

        self.assertEqual(self.request('POST', '/api/auth/recuperar', data={'email': 'nao@example.test'})[0], 404)
        self.assertEqual(self.request('POST', '/api/auth/recuperar', data={'email': 'comum@example.test'})[0], 200)
        reset_token = self.sent[-1][2]
        self.assertEqual(self.request('POST', f'/api/auth/redefinir/{reset_token}', data={
            'senha': 'Dd4$dddd', 'confirmacaoSenha': 'Dd4$dddd'})[0], 200)
        self.assertEqual(self.request('POST', f'/api/auth/redefinir/{reset_token}', data={
            'senha': 'Dd4$dddd', 'confirmacaoSenha': 'Dd4$dddd'})[0], 400)
        self.assertEqual(self.request('POST', '/api/auth/login', data={'email': 'comum@example.test', 'senha': 'Bb2@bbbb'})[0], 401)
        self.assertEqual(self.request('POST', '/api/auth/login', data={'email': 'comum@example.test', 'senha': 'Dd4$dddd'})[0], 200)
        self.assertEqual(self.request('GET', '/api/auth/me', common)[0], 401)
        new_common = self.request('POST', '/api/auth/login', data={'email': 'comum@example.test', 'senha': 'Dd4$dddd'})[1]['token']
        self.assertEqual(self.request('PUT', '/api/me', new_common, {
            'nome': 'Comum Atualizado', 'email': 'comum@example.test', 'celular': '71988888888'})[1]['nome'], 'Comum Atualizado')
        self.assertEqual(self.request('POST', '/api/auth/logout', new_common)[0], 204)
        self.assertEqual(self.request('GET', '/api/auth/me', new_common)[0], 401)
