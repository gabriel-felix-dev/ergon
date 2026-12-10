"""Invariantes da população, sem conexão com bancos ou envio de emails."""
from copy import deepcopy
from datetime import date
import csv
from decimal import Decimal
import io
import unittest
from unittest.mock import Mock

from seed_demo import compare_existing, copy_rows, generate, validate


class DemoPopulationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.meta = generate(date(2026, 12, 8))

    def test_population_satisfies_requested_volume_and_plan_rules(self):
        report = validate(self.rows, self.meta)
        self.assertEqual(report['assistencias_por_plano'], {'Basico': 20, 'Premium': 40})
        self.assertGreaterEqual(report['totais']['ClienteConta'], 100)
        self.assertEqual(report['intervalos_por_assistencia']['OrdemServico'], {'min': 10, 'max': 100})
        self.assertEqual(report['intervalos_por_assistencia']['Solicitacao'], {'min': 10, 'max': 100})

    def test_cross_tenant_reference_is_rejected(self):
        rows = deepcopy(self.rows)
        order = rows['OrdemServico'][0]
        order['IdResponsavel'] = next(u['Id'] for u in rows['GerenteAssistencia']
                                      if u['IdAssistenciaTecnica'] != order['IdAssistenciaTecnica'])
        with self.assertRaisesRegex(ValueError, 'Vínculo entre assistências'):
            validate(rows, self.meta)

    def test_payment_divergence_is_rejected(self):
        rows = deepcopy(self.rows)
        rows['PagamentoOS'][0]['Valor'] += 1
        with self.assertRaisesRegex(ValueError, 'Pagamento divergente'):
            validate(rows, self.meta)

    def test_stock_divergence_is_rejected(self):
        rows = deepcopy(self.rows)
        rows['Peca'][0]['Quantidade'] += 1
        with self.assertRaisesRegex(ValueError, 'Estoque inconsistente'):
            validate(rows, self.meta)

    def test_customer_without_devices_is_rejected(self):
        rows = deepcopy(self.rows)
        # Remove aparelhos de um cliente sem OS para preservar os outros vínculos.
        used = {o['IdCliente'] for o in rows['OrdemServico']}
        client = next(c for c in rows['ClienteAssistencia'] if c['Id'] not in used)
        rows['Dispositivo'] = [d for d in rows['Dispositivo'] if d['IdCliente'] != client['Id']]
        with self.assertRaisesRegex(ValueError, 'Cliente sem dispositivos'):
            validate(rows, self.meta)

    def test_existing_batch_must_match_before_idempotent_skip(self):
        compare_existing(self.rows, self.rows)
        changed = deepcopy(self.rows)
        changed['Lancamento'][0]['Valor'] += 1
        with self.assertRaisesRegex(ValueError, 'Lote existente divergente'):
            compare_existing(changed, self.rows)

    def test_basic_plan_cannot_have_manual_expenses(self):
        rows = deepcopy(self.rows)
        entry = next(r for r in rows['Lancamento'] if r['Tipo'] == 'Despesa')
        entry['IdAssistenciaTecnica'] = next(t['id'] for t in self.meta['tenants'] if t['categoria'] == 'Basico')
        with self.assertRaisesRegex(ValueError, 'Lançamento manual no Básico'):
            validate(rows, self.meta)

    def test_copy_supports_pg8000_cursor_without_context_manager(self):
        # Mock deliberadamente não implementa os métodos de context manager.
        cursor = Mock()
        connection = Mock()
        connection.cursor.return_value = cursor
        copy_rows(connection, 'Servico', [{'Id': 7, 'Nome': 'Revisão, limpeza\ne testes',
                                           'ValorUnitario': Decimal('85.90'), 'IdFornecedor': None}])
        args, kwargs = cursor.execute.call_args
        self.assertIn('COPY public."Servico"', args[0])
        self.assertEqual(list(csv.reader(io.StringIO(kwargs['stream'].getvalue()))),
                         [['7', 'Revisão, limpeza\ne testes', '85.90', r'\N']])
        cursor.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
