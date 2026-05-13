
from num2words import num2words

from odoo import models, fields



class AccountPayment(models.Model):
    _inherit = 'account.payment'

    cashbox_session_id = fields.Many2one('cashbox.session', string="Sesión de Caja")
    advance = fields.Monetary('Abono') # se usa para impresion de ticket
    bank_id = fields.Many2one('res.bank', string='Banco')
    credit_card_id = fields.Many2one('credit.card')
    lote = fields.Char(string='Lote')
    payment_file = fields.Binary('Archivo de pago')

    def _get_ticket_values(self):
        hora_local = self.create_date.astimezone().strftime("%I:%M:%S %p")
        create_time = hora_local.replace("AM", "a. m.").replace("PM", "p. m.")
        lines = []
        subtotal = 0
        tax_911 = 0.0
        cruz_roja = 0.0
        iva = 0.0
        total = 0.0
        for invoice in self.reconciled_invoice_ids:
            for invoice_line in invoice.invoice_line_ids:
                if invoice_line.product_id.default_code not in ['02', '99']:
                    line_name_parts = invoice_line.name.split("-", 1)
                    if len(line_name_parts) > 1:
                        description = line_name_parts[0]
                        period = line_name_parts[1]
                    else:
                        description = invoice_line.name
                        period = ""
                    lines.append({'description': description,"period": period,'amount': '%.3f' % invoice_line.price_subtotal})
                    subtotal += invoice_line.price_subtotal
                if invoice_line.product_id.default_code == '02':
                    cruz_roja += invoice_line.price_subtotal
                if invoice_line.product_id.default_code == '99':
                    tax_911 += invoice_line.price_subtotal
            for tax in invoice.tax_totals['groups_by_subtotal']['Subtotal']:
                if tax['tax_group_name'] == 'IVA 13%':
                    iva += tax['tax_group_amount']
            total += invoice.amount_total

        abono_sgt = 0.0
        if self.amount > total:
            abono_sgt = self.amount - total + self.advance

        # if self.advance:
        #     lines.append({'description': "Abono previo", "period": ' ', 'amount': '%.3f' %  self.advance})

        total_ticket = self.amount + self.advance
        entero = int(total_ticket)
        decimal = int(round((total_ticket - entero) * 100))

        # Convertir número a texto en español
        letras = num2words(entero, lang='es').upper()

        # Armar texto final
        amount_in_text = f"{letras} {decimal:02d}/100 COLONES"
        next_installment = self.contract_id.installment_ids.filtered(
            lambda x: x.state in ['pending', 'mora']
        ).sorted(key=lambda x: x.due)[:1] if self.contract_id else self.env['subscription.installment']
        values = {'lines': lines,
                  'amount_in_text': amount_in_text,
                  'subtotal': '%.3f' % subtotal,
                  '911': '%.3f' % tax_911,
                  'cruz_roja': '%.3f' % cruz_roja,
                  'iva': '%.3f' % iva,
                  'total':'%.3f' % total,
                  'create_time': create_time,
                  'abono_next': '%.3f' % abono_sgt,
                  'abono_previo': '%.3f' % self.advance,
                  'change': '%.3f' % 0.0,
                  'next_pay_date': next_installment[0].due.strftime("%d/%m/%Y") if next_installment else ''}

        return values

    def print_ticket(self):
        return self.env.ref('sale_subscription_cashbox.action_ticket_caja_report_payment').report_action(self)
