# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError

state_translation = {
    'draft': 'Borrador',
    'posted': 'Publicado',
    'cancel': 'Cancelado',
}

class SaleInvoiceCreditNotesWizard(models.TransientModel):
    _name = "sale.invoice.credit.notes.wizard"
    _description = 'Facturas de venta y notas de crédito'

    date_start = fields.Date(
        string='Fecha de inicio',
        required=True,
    )
    date_end = fields.Date(
        string='Fecha de fin',
        required=True,
    )

    check_draft = fields.Boolean('Borrador',
                                 help='Si esta opción esta marcada, mostrara los resultados que están en estado borrador.')
    check_posted = fields.Boolean('Publicado', default=True,
                                  help='Si esta opción esta marcada, mostrara los resultados que están en estado abierto.')
    check_cancel = fields.Boolean('Anulado',
                                  help='Si esta opción esta marcada, mostrara los resultados que están en estado anulado.')

    def generate_data(self):
        self.ensure_one()

        domain = [
            ('move_type', 'in', ['out_invoice', 'out_refund']),
            ('invoice_date', '>=', self.date_start),
            ('invoice_date', '<=', self.date_end)
        ]

        states = []

        if self.check_draft:
            states.append('draft')
        if self.check_posted:
            states.append('posted')
        if self.check_cancel:
            states.append('cancel')

        if states:
            domain.append(('state', 'in', states))

        moves = self.env['account.move'].search(domain, order='invoice_date, id')

        lines = []
        for move in moves:
            field = move._fields.get('tipo_documento')
            selection = field.selection if field else []
            if callable(selection):
                selection = selection(move.env)
            selection_dict = dict(selection or [])

            field_fe = move._fields.get('state_tributacion')
            selection_fe = field_fe.selection if field_fe else []
            if callable(selection_fe):
                selection_fe = selection_fe(move.env)
            selection_fe_dict = dict(selection_fe or [])

            # --- Tarifa TV ---
            consu_lines = move.invoice_line_ids.filtered(
                lambda l: l.product_id
                          and l.product_id.detailed_type == 'consu'
            )

            consu_price_unit = sum(consu_lines.mapped('price_unit'))

            # --- PLANES DE INTERNET ---
            plan_field_name = 'price_internet'
            plan_special_prices = {plan_field_name: 0.0}
            plan_lines = move.invoice_line_ids.filtered(
                lambda l: l.product_id
                          and (l.product_id.default_code or '').upper().startswith('PLAN')
            )
            for line in plan_lines:
                plan_special_prices[plan_field_name] += line.price_unit

            # --- Servicios especiales (911, Cruz Roja, etc.) ---
            special_codes = {
                '99': 'price_911',
                '02': 'price_cruz_roja',
                'MORA': 'price_mora',
                'SOPORTE': 'price_soporte',
                'PASUB': 'price_subscription',
                'CAMBIO': 'price_subscription',
            }
            special_prices = {v: 0.0 for v in special_codes.values()}

            service_lines = move.invoice_line_ids.filtered(
                lambda l: l.product_id
                          and l.product_id.default_code in special_codes
            )
            for line in service_lines:
                field_name = special_codes.get(line.product_id.default_code)
                if field_name:
                    special_prices[field_name] += line.price_subtotal

            excluded_special = set(special_codes.keys())

            other_lines = move.invoice_line_ids.filtered(lambda l:
                l.product_id and (l.product_id.default_code or '').strip()
                and l.product_id.detailed_type != 'consu'
                and not (l.product_id.default_code or '').upper().startswith('PLAN')
                and (l.product_id.default_code or '') not in excluded_special)

            others_amount = sum(other_lines.mapped('price_subtotal'))

            tax_lines = move.line_ids.filtered(lambda l: l.tax_line_id)
            iva_13_amount = sum(
                tax_lines.filtered(
                    lambda l: l.tax_line_id.amount == 13
                ).mapped('balance')
            )
            iva_13_amount = float(abs(iva_13_amount or 0.0))
            # IVA 13 BASE%
            iva13_lines = move.invoice_line_ids.filtered(
                lambda l: l.tax_ids.filtered(
                    lambda t: t.amount == 13 and t.type_tax_use in ('sale', 'none')
                )
            )
            iva_13_base_amount = sum(iva13_lines.mapped('price_subtotal'))

            # IVA 0 EXENTO (amount=0 pero NO es exonerado)
            iva0_exento_lines = move.invoice_line_ids.filtered(
                lambda l: l.tax_ids.filtered(
                    lambda t: t.amount == 0
                              and t.type_tax_use in ('sale', 'none')
                              and 'EXONERADO' not in (t.name or '').upper()
                )
            )
            iva_0_exento = sum(iva0_exento_lines.mapped('price_subtotal'))

            # IVA 0 EXONERADO
            iva0_exonerado_lines = move.invoice_line_ids.filtered(
                lambda l: l.tax_ids.filtered(
                    lambda t: t.amount == 0
                              and t.type_tax_use in ('sale', 'none')
                              and 'EXONERADO' in (t.name or '').upper()
                )
            )
            iva_0_exonerado = sum(iva0_exonerado_lines.mapped('price_subtotal'))

            #TOTAL FACTURA
            invoice_total = move.amount_total

            lines.append({
                'tipo_documento': selection_dict.get(move.tipo_documento, move.tipo_documento),
                'sequence': move.sequence or move.name,
                'invoice_reference': move.invoice_id.name if move.invoice_id else "",
                'invoice_status': state_translation.get(move.state, move.state),
                'invoice_fe': selection_fe_dict.get(move.state_tributacion, move.state_tributacion),
                'electronic_invoice_return_message': move.electronic_invoice_return_message,
                'invoice_date': move.invoice_date,
                'vat': move.partner_id.vat or '',
                'state': move.partner_id.state_id.name,
                'contract_name': move.contract_id.display_name or '',
                'partner_name': move.partner_id.name or '',
                'consu_price_unit': float(consu_price_unit or 0.0),
                'price_internet': float(plan_special_prices.get('price_internet') or 0.0),
                'price_911': float(special_prices.get('price_911') or 0.0),
                'price_cruz_roja': float(special_prices.get('price_cruz_roja') or 0.0),
                'price_mora': float(special_prices.get('price_mora') or 0.0),
                'price_soporte': float(special_prices.get('price_soporte') or 0.0),
                'price_subscription': float(special_prices.get('price_subscription') or 0.0),
                'iva_0': float(iva_0_exento or 0.0),
                'iva_0_exonerado': float(iva_0_exonerado or 0.0),
                'iva_13': iva_13_amount,
                'iva_13_base': iva_13_base_amount,
                'others_amount': float(others_amount),
                'invoice_total': float(invoice_total),
            })

        return {
            'date_start': self.date_start,
            'date_end': self.date_end,
            'lines': lines,
        }

    def action_download_xlsx(self):
        self.ensure_one()

        if self.date_end < self.date_start:
            raise UserError(_("La fecha de fin no puede ser menor que la fecha de inicio."))

        return self.env.ref(
            'cr_electronic_invoice.action_report_client_account_status_xlsx'
        ).report_action(self)
