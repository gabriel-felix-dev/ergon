"""Validação de senha, JWT e montagem de email sem serviços externos."""
from contextlib import contextmanager
from unittest import TestCase
from unittest.mock import MagicMock, patch
import os
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone
import jwt

import auth
import app as api_app
import db


@contextmanager
def fake_transaction(**kwargs):
    yield object()


class AuthenticationTests(TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {'JWT_SECRET': 'segredo-de-teste-com-mais-de-trinta-e-dois-caracteres'})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_connections_are_reused_only_within_request_and_transactions_rollback(self):
        connections = [MagicMock(), MagicMock()]
        with patch.object(db, '_connect', side_effect=connections) as connect:
            for expected in connections:
                with api_app.app.test_request_context('/api/health'):
                    with db.transaction() as first:
                        self.assertIs(first, expected)
                    with self.assertRaises(ValueError):
                        with db.transaction() as second:
                            self.assertIs(second, first)
                            raise ValueError('Falha de validação')
                    expected.commit.assert_called_once()
                    expected.rollback.assert_called_once()
                    expected.close.assert_not_called()
                expected.close.assert_called_once()
            self.assertEqual(connect.call_count, 2)

    def test_read_mode_restores_transactions_and_does_not_commit_each_select(self):
        connection = MagicMock()
        connection.autocommit = False
        with patch.object(db, '_connect', return_value=connection), api_app.app.test_request_context('/api/health'):
            with db.transaction(read_only=True):
                self.assertTrue(connection.autocommit)
                with self.assertRaises(RuntimeError):
                    with db.transaction():
                        pass
            self.assertFalse(connection.autocommit)
            connection.commit.assert_not_called()
            connection.rollback.assert_not_called()
            with db.transaction():
                with db.transaction(read_only=True):
                    self.assertFalse(connection.autocommit)
            connection.commit.assert_called_once()

    def test_password_rules_and_salt(self):
        first = auth.password_hash('Aa1!aaaa')
        second = auth.password_hash('Aa1!aaaa')
        self.assertEqual(first.split('$')[1], '100000')
        self.assertNotEqual(first, second)
        self.assertTrue(auth.verify_password('Aa1!aaaa', first))
        self.assertFalse(auth.verify_password('senha-errada', first))
        for value in ('aa1!aaaa', 'AA1!AAAA', 'Aaaaaaaa', 'Aa1!aaa', 'Aa1!aaaaaaaaa'):
            with self.subTest(value=value), self.assertRaises(auth.AccessError):
                auth.password_hash(value)

    def test_billing_schedule_requires_short_lived_cron_token(self):
        client = api_app.app.test_client()
        self.assertEqual(client.post('/api/interno/cobrancas').status_code, 401)
        now = datetime.now(timezone.utc)
        for kind, expiry, expected in [('admin',now+timedelta(minutes=1),401),('cron',now-timedelta(seconds=1),401),('cron',now+timedelta(minutes=1),200)]:
            token=jwt.encode({'kind':kind,'iat':now-timedelta(minutes=2),'exp':expiry},auth.secret(),algorithm='HS256')
            with patch('services.generate_due_charges',return_value={'geradas':0}) as generate:
                result=client.post('/api/interno/cobrancas',headers={'Authorization':'Bearer '+token})
                self.assertEqual(result.status_code,expected)
                self.assertEqual(generate.called,expected == 200)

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
        with patch.dict(os.environ, {'PUBLIC_FRONTEND_URL': 'http://localhost:5173',
                                  'MAIL_SERVER': 'localhost',
                                  'MAIL_DEFAULT_SENDER': 'teste@ergon.local'}), \
             patch.object(api_app.mail, 'send') as send:
            with api_app.app.app_context():
                api_app.send_link('admin@example.test', 'Recuperacao', 'token-123')
            message = send.call_args.args[0]
            self.assertIn('http://localhost:5173/?redefinir=token-123', message.body)
            self.assertEqual(message.recipients, ['admin@example.test'])

    def test_worker_bindings_supply_auth_cors_and_email(self):
        env = SimpleNamespace(
            DATABASE_URL='postgresql://user:password@pooler.example.test:6543/postgres',
            JWT_SECRET='segredo-do-worker-com-mais-de-trinta-e-dois-caracteres',
            FRONTEND_ORIGIN='https://ergon-web.pages.dev',
            PUBLIC_FRONTEND_URL='https://ergon-web.pages.dev',
            MAIL_SERVER='smtp.example.test', MAIL_PORT='587', MAIL_USE_TLS='true',
            MAIL_USERNAME='user', MAIL_PASSWORD='password',
            MAIL_DEFAULT_SENDER='ergon@example.test',
            MAILER=object(),
        )
        with api_app.app.test_request_context(
            '/api/health', headers={'Origin': env.FRONTEND_ORIGIN},
            environ_overrides={'workers.env': env},
        ), patch.object(api_app, 'send_worker_mail') as send_worker_mail:
            self.assertEqual(auth.secret(), env.JWT_SECRET)
            self.assertEqual(db._database_url(), env.DATABASE_URL)
            response = api_app.response_headers(api_app.app.response_class())
            self.assertEqual(response.headers['Access-Control-Allow-Origin'], env.FRONTEND_ORIGIN)
            api_app.send_link('admin@example.test', 'Recuperacao', 'token-123')
            args = send_worker_mail.call_args.args
            self.assertIs(args[0], env.MAILER)
            self.assertEqual(args[1], 'admin@example.test')
            self.assertIn('https://ergon-web.pages.dev/?redefinir=token-123', args[3])
