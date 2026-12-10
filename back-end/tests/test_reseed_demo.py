"""Cobertura e proteções da reconstrução completa da população."""
from copy import deepcopy
from datetime import date
import unittest

import reseed_demo as reseed


class FullPopulationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.meta = reseed.build(date(2026, 12, 10))

    def test_complete_population_and_special_scenarios(self):
        report = reseed.validate(self.rows, self.meta)
        self.assertEqual(report['assistencias_por_plano'], {'Basico': 20, 'Premium': 40})
        for special in report['assistencias_especiais']:
            self.assertTrue(all(special['cobertura'].values()))
            self.assertEqual(special['quantidades']['OrdemServico'], 100)
            self.assertEqual(special['quantidades']['Solicitacao'], 100)
            self.assertGreaterEqual(special['quantidades']['ClienteAssistencia'], 100)

    def test_basic_limit_applies_to_active_team_and_forbids_premium_resources(self):
        team = [r for r in self.rows['GerenteAssistencia'] if r['IdAssistenciaTecnica'] == 1]
        self.assertEqual(sum(r['Ativo'] and r['Tipo'] == 'Gerente' for r in team), 1)
        self.assertEqual(sum(r['Ativo'] and r['Tipo'] == 'Tecnico' for r in team), 5)
        self.assertEqual(sum(not r['Ativo'] for r in team), 2)
        self.assertFalse(any(r['IdAssistenciaTecnica'] == 1 for r in self.rows['Fornecedor']))
        self.assertTrue(all(r['IdOrdemServico'] and r['Tipo'] == 'Receita'
                            for r in self.rows['Lancamento'] if r['IdAssistenciaTecnica'] == 1))

    def test_monthly_charges_are_unique_and_issued_before_due_date(self):
        rows = deepcopy(self.rows)
        charge = next(r for r in rows['CobrancaAssinatura'] if r['Tipo'] == 'Mensalidade')
        rows['CobrancaAssinatura'].append({**charge, 'Id': 999999})
        with self.assertRaisesRegex(ValueError, 'Mensalidade duplicada'):
            reseed.validate(rows, self.meta)

    def test_inactive_customer_cannot_have_pending_order(self):
        rows = deepcopy(self.rows)
        order = next(r for r in rows['OrdemServico'] if r['Status'] == 'Em aberto')
        next(r for r in rows['ClienteAssistencia'] if r['Id'] == order['IdCliente'])['Ativo'] = False
        with self.assertRaisesRegex(ValueError, 'OS pendente vinculada'):
            reseed.validate(rows, self.meta)

    def test_shared_customer_has_two_separate_links(self):
        account = next(r for r in self.rows['ClienteConta'] if r['Email'] == self.meta['shared_client'])
        links = [r for r in self.rows['ClienteAssistencia'] if r['IdConta'] == account['Id']]
        self.assertEqual({r['IdAssistenciaTecnica'] for r in links}, {1, 2})


if __name__ == '__main__':
    unittest.main()
