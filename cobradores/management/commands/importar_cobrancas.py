'''Import the owner's collection spreadsheet into the system.

Reads the ``neguin`` and ``Pinto`` sheets (daily collection logs), loads
them into :class:`cobradores.models.DailyCollection` / ``Vale`` under a
single store, and prints a validation summary comparing the imported
totals with the spreadsheet and the resulting billing consolidation.

Usage:
    manage.py importar_cobrancas "Cobrança Neguin E PINTO.xlsx"
    manage.py importar_cobrancas planilha.xlsx --tenant crediario-pai-e-filho
'''

import glob
import os
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cobradores.models import Cobrador, DailyCollection, Vale
from tenants.models import Tenant

# Spreadsheet tab -> collector name.
SHEET_TO_COLLECTOR = {'neguin': 'Neguin', 'Pinto': 'Pinto'}

# Column indexes (0-based) in the daily logs: A=note, B=date, C=collected,
# D=commission (ignored, recomputed), E=advance, F=balance (ignored).
COL_NOTE, COL_DATE, COL_COLLECTED, COL_ADVANCE = 0, 1, 2, 4


def _money(value):
    '''Coerce a spreadsheet cell to a Decimal, treating junk/blank as zero.'''
    if isinstance(value, str):
        value = value.strip().replace('R$', '').replace(' ', '')
        value = value.replace('.', '').replace(',', '.') if ',' in value \
            else value
    if value in (None, ''):
        return Decimal('0.00')
    try:
        return Decimal(str(round(float(value), 2)))
    except (ValueError, TypeError):
        return Decimal('0.00')


def _note(value):
    return value.strip() if isinstance(value, str) else ''


class Command(BaseCommand):
    help = 'Importa o histórico de cobranças da planilha (abas neguin e Pinto).'

    def add_arguments(self, parser):
        parser.add_argument('arquivo', help='Caminho do arquivo .xlsx.')
        parser.add_argument(
            '--tenant', default='crediario-pai-e-filho',
            help='Slug da loja de destino.',
        )
        parser.add_argument(
            '--tenant-name', default='Crediário Pai e Filho',
            help='Nome da loja, caso precise ser criada.',
        )

    def _resolve_path(self, arquivo):
        if os.path.exists(arquivo):
            return arquivo
        candidates = glob.glob('*.xlsx')
        if len(candidates) == 1:
            return candidates[0]
        raise CommandError(
            f'Arquivo não encontrado: {arquivo!r}. '
            f'Planilhas no diretório: {candidates or "nenhuma"}.'
        )

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            import openpyxl
        except ImportError:
            raise CommandError('openpyxl não instalado (pip install openpyxl).')

        path = self._resolve_path(options['arquivo'])
        workbook = openpyxl.load_workbook(path, data_only=True)

        tenant, created = Tenant.objects.get_or_create(
            slug=options['tenant'],
            defaults={'name': options['tenant_name']},
        )
        self.stdout.write(
            f'Loja: {tenant.name} ({"criada" if created else "existente"})\n'
        )

        for sheet_name, collector_name in SHEET_TO_COLLECTOR.items():
            if sheet_name not in workbook.sheetnames:
                self.stdout.write(self.style.WARNING(
                    f'Aba {sheet_name!r} não encontrada — pulando.'
                ))
                continue
            self._import_sheet(
                workbook[sheet_name], tenant, collector_name
            )

        self._print_billing(tenant)

    def _import_sheet(self, worksheet, tenant, collector_name):
        collector, _ = Cobrador.objects.get_or_create(
            tenant=tenant, name=collector_name,
            defaults={'commission_rate': Decimal('8.00')},
        )
        # Idempotent reload: wipe this collector's imported history.
        DailyCollection.objects.filter(collector=collector).delete()
        Vale.objects.filter(collector=collector).delete()

        # Aggregate per day (the 15th appears twice, across two cycles).
        aggregated = defaultdict(
            lambda: {'collected': Decimal('0.00'),
                     'advance': Decimal('0.00'), 'note': ''}
        )
        sheet_collected = Decimal('0.00')
        for row in worksheet.iter_rows(values_only=True):
            if len(row) <= COL_ADVANCE:
                continue
            day = row[COL_DATE]
            if not isinstance(day, datetime):
                continue
            day = day.date()
            collected = _money(row[COL_COLLECTED])
            advance = _money(row[COL_ADVANCE])
            note = _note(row[COL_NOTE])
            sheet_collected += collected

            bucket = aggregated[day]
            bucket['collected'] += collected
            bucket['advance'] += advance
            if not bucket['note'] and note:
                bucket['note'] = note

        dailies, vales = [], []
        for day, data in aggregated.items():
            dailies.append(DailyCollection(
                tenant=tenant, collector=collector, date=day,
                note=data['note'][:200], amount_collected=data['collected'],
            ))
            if data['advance'] > 0:
                vales.append(Vale(
                    tenant=tenant, collector=collector, date=day,
                    description=(data['note'] or 'Vale (importado)')[:200],
                    amount=data['advance'],
                ))
        DailyCollection.objects.bulk_create(dailies)
        Vale.objects.bulk_create(vales)

        stored = sum((d.amount_collected for d in dailies), Decimal('0.00'))
        status = self.style.SUCCESS('OK') if stored == sheet_collected \
            else self.style.ERROR('DIVERGE')
        self.stdout.write(
            f'{collector_name}: {len(dailies)} dias, {len(vales)} vales | '
            f'cobrado planilha=R$ {sheet_collected} | '
            f'importado=R$ {stored} [{status}]'
        )

    def _print_billing(self, tenant):
        from faturamento.services import available_years, year_report

        self.stdout.write('\nFaturamento consolidado (recalculado):')
        for year in available_years(tenant):
            totals = year_report(tenant, year)['totals']
            self.stdout.write(
                f'  {year}: cobrado=R$ {totals["total_collected"]} | '
                f'comissão=R$ {totals["total_commission"]} | '
                f'vales=R$ {totals["total_advances"]} | '
                f'líquido=R$ {totals["net"]}'
            )
