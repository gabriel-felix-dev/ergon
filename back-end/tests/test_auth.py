"""Validação de senha, JWT e montagem de email sem serviços externos."""
from contextlib import contextmanager
from unittest import TestCase
from unittest.mock import patch
import os

import auth
import app as api_app


@contextmanager
def fake_transaction():
    yield object()


class AuthenticationTests(TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {'JWT_SECRET': 'segredo-de-teste-com-mais-de-trinta-e-dois-caracteres'})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_password_rules_and_salt(self):
        first = auth.password_hash('Aa1!aaaa')
        second = auth.password_hash('Aa1!aaaa')
        self.assertNotEqual(first, second)
        self.assertTrue(auth.verify_password('Aa1!aaaa', first))
        self.assertFalse(auth.verify_password('senha-errada', first))
        for value in ('aa1!aaaa', 'AA1!AAAA', 'Aaaaaaaa', 'Aa1!aaa', 'Aa1!aaaaaaaaa'):
            with self.subTest(value=value), self.assertRaises(auth.AccessError):
                auth.password_hash(value)

    def test_jwt_requires_active_account_and_session_version(self):
        account = {'Id': 3, 'Nome': 'Admin', 'Email': 'admin@example.test', 'Celular': '71999999999',
                   'Master': True, 'Tipo': 'Master', 'Ativo': True, 'VersaoSessao': 2,
                   'SenhaHash': auth.password_hash('Aa1!aaaa')}
        with patch.object(auth, 'transaction', fake_transaction), patch.object(auth, 'one', return_value=account):
            token = auth.login(account['Email'], 'Aa1!aaaa')['token']
            self.assertTrue(auth.principal(token)['master'])
            with self.assertRaises(auth.AccessError):
                auth.principal(token + 'x')
            account['VersaoSessao'] = 3
            with self.assertRaises(auth.AccessError):
                auth.principal(token)
            account['VersaoSessao'] = 2
            account['Ativo'] = False
            with self.assertRaises(auth.AccessError):
                auth.principal(token)

    def test_recovery_email_contains_frontend_link(self):
        with patch.dict(os.environ, {'PUBLIC_FRONTEND_URL': 'http://localhost:5173'}), \
             patch.object(api_app.mail, 'send') as send:
            api_app.app.config['MAIL_SERVER'] = 'localhost'
            api_app.app.config['MAIL_DEFAULT_SENDER'] = 'teste@ergon.local'
            with api_app.app.app_context():
                api_app.send_link('admin@example.test', 'Recuperacao', 'token-123')
            message = send.call_args.args[0]
            self.assertIn('http://localhost:5173/?redefinir=token-123', message.body)
            self.assertEqual(message.recipients, ['admin@example.test'])
