# -*- coding: utf-8 -*-

import logging
from odoo import models, fields, api, _
from num2words import num2words
from pytz import timezone


_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = "account.move"

    session_id = fields.Many2one('cashbox.session', string='Sessión')
    advance = fields.Monetary('Abono') # se usa para impresion de ticket
    amount_cashbox_payment = fields.Monetary()


    def _get_ticket_values(self):
        user_tz = self.env.user.tz or 'UTC'
        hora_local = self.create_date.astimezone(timezone(user_tz)).strftime("%I:%M:%S %p")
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
            abono_sgt = self.amount_cashbox_payment -self.change - total + self.advance

        # if self.advance:
        #     lines.append({'description': "Abono previo", "period": ' ', 'amount': '%.3f' %  self.advance})

        total_ticket = self.amount_total + self.advance
        entero = int(total_ticket)
        decimal = int(round((total_ticket - entero) * 100))

        # Convertir número a texto en español
        letras = num2words(entero, lang='es').upper()
        next_installment = self.contract_id.installment_ids.filtered(lambda x: x.state in ['pending', 'mora']).sorted(key=lambda x: x.due)[:1]

        # Armar texto final
        amount_in_text = f"{letras} {decimal:02d}/100 COLONES"
        values = {'lines': lines,
                  'cashier': self.create_uid.name[0:4],
                  'amount_in_text': amount_in_text,
                  'subtotal': '%.2f' % subtotal,
                  '911': '%.2f' % tax_911,
                  'cruz_roja': '%.2f' % cruz_roja,
                  'iva': '%.2f' % iva,
                  'total':'%.2f' % total,
                  'create_time': create_time,
                  'total_payment': '%.2f' % self.amount_cashbox_payment,
                  'abono_next': '%.2f' % abs(abono_sgt),
                  'abono_previo': '%.2f' % self.advance,
                  'next_pay_date': next_installment[0].due.strftime("%d/%m/%Y") if next_installment else '',
                  'next_quote_date': next_installment[0].start.strftime("%d/%m/%Y") if next_installment else '',
                  'change': '%.2f' % abs(self.change)}

        return values

    def print_ticket_invoice(self):
        return self.env.ref('sale_subscription_cashbox.action_ticket_caja_report_invoice').report_action(self)
