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


class WizardContractsInventory(models.TransientModel):
    _name = 'wizard.contracts.inventory'
    _description = 'Inventario de contratos'


    file_name = fields.Char()
    file_data = fields.Binary(string="Archivo Excel")

    def action_generate_excel(self):
        SaleOrder = self.env['sale.order']

        contracts = SaleOrder.search([('subscription_state','in', ['3_progress', '8_cut', '9_to_install', '14_courtesy','11_removed','12_rejected','6_churn','10_to_reinstall'])])


        wb = Workbook()
        ws = wb.active
        ws.title = "Contratos próximos a cortar"

        # Encabezados
        ws.append([
            "Contrato",
            "Cliente",
            "Estado contrato",
            "Plan",
            "Tipo Plan",
            "Total Plan",
            "Onu Serial",
            "Serial",
            "Nap",
            "Precinto"
            "Fecha de corte"
        ])

        for contract in contracts:


            state_label = dict(
                contract._fields['subscription_state'].selection
            ).get(contract.subscription_state, '')
            plan_type = dict(contract._fields['plan_type'].selection
            ).get(contract.plan_type, '')

            ws.append([
                contract.contract_number,
                contract.partner_id.name,
                state_label,
                contract.plan_id.name,
                plan_type,
                contract.amount_total_plan,
                contract.onu_serial_id.name,
                contract.serial_no,
                contract.nap,
                contract.precinto,
                contract.cut_date
                # data['count'],  # Nº de cuotas para cortar
                # data['oldest_installment'].start.strftime("%d/%m/%Y"),
                # data['planes'],
                # data['mora'],
                # data['otros'],
                # round(data['total'], 2),
            ])

        # Guardar Excel en memoria
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        self.file_name = "inventario_contratos.xlsx"
        self.file_data = base64.b64encode(buffer.read())

        return {
            'type': 'ir.actions.act_url',
            'url': f"/web/content/{self._name}/{self.id}/file_data/{self.file_name}?download=true",
            'target': 'self',
        }