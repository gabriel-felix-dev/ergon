"""Integração opt-in, exclusivamente no banco LOCAL ergon_seed_reset_test."""
from pathlib import Path
import json
import os
import unittest
from unittest.mock import patch
from urllib.parse import urlparse

import auth
from db import all_rows, execute, one, transaction
import reseed_demo as reseed


@unittest.skipUnless(os.environ.get('RESEED_LOCAL_TEST') == '1', 'Requer banco local descartável')
class FullResetDatabaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        url = urlparse(os.environ.get('DATABASE_URL', ''))
        if url.hostname != '127.0.0.1' or url.port != 55439 or url.path != '/ergon_seed_reset_test':
            raise RuntimeError('Teste restrito ao banco local descartável')
        cls.root = Path(__file__).resolve().parents[2]
        cls.access = cls.root / 'temp/private-deploy/reseed-local-acessos.json'
        cls.digest = auth.password_hash('Teste1!a')
        with transaction() as c:
            cls.old = one(c, '''INSERT INTO public."Administrador"
                ("Nome","Email","Celular","SenhaHash","Master","Tipo","VersaoSessao")
                VALUES ('Administrador Local','master@reset.local','11912345678',%s,TRUE,'Master',42)
                RETURNING *''', (cls.digest,))
        rows, meta = reseed.build()
        # A criptografia usa hash real; o cache reduz o custo só neste teste local.
        with patch.dict(os.environ, SEED_PASSWORD='Teste1!a'), patch('auth.password_hash', return_value=cls.digest):
            cls.report = reseed.apply(rows, meta, cls.access, cls.root)
        cls.rows, cls.meta = rows, meta

    def test_full_reset_replaces_ids_preserves_master_and_matches_entire_graph(self):
        self.assertEqual(self.report['estado'], 'recriado e conferido')
        with transaction(read_only=True) as c:
            master = one(c, '''SELECT * FROM public."Administrador" WHERE "Master"''')
            self.assertGreater(master['Id'], self.old['Id'])
            self.assertEqual(master['SenhaHash'], self.digest)
            self.assertNotEqual(master['VersaoSessao'], 42)
            reseed.seed.compare_existing(reseed.seed.load_existing(c), self.rows)
            self.assertEqual(one(c, 'SELECT COUNT(*) AS n FROM public."CobrancaAvulsaCriacao"')['n'], 8)
        credentials = json.loads(self.access.read_text(encoding='utf-8'))
        self.assertEqual(len(credentials['assistencias']), 60)

    def test_failed_insert_rolls_back_truncation(self):
        with transaction(read_only=True) as c:
            before = {t: all_rows(c, f'SELECT * FROM public."{t}" ORDER BY 1,2') for t in reseed.RESET_TABLES}
        rows, meta = reseed.build()
        original_copy = reseed.seed.copy_rows

        def fail_after_first_tables(connection, table, records):
            if table == 'Dispositivo':
                raise RuntimeError('Falha de inserção simulada')
            return original_copy(connection, table, records)

        with patch.dict(os.environ, SEED_PASSWORD='Teste1!a'), patch('auth.password_hash', return_value=self.digest), patch('seed_demo.copy_rows', side_effect=fail_after_first_tables):
            with self.assertRaisesRegex(RuntimeError, 'Falha de inserção simulada'):
                reseed.apply(rows, meta, self.access, self.root)
        with transaction(read_only=True) as c:
            after = {t: all_rows(c, f'SELECT * FROM public."{t}" ORDER BY 1,2') for t in reseed.RESET_TABLES}
        self.assertEqual(before, after)


if __name__ == '__main__':
    unittest.main()
