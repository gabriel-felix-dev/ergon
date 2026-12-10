"""Calendário de fechamento e vencimento, sem depender de serviços externos."""
from datetime import date, datetime
from unittest import TestCase
from unittest.mock import patch

import services


class BillingCalendarTest(TestCase):
    def test_generation_only_on_last_day_including_leap_year(self):
        for year, month, last_day in ((2026, 11, 30), (2026, 12, 31),
                                      (2027, 2, 28), (2028, 2, 29), (2027, 4, 30)):
            with self.subTest(year=year, month=month), patch('services.generate_charges') as generate:
                for day in range(1, last_day):
                    self.assertEqual(services.generate_due_charges(date(year, month, day)),
                                     {'geradas': 0, 'mes': month, 'ano': year})
                generate.assert_not_called()
                services.generate_due_charges(date(year, month, last_day))
                generate.assert_called_once_with(month % 12 + 1, year + (month == 12))

    def test_due_date_matches_selected_month_even_for_paid_historical_charges(self):
        for month, year, due in ((11, 2026, '2026-11-15'), (12, 2026, '2026-12-15'),
                                  (1, 2027, '2027-01-15'), (2, 2028, '2028-02-15')):
            original = {'Mes': month, 'Ano': year, 'Paga': True, 'DataPagamento': '2026-12-08'}
            result = services.charge_with_due_date(original)
            self.assertEqual(result['DataVencimento'], due)
            self.assertEqual({k: v for k, v in result.items() if k not in ('DataVencimento','Status')}, original)
            self.assertNotIn('DataVencimento', original)

    def test_scheduler_uses_sao_paulo_calendar(self):
        with patch('services.datetime') as clock, patch('services.generate_charges') as generate:
            clock.now.return_value = datetime(2026, 11, 30, 23, 30)
            services.generate_due_charges()
            self.assertEqual(clock.now.call_args.args[0].key, 'America/Sao_Paulo')
            generate.assert_called_once_with(12, 2026)

    def test_status_boundaries_follow_due_date_and_actual_payment_date(self):
        row={'Mes':12,'Ano':2026,'Paga':False,'DataPagamento':None}
        for day,expected in ((14,'Em aberto'),(15,'Em aberto'),(16,'Vencido')):
            self.assertEqual(services.charge_with_due_date(row,date(2026,12,day))['Status'],expected)
        for day,expected in ((14,'Paga'),(15,'Paga'),(16,'Paga em atraso')):
            paid={**row,'Paga':True,'DataPagamento':date(2026,12,day)}
            self.assertEqual(services.charge_with_due_date(paid,date(2027,1,1))['Status'],expected)
        custom={**row,'Tipo':'Avulsa','DataVencimento':date(2026,12,5)}
        self.assertEqual(services.charge_with_due_date(custom,date(2026,12,6))['Status'],'Vencido')

    def test_monthly_complement_uses_due_month_in_portuguese(self):
        self.assertEqual(services.monthly_charge_reference(11,2026),'Mensalidade - novembro/2026')
        self.assertEqual(services.monthly_charge_reference(12,2026),'Mensalidade - dezembro/2026')
        self.assertEqual(services.monthly_charge_reference(2,2028),'Mensalidade - fevereiro/2028')

    def test_legacy_automatic_reference_is_read_without_changing_storage(self):
        row={'Mes':12,'Ano':2026,'Tipo':'Mensalidade','Complemento':'Mensalidade - janeiro/2027'}
        self.assertEqual(services.charge_with_due_date(row)['Complemento'],'Mensalidade - dezembro/2026')
        self.assertEqual(row['Complemento'],'Mensalidade - janeiro/2027')
        for custom in ('','Suporte especial'):
            self.assertEqual(services.charge_with_due_date({**row,'Complemento':custom})['Complemento'],custom)
