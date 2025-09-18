from datetime import timedelta

from odoo import models, fields, api
from odoo.exceptions import UserError


class SimpleSalesWizard(models.TransientModel):
    _name = 'simple.sales.wizard'
    _description = 'Wizard Simple para Ventas'

    session_id = fields.Many2one('cashbox.session', string='Sesión', required=True)
    sale_order_id = fields.Many2one('sale.order', string='Seleccionar Venta', required=True)
    total_amount = fields.Monetary(
        string="Total del Pedido",
        related="sale_order_id.amount_total",
        readonly=True
    )
    currency_id = fields.Many2one(
        'res.currency',
        related="sale_order_id.currency_id",
        string="Moneda",
        readonly=True
    )
    # advance_payment_method = fields.Selection([
    #     ('delivered', 'Factura normal'),
    #     ('percentage', 'Anticipo (porcentaje)'),
    #     ('fixed', 'Anticipo (importe fijo)')
    # ], string='Crear Factura', default='delivered', required=True)

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        session_id = self.env.context.get('default_session_id')
        if session_id:
            result['session_id'] = session_id
        return result

    @api.onchange('session_id')
    def _onchange_session_id(self):
        if self.session_id:
            #1. Filtrar ventas del día
            today = fields.Date.today()
            domain = [
                ('date_order', '>=', today),
                ('date_order', '<', today + timedelta(days=1)),
                ('state', 'in', ['sale', 'done']),
            ]
            return {'domain': {'sale_order_id': domain}}

    def action_process_sale(self):
        """Procesar la venta seleccionada"""
        if not self.sale_order_id:
            raise UserError("Debe seleccionar una venta")

        # 1. Crear factura si no existe
        invoice = self._create_invoice()

        # 2. Crear pago
        payment = self._create_payment(invoice)

        #3. Crear Servicio Externo
        service = self._create_service(invoice)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Éxito',
                'message': f'Venta {self.sale_order_id.name} procesada correctamente',
                'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'reload'},
            }
        }

    def _create_invoice(self):
        """Crear factura para la venta usando el wizard estándar"""
        sale = self.sale_order_id

        #1. Verificar si ya tiene factura en borrador
        draft_invoice = sale.invoice_ids.filtered(lambda inv: inv.state == 'draft')
        if draft_invoice:
            invoice = draft_invoice[0]
            self._ensure_payment_terms(invoice)
            invoice.action_post()
            return invoice

        #2. Verificar si ya tiene factura validada
        posted_invoice = sale.invoice_ids.filtered(lambda inv: inv.state == 'posted')
        if posted_invoice:
            return posted_invoice[0]

        #3. Crear nueva factura
        invoice_wizard = self.env['sale.advance.payment.inv'].with_context(
            active_ids=sale.ids,
            active_model='sale.order'
        ).create({
            'advance_payment_method': 'delivered',
        })

        #4. Crear la factura
        invoice_wizard.create_invoices()

        #5. Obtener la factura generada
        invoice = sale.invoice_ids.filtered(lambda inv: inv.state == 'draft')
        if not invoice:
            raise UserError("No se pudo generar factura para este pedido.")

        invoice = invoice[0]


        # Verificar términos de pago antes de validar
        self._ensure_payment_terms(invoice)
        #
        # # Validar factura
        invoice.action_post()
        return invoice



    def _ensure_payment_terms(self, invoice):
        """Asegurar que los términos de pago estén configurados correctamente"""
        if not invoice.invoice_payment_term_id:
            #1. Buscar término de pago inmediato por defecto
            immediate_term = self.env['account.payment.term'].search([
                ('name', 'ilike', 'Pago inmediato')
            ], limit=1)

            if not immediate_term:
                #2. Crear término básico si no existe
                immediate_term = self.env['account.payment.term'].create({
                    'name': 'Pago Inmediato',
                    'line_ids': [(0, 0, {
                        'value': 'balance',
                        'value_amount': 0,
                        'nb_days': 0,
                        'delay_type': 'days',
                    })]
                })
            invoice.write({'invoice_payment_term_id': immediate_term.id})
        if not invoice.payment_methods_id:
            #3. Buscar metodos de pago
            payment_method = self.env['payment.methods'].search([('name', 'ilike', 'Efectivo')])
            invoice.write({'payment_methods_id': payment_method.id})

    def _create_payment(self, invoice):
        """Crear pago para la factura"""
        #1. Crear pago
        payment = self.env['account.payment'].create({
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': invoice.partner_id.id,
            'amount': invoice.amount_total,
            'currency_id': invoice.currency_id.id,
            'journal_id': self.session_id.cash_journal_id.id,
            'payment_method_line_id': self.session_id.cash_journal_id.inbound_payment_method_line_ids[0].id,
            'ref': f'Pago venta {self.sale_order_id.name}',
            'cashbox_session_id': self.session_id.id,
        })

        #2. Confirmar pago
        payment.action_post()

        # #3. Reconciliar con la factura
        lines_to_reconcile = payment.line_ids + invoice.line_ids
        lines_to_reconcile = lines_to_reconcile.filtered(
            lambda r: r.account_id == invoice.partner_id.property_account_receivable_id and not r.reconciled
        )
        if lines_to_reconcile:
            lines_to_reconcile.reconcile()

        return payment

    def _create_service(self, invoice):
        """Crear servicio externo"""
        project_type_id = self.env['project.project'].search([('name', 'ilike', 'Servicio externo')])
        service = self.env['project.task'].create({
            'name': f'Servicio {self.sale_order_id.name}',
            'partner_id': invoice.partner_id.id,
            'description': f'Servicio de internet',
            'project_id': project_type_id.id
        })
        return service