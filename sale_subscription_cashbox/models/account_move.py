# -*- coding: utf-8 -*-

import logging
from odoo import models, fields, api, _
from num2words import num2words

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = "account.move"

    session_id = fields.Many2one('cashbox.session', string='Sessión')
    advance = fields.Monetary('Abono') # se usa para impresion de ticket
    amount_cashbox_payment = fields.Monetary()


    def _get_ticket_values(self):
        hora_local = self.create_date.astimezone().strftime("%I:%M:%S %p")
        create_time = hora_local.replace("AM", "a. m.").replace("PM", "p. m.")
        lines = []
        subtotal = 0
        tax_911 = 0.0
        cruz_roja = 0.0
        iva = 0.0
        total = 0.0
        for invoice_line in self.invoice_line_ids:
            if invoice_line.product_id.default_code not in ['02', '99']:
                if len(invoice_line.name.split("-")) > 0:
                    description = invoice_line.name.split("-")[0]
                    period = invoice_line.name.split("-")[1]
                else:
                    description = invoice_line.name
                    period = ""
                lines.append({'description': description,"period": period,'amount': '%.3f' % invoice_line.price_subtotal})
                subtotal += invoice_line.price_subtotal
            if invoice_line.product_id.default_code == '02':
                cruz_roja += invoice_line.price_subtotal
            if invoice_line.product_id.default_code == '99':
                tax_911 += invoice_line.price_subtotal
        for tax in self.tax_totals['groups_by_subtotal']['Subtotal']:
            if tax['tax_group_name'] == 'IVA 13%':
                iva += tax['tax_group_amount']
        total += self.amount_total

        abono_sgt = 0.0
        if self.amount_cashbox_payment > total:
            abono_sgt = self.amount_cashbox_payment - total + self.advance

        # if self.advance:
        #     lines.append({'description': "Abono previo", "period": ' ', 'amount': '%.3f' %  self.advance})

        total_ticket = self.amount_total + self.advance
        entero = int(total_ticket)
        decimal = int(round((total_ticket - entero) * 100))

        # Convertir número a texto en español
        letras = num2words(entero, lang='es').upper()

        # Armar texto final
        amount_in_text = f"{letras} {decimal:02d}/100 COLONES"
        values = {'lines': lines,
                  'amount_in_text': amount_in_text,
                  'subtotal': '%.3f' % subtotal,
                  '911': '%.3f' % tax_911,
                  'cruz_roja': '%.3f' % cruz_roja,
                  'iva': '%.3f' % iva,
                  'total':'%.3f' % total,
                  'create_time': create_time,
                  'abono_next': '%.3f' % abono_sgt,
                  'abono_previo': '%.3f' % self.advance}

        return values

    def print_ticket_invoice(self):
        return self.env.ref('sale_subscription_cashbox.action_ticket_caja_report_invoice').report_action(self)
