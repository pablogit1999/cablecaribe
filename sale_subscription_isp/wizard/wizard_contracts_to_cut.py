# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later

import base64
import io

from odoo import models, fields
from odoo.exceptions import UserError

try:
    from openpyxl import Workbook
except ImportError:
    raise UserError("Debe instalar openpyxl para exportar Excel")


class WizardContractsToCut(models.TransientModel):
    _name = 'wizard.contracts.to.cut'
    _description = 'Contratos próximos a cortar'


    date = fields.Date(string="Fecha", default=fields.Date.context_today)
    file_name = fields.Char()
    file_data = fields.Binary(string="Archivo Excel")

    def action_generate_excel(self):
        SaleOrder = self.env['sale.order']

        installments_to_cut = SaleOrder._get_installments_to_cut(self.date)

        if not installments_to_cut:
            raise UserError("No existen contratos próximos a cortar.")

        wb = Workbook()
        ws = wb.active
        ws.title = "Contratos próximos a cortar"

        # Encabezados
        ws.append([
            "Contrato",
            "Cliente",
            "Estado contrato",
            "# Cuotas pendiente",
            "Fecha cuota mas antigua",
            "Planes",
            "Mora",
            "Otros",
            "Total pendiente",
        ])
        # Agrupación por contrato
        aggregated = {}  # order_id -> data

        for inst in installments_to_cut:
            contract = inst.subscription_id
            if not contract:
                continue

            data = aggregated.setdefault(contract.id, {
                'contract': contract,
                'count': 0,
                'planes': 0.0,
                'mora': 0.0,
                'otro': 0.0,
                'total': 0.0,
                'oldest_installment': inst,
            })

            data['otros'] = 0
            data['count'] += 1
            if inst.name.startswith('2'):
                data['planes'] += inst.amount_total
                data['total'] += inst.amount_total
            elif inst.name.startswith('3'):
                data['mora'] += inst.amount_total
                data['total'] += inst.amount_total
            else:
                data['otros'] += inst.amount_total
                data['total'] += inst.amount_total

            # Detectar la cuota más antigua
            if inst.start and (
                    not data['oldest_installment'].start
                    or inst.start < data['oldest_installment'].start
            ):
                data['oldest_installment'] = inst

        # Escribir Excel (1 fila por contrato)
        for data in aggregated.values():
            contract = data['contract']
            oldest = data['oldest_installment']

            state_label = dict(
                contract._fields['subscription_state'].selection
            ).get(contract.subscription_state, '')

            ws.append([
                contract.contract_number,
                contract.partner_id.name,
                state_label,
                data['count'],  # Nº de cuotas para cortar
                data['oldest_installment'].start.strftime("%d/%m/%Y"),
                data['planes'],
                data['mora'],
                data['otro'],
                round(data['total'], 2),
            ])

        # Guardar Excel en memoria
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        self.file_name = "contratos_proximos_a_corte.xlsx"
        self.file_data = base64.b64encode(buffer.read())

        return {
            'type': 'ir.actions.act_url',
            'url': f"/web/content/{self._name}/{self.id}/file_data/{self.file_name}?download=true",
            'target': 'self',
        }