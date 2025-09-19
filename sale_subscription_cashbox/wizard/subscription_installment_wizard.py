from odoo import models, fields, api, _
from odoo.exceptions import UserError


class SubscriptionInstallmentWizard(models.TransientModel):
    _name = 'subscription.installment.wizard'
    _description = 'Wizard para Gestionar Cuotas de Suscripción'

    session_id = fields.Many2one('cashbox.session', string='Sesión', required=True)
    contract_number = fields.Char(string='No. Contrato', required=True)
    partner_id = fields.Many2one('res.partner', string='Cliente', readonly=True)
    subscription_id = fields.Many2one('sale.order', string='Orden de Suscripción', readonly=True)
    state_filter = fields.Selection([
        ('all', 'Todas'),
        ('pending', 'Pendientes'),
        ('paid', 'Pagadas'),
        ('cancelled', 'Canceladas')
    ], string='Filtrar por Estado', default='pending')

    installment_ids = fields.One2many(
        'subscription.installment.wizard.line',
        'wizard_id',
        string='Cuotas'
    )

    # Campos calculados para resumen
    total_selected = fields.Monetary(
        string='Total Seleccionado',
        compute='_compute_totals',
        currency_field='currency_id'
    )
    count_selected = fields.Integer(
        string='Cuotas Seleccionadas',
        compute='_compute_totals'
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Moneda',
        default=lambda self: self.env.company.currency_id
    )

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        session_id = self.env.context.get('default_session_id')
        if session_id:
            result['session_id'] = session_id
        return result

    @api.onchange('contract_number')
    def _onchange_contract_number(self):
        """Buscar cuotas por número de contrato"""
        if self.contract_number:
            #1. Buscar cuotas por contrato
            installments = self.env['subscription.installment'].search([
                ('contract_number', '=', self.contract_number)
            ])

            if installments:
                #2. Obtener datos del primer registro
                first_installment = installments[0]
                self.partner_id = first_installment.partner_id
                self.subscription_id = first_installment.subscription_id
                self.currency_id = first_installment.currency_id

                #3. Aplicar filtro inicial
                self._load_installments()
            else:
                self.partner_id = False
                self.subscription_id = False
                self.installment_ids = [(5, 0, 0)]  # Limpiar líneas

    @api.onchange('state_filter')
    def _onchange_state_filter(self):
        """Filtrar cuotas por estado"""
        if self.contract_number:
            self._load_installments()

    def _load_installments(self):
        """Cargar cuotas según filtros"""
        if not self.contract_number:
            self.installment_ids = [(5, 0, 0)]  # Limpiar líneas
            return

        domain = [('contract_number', '=', self.contract_number)]

        #1. Aplicar filtro de estado
        if self.state_filter != 'all':
            domain.append(('state', '=', self.state_filter))

        installments = self.env['subscription.installment'].search(domain)

        #2. Limpiar líneas existentes y crear nuevas
        lines = [(5, 0, 0)]
        for installment in installments:
            lines.append((0, 0, {
                'installment_id': installment.id,
                'selected': False,
            }))

        self.installment_ids = lines

    @api.depends('installment_ids.selected', 'installment_ids.amount_total')
    def _compute_totals(self):
        """Calcular totales de cuotas seleccionadas"""
        for wizard in self:
            selected_lines = wizard.installment_ids.filtered('selected')
            wizard.total_selected = sum(selected_lines.mapped('amount_total'))
            wizard.count_selected = len(selected_lines)

    # def action_select_all(self):
    #     """Seleccionar todas las cuotas pendientes"""
    #     for line in self.installment_ids.filtered(lambda l: l.state == 'pending'):
    #         line.selected = True
    #     return {'type': 'ir.actions.do_nothing'}
    #
    # def action_unselect_all(self):
    #     """Deseleccionar todas las cuotas"""
    #     for line in self.installment_ids:
    #         line.selected = False
    #     return {'type': 'ir.actions.do_nothing'}

    def action_process_installments(self):
        """Procesar cuotas seleccionadas: crear facturas y pagos"""
        if not self.installment_ids.filtered('selected'):
            raise UserError("Debe seleccionar al menos una cuota para procesar")

        selected_installments = self.installment_ids.filtered('selected').mapped('installment_id')

        partners = selected_installments.mapped('partner_id')
        if len(partners) > 1:
            raise UserError("Todas las cuotas seleccionadas deben ser del mismo cliente")

        try:
            # 1. Crear factura
            invoice = self._create_invoice_from_installments(selected_installments)

            # 2. Crear pago
            payment = self._create_payment_from_invoice(invoice)

            # 3. Marcar cuotas como pagadas
            self._mark_installments_as_paid(selected_installments, invoice, payment)

            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Éxito',
                    'message': f'Se procesaron {len(selected_installments)} cuotas correctamente. Factura: {invoice.name}',
                    'sticky': False,
                    'next': {'type': 'ir.actions.client', 'tag': 'reload'},
                }
            }

        except Exception as e:
            raise UserError(f"Error al procesar cuotas: {str(e)}")

    def _create_invoice_from_installments(self, installments):
        """Crear factura desde cuotas seleccionadas"""
        partner = installments[0].partner_id

        #1. Crear factura
        invoice_vals = {
            'partner_id': partner.id,
            'move_type': 'out_invoice',
            'invoice_date': fields.Date.today(),
            'invoice_line_ids': [],
        }

        #2. Crear líneas de factura por cada cuota
        for installment in installments:
            line_vals = {
                'name': f'Cuota {installment.name} - Período: {installment.start.strftime("%m/%Y")}',
                'quantity': 1,
                'price_unit': installment.amount_total,
                'account_id': self._get_income_account().id,
            }
            invoice_vals['invoice_line_ids'].append((0, 0, line_vals))

        invoice = self.env['account.move'].create(invoice_vals)

        #3. Configurar términos de pago
        self._ensure_payment_terms(invoice)

        #4. Validar factura
        invoice.action_post()

        return invoice

    def _create_payment_from_invoice(self, invoice):
        """Crear pago para la factura"""
        payment = self.env['account.payment'].create({
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': invoice.partner_id.id,
            'amount': invoice.amount_total,
            'currency_id': invoice.currency_id.id,
            'journal_id': self.session_id.cash_journal_id.id,
            'payment_method_line_id': self.session_id.cash_journal_id.inbound_payment_method_line_ids[0].id,
            'ref': f'Pago cuotas contrato {self.contract_number}',
            'cashbox_session_id': self.session_id.id,
        })

        #1. Confirmar pago
        payment.action_post()

        #2. Reconciliar con la factura
        lines_to_reconcile = payment.line_ids + invoice.line_ids
        lines_to_reconcile = lines_to_reconcile.filtered(
            lambda r: r.account_id == invoice.partner_id.property_account_receivable_id and not r.reconciled
        )
        if lines_to_reconcile:
            lines_to_reconcile.reconcile()

        return payment

    def _mark_installments_as_paid(self, installments, invoice, payment):
        """Marcar cuotas como pagadas"""
        for installment in installments:
            installment.mark_as_paid(
                bank_ref=payment.ref,
                invoice=invoice
            )

    def _get_income_account(self):
        """Obtener cuenta de ingresos"""
        account = self.env['account.account'].search([
            ('account_type', '=', 'income'),
            ('company_id', '=', self.env.company.id)
        ], limit=1)

        if not account:
            account = self.env['account.account'].search([
                ('code', '=like', '4%'),
                ('company_id', '=', self.env.company.id)
            ], limit=1)

        if not account:
            account = self.env['account.account'].search([
                ('name', 'ilike', 'ingreso'),
                ('company_id', '=', self.env.company.id)
            ], limit=1)

        if not account:
            raise UserError(
                "No se encontró una cuenta de ingresos configurada. Por favor configure al menos una cuenta de ingresos en su plan contable.")

        return account

    def _ensure_payment_terms(self, invoice):
        """Asegurar términos de pago"""
        if not invoice.invoice_payment_term_id:
            immediate_term = self.env['account.payment.term'].search([
                ('name', 'ilike', 'Pago inmediato')
            ], limit=1)

            if not immediate_term:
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
            payment_method = self.env['payment.methods'].search([('name', 'ilike', 'Efectivo')])
            if payment_method:
                invoice.write({'payment_methods_id': payment_method.id})


class SubscriptionInstallmentWizardLine(models.TransientModel):
    _name = 'subscription.installment.wizard.line'
    _description = 'Línea del Wizard de Cuotas'

    wizard_id = fields.Many2one('subscription.installment.wizard', ondelete='cascade')
    installment_id = fields.Many2one('subscription.installment', string='Cuota', required=True)
    selected = fields.Boolean(string='Seleccionar', default=False)

    name = fields.Char(related='installment_id.name', string='No. Cuota')
    start = fields.Date(related='installment_id.start', string='Desde')
    end = fields.Date(related='installment_id.end', string='Hasta')
    due = fields.Date(related='installment_id.due', string='Vencimiento')
    amount_internet = fields.Monetary(related='installment_id.amount_internet', string='Internet')
    amount_tv = fields.Monetary(related='installment_id.amount_tv', string='TV')
    amount_total = fields.Monetary(related='installment_id.amount_total', string='Total')
    state = fields.Selection(related='installment_id.state', string='Estado')
    currency_id = fields.Many2one(related='installment_id.currency_id')
    payment_date = fields.Date(related='installment_id.payment_date', string='Fecha Pago')
    invoice_id = fields.Many2one(related='installment_id.invoice_id', string='Factura')
    sale_state = fields.Selection(related='installment_id.subscription_id.state', string='Estado Venta')