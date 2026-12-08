"""Migração 005 em banco LOCAL vazio ergon_admin_migration_test."""
import os
from pathlib import Path
from unittest import TestCase
from urllib.parse import urlparse

from db import _connect


class AdminChargeMigrationTest(TestCase):
    def test_migration_preserves_legacy_charges_payments_and_constraints(self):
        url = urlparse(os.environ.get('DATABASE_URL', ''))
        if url.path != '/ergon_admin_migration_test' or url.hostname not in ('localhost', '127.0.0.1'):
            raise RuntimeError('Use somente PostgreSQL LOCAL vazio ergon_admin_migration_test')
        scripts = Path(__file__).resolve().parents[2] / 'data-base' / 'script'
        c = _connect()
        self.addCleanup(c.close)
        c.autocommit = True
        cur = c.cursor()
        self.addCleanup(cur.close)
        cur.execute((scripts / 'script-ergon.sql').read_text(encoding='utf-8'))
        cur.execute('''INSERT INTO public."PlanoAssinatura" ("Nome","ValorMensal") VALUES ('Plano',100);
            INSERT INTO public."AssistenciaTecnica" ("Nome","Documento","Email","Telefone","Endereco","IdPlanoAssinatura")
                VALUES ('Teste','1','teste@test.local','11','Rua',1);
            INSERT INTO public."CobrancaAssinatura" ("IdAssistenciaTecnica","IdPlanoAssinatura","Mes","Ano","Valor","Paga","DataPagamento")
                VALUES (1,1,11,2026,123.45,FALSE,NULL),(1,1,12,2026,99.90,TRUE,'2026-12-08');
            ALTER TABLE public."CobrancaAssinatura" ENABLE ROW LEVEL SECURITY;''')
        query = '''SELECT "Id","IdAssistenciaTecnica","IdPlanoAssinatura","Mes","Ano","Valor","Paga","DataPagamento","GeradoEm"
            FROM public."CobrancaAssinatura" ORDER BY "Id"'''
        cur.execute(query)
        before = cur.fetchall()
        for _ in range(2):
            cur.execute((scripts / 'migracao-005-cobranca-soft-delete.sql').read_text(encoding='utf-8'))
            cur.execute(query)
            self.assertEqual(before, cur.fetchall())
        cur.execute('SELECT "Ativo" FROM public."CobrancaAssinatura"')
        self.assertEqual(cur.fetchall(), ([True], [True]))
        cur.execute('SELECT relrowsecurity FROM pg_class WHERE oid=\'public."CobrancaAssinatura"\'::regclass')
        self.assertTrue(cur.fetchone()[0])
        cur.execute('''SELECT conname FROM pg_constraint WHERE conrelid='public."CobrancaAssinatura"'::regclass''')
        self.assertIn('UX_Cobranca_Periodo', [row[0] for row in cur.fetchall()])
