"""Migrações de OS e preços em PostgreSQL LOCAL vazio e descartável ergon_migration_test."""
import os
from pathlib import Path
import unittest
from urllib.parse import urlparse

from db import _connect


class OrderMigrationTest(unittest.TestCase):
    def test_preserves_legacy_orders_values_stock_and_tenant_keys(self):
        url = urlparse(os.environ.get('DATABASE_URL', ''))
        if url.path != '/ergon_migration_test' or url.hostname not in ('localhost','127.0.0.1'):
            raise RuntimeError('Use somente PostgreSQL LOCAL vazio ergon_migration_test')
        scripts = Path(__file__).resolve().parents[2] / 'data-base' / 'script'
        c = _connect()
        self.addCleanup(c.close)
        c.autocommit = True
        cur = c.cursor()
        for name in ('script-ergon.sql','migracao-001-multi-tenant.sql'):
            cur.execute((scripts / name).read_text(encoding='utf-8'))
        cur.execute('''INSERT INTO public."AssistenciaTecnica" ("Nome","Documento","Email","Telefone","Endereco","IdPlanoAssinatura")
            VALUES ('Teste','teste','teste@test.local','11','Rua',1);
            INSERT INTO public."GerenteAssistencia" ("IdAssistenciaTecnica","Nome","Email","Celular","SenhaHash","Tipo")
            VALUES (1,'Teste','teste@test.local','11','hash','Gerente');
            INSERT INTO public."ClienteConta" ("Email") VALUES ('cliente@test.local');
            INSERT INTO public."ClienteAssistencia" ("IdAssistenciaTecnica","IdConta","Nome","Celular") VALUES (1,1,'Cliente','11');
            INSERT INTO public."Dispositivo" ("IdAssistenciaTecnica","IdCliente","Marca","Modelo","Tipo") VALUES (1,1,'X','Y','Notebook');
            INSERT INTO public."Peca" ("IdAssistenciaTecnica","Nome","Marca","Modelo","Quantidade") VALUES (1,'Tela','X','Y',7);
            INSERT INTO public."OrdemServico" ("IdAssistenciaTecnica","IdCliente","IdDispositivo","IdResponsavel","Diagnostico","ValorMaoObra","ValorPeca","DataRecebimento","DataPrevista","IdPeca","Status")
            VALUES (1,1,1,1,'Teste',100,50,'2026-12-01','2026-12-05',1,'Aguardando pagamento'),
                   (1,1,1,1,'Teste',100,50,'2026-12-01','2026-12-05',1,'Cancelada'),
                   (1,1,1,1,'Teste',100,50,'2026-12-01','2026-12-05',NULL,'Paga');''')
        cur.execute((scripts / 'migracao-002-os-pecas-conclusao.sql').read_text(encoding='utf-8'))
        cur.execute('SELECT "Status","DataConclusao","ValorPeca" FROM public."OrdemServico" ORDER BY "Id"')
        rows = cur.fetchall()
        self.assertEqual([r[0] for r in rows],['Concluída','Cancelada','Paga'])
        self.assertTrue(all(r[1] is None and r[2] == 50 for r in rows))
        cur.execute('SELECT "IdOrdemServico","IdPeca","Quantidade" FROM public."OrdemServicoPeca" ORDER BY "IdOrdemServico"')
        self.assertEqual([tuple(r) for r in cur.fetchall()],[(1,1,1),(2,1,1)])
        cur.execute('SELECT "Quantidade" FROM public."Peca"')
        self.assertEqual(cur.fetchone()[0],7)
        cur.execute('SELECT relrowsecurity FROM pg_class WHERE oid=\'public."OrdemServicoPeca"\'::regclass')
        self.assertTrue(cur.fetchone()[0])
        cur.execute((scripts / 'migracao-003-preco-unitario-os.sql').read_text(encoding='utf-8'))
        cur.execute('SELECT "ValorUnitario" FROM public."OrdemServicoPeca"')
        self.assertTrue(all(row[0] is None for row in cur.fetchall()))
        cur.execute('SELECT SUM("ValorPeca") FROM public."OrdemServico"')
        self.assertEqual(cur.fetchone()[0],150)
        cur.execute('SELECT "Quantidade" FROM public."Peca"')
        self.assertEqual(cur.fetchone()[0],7)
        cur.execute('''UPDATE public."OrdemServicoPeca" SET "ValorUnitario"=25 WHERE "IdPeca"=1;
            INSERT INTO public."Peca" ("IdAssistenciaTecnica","Nome","Marca","Modelo","Quantidade")
            VALUES (1,'Divergente','X','Y',5),(1,'Sem preço','X','Y',3);
            INSERT INTO public."OrdemServicoPeca" ("IdAssistenciaTecnica","IdOrdemServico","IdPeca","Quantidade","ValorUnitario")
            VALUES (1,1,2,1,10),(1,2,2,1,20);''')
        cur.execute((scripts / 'migracao-004-preco-cadastro-peca.sql').read_text(encoding='utf-8'))
        cur.execute('SELECT "ValorUnitario" FROM public."Peca" ORDER BY "Id"')
        self.assertEqual([row[0] for row in cur.fetchall()],[25,None,None])
        cur.execute('SELECT SUM("ValorPeca") FROM public."OrdemServico"')
        self.assertEqual(cur.fetchone()[0],150)
