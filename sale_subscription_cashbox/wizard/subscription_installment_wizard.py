from odoo import models, fields, api, _
from odoo.exceptions import UserError


class SubscriptionInstallmentWizard(models.TransientModel):
    _name = 'subscription.installment.wizard'
    _description = 'Wizard para Gestionar Cuotas de Suscripción'

    session_id = fields.Many2one('cashbox.session', string='Sesión', required=True)

    search_type = fields.Selection([
        ('contract', 'Por Número de Contrato'),
        ('partner', 'Por Cliente (Nombre o Cédula)')
    ], string='Tipo de Búsqueda', default='contract', required=True)

    contract_number = fields.Char(string='No. Contrato')

    partner_search = fields.Char(string='Buscar Cliente')
    available_contract_ids = fields.Many2many('sale.order',
                                              string='Contratos Disponibles')
    selected_contract = fields.Many2one('sale.order', string='Seleccionar Contrato')

    partner_id = fields.Many2one('res.partner', string='Cliente', readonly=True)
    subscription_id = fields.Many2one('sale.order', string='Orden de Suscripción', readonly=True)
    state_filter = fields.Selection([
        ('all', 'Todas'), ('pending', 'Pendientes'),
        ('paid', 'Pagadas'), ('mora', 'En Mora'), ('cancelled', 'Canceladas')
    ], string='Filtrar por Estado', default='pending')

    # NUEVA CAMPO: Método de pago
    payment_method_id = fields.Many2one(
        'payment.methods',
        string='Método de Pago',
        required=True,
    )

    installment_ids = fields.One2many(
        'subscription.installment.wizard.line', 'wizard_id', string='Cuotas')

    total_selected = fields.Monetary(
        string='Total Seleccionado', compute='_compute_totals', currency_field='currency_id')
    count_selected = fields.Integer(
        string='Cuotas Seleccionadas', compute='_compute_totals')
    currency_id = fields.Many2one(
        'res.currency', string='Moneda', default=lambda self: self.env.company.currency_id)

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        session_id = self.env.context.get('default_session_id')
        if session_id:
            result['session_id'] = session_id
        default_payment_method = self.env['payment.methods'].search([
            ('name', '=', 'Efectivo')
        ], limit=1)
        if default_payment_method:
            result['payment_method_id'] = default_payment_method.id
        return result

    @api.onchange('contract_number')
    def _onchange_contract_number(self):
        if self.search_type == 'contract':
            self._load_installments_by_contract_number()

    def _load_installments_by_contract_number(self):
        if self.contract_number:
            installments = self.env['subscription.installment'].search([
                ('contract_number', '=', self.contract_number)
            ])
            if installments:
                first_installment = installments[0]
                self.partner_id = first_installment.partner_id
                self.subscription_id = first_installment.subscription_id
                self.currency_id = first_installment.currency_id

                domain = [('contract_number', '=', self.contract_number)]
                if self.state_filter != 'all':
                    domain.append(('state', '=', self.state_filter))

                filtered_installments = self.env['subscription.installment'].search(domain)
                lines = [(5, 0, 0)] + [(0, 0, {'installment_id': inst.id}) for inst in filtered_installments]
                self.installment_ids = lines
            else:
                self.partner_id = False
                self.subscription_id = False
                self.installment_ids = [(5, 0, 0)]
        else:
            self.partner_id = False
            self.subscription_id = False
            self.installment_ids = [(5, 0, 0)]

    @api.onchange('partner_search')
    def _onchange_partner_search(self):
        self.selected_contract = False
        if self.search_type == 'partner' and self.partner_search:
            contracts = self.env['sale.order'].search([
                ('is_subscription', '=', True),
                ('installment_ids', '!=', False),
                '|', ('partner_id.name', 'ilike', self.partner_search),
                ('partner_id.vat', 'ilike', self.partner_search)
            ])
            self.available_contract_ids = [(6, 0, contracts.ids)]
        else:
            self.available_contract_ids = [(5, 0, 0)]

    @api.onchange('selected_contract')
    def _onchange_selected_contract(self):
        if self.search_type == 'partner':
            self._load_installments_by_selected_contract()

    def _load_installments_by_selected_contract(self):
        if self.selected_contract:
            contract = self.selected_contract
            self.partner_id = contract.partner_id
            self.subscription_id = contract
            self.currency_id = contract.currency_id

            domain = [('subscription_id', '=', contract.id)]
            if self.state_filter != 'all':
                domain.append(('state', '=', self.state_filter))

            installments = self.env['subscription.installment'].search(domain)
            lines = [(5, 0, 0)] + [(0, 0, {'installment_id': inst.id}) for inst in installments]
            self.installment_ids = lines
        else:
            self.partner_id = False
            self.subscription_id = False
            self.installment_ids = [(5, 0, 0)]

    @api.onchange('state_filter')
    def _onchange_state_filter(self):
        if self.search_type == 'contract':
            self._load_installments_by_contract_number()
        elif self.search_type == 'partner':
            self._load_installments_by_selected_contract()

    @api.onchange('search_type')
    def _onchange_search_type(self):
        self.contract_number = False
        self.partner_search = False
        self.selected_contract = False
        self.partner_id = False
        self.subscription_id = False
        self.installment_ids = [(5, 0, 0)]
        self.available_contract_ids = [(5, 0, 0)]

    @api.depends('installment_ids.selected', 'installment_ids.amount_total')
    def _compute_totals(self):
        for wizard in self:
            selected_lines = wizard.installment_ids.filtered('selected')
            wizard.total_selected = sum(selected_lines.mapped('amount_total'))
            wizard.count_selected = len(selected_lines)

    def action_process_installments(self):
        if not self.installment_ids.filtered('selected'):
            raise UserError("Debe seleccionar al menos una cuota para procesar")

        selected_installments = self.installment_ids.filtered('selected').mapped('installment_id')

        # Validar que no sean cuotas de cortesía (gratis)
        courtesy_installments = selected_installments.filtered(lambda x: x.is_installation_fee and x.is_courtesy)
        if courtesy_installments:
            raise UserError(
                "No puede procesar cuotas de instalación que son cortesía (ya están pagadas y son gratuitas)")

        # NUEVA VALIDACIÓN: Verificar si hay cuotas de mora pendientes
        subscriptions_with_installments = selected_installments.mapped('subscription_id')
        for subscription in subscriptions_with_installments:
            pending_overdue = self.env['subscription.installment'].get_pending_overdue_fees(subscription.id)
            if pending_overdue:
                # Verificar si las cuotas seleccionadas incluyen las moras pendientes
                selected_overdue = selected_installments.filtered('is_overdue_fee')
                pending_overdue_ids = set(pending_overdue.ids)
                selected_overdue_ids = set(selected_overdue.ids)

                if not pending_overdue_ids.issubset(selected_overdue_ids):
                    unpaid_overdue_names = pending_overdue.filtered(lambda x: x.id not in selected_overdue_ids).mapped(
                        'name')
                    raise UserError(
                        f"El contrato {subscription.contract_number} tiene cuotas de mora pendientes que deben pagarse primero:\n"
                        f"Cuotas de mora: {', '.join(unpaid_overdue_names)}\n\n"
                        f"Debe incluir todas las cuotas de mora en la selección antes de procesar otras cuotas."
                    )

        partners = selected_installments.mapped('partner_id')
        if len(partners) > 1:
            raise UserError("Todas las cuotas seleccionadas deben ser del mismo cliente")

        try:
            invoice = self._create_invoice_from_installments(selected_installments)
            payment = self._create_payment_from_invoice(invoice)
            self._mark_installments_as_paid(selected_installments, invoice, payment)

            # Contar tipos de cuotas procesadas
            installation_count = len(selected_installments.filtered('is_installation_fee'))
            overdue_count = len(selected_installments.filtered('is_overdue_fee'))

            service_message = ""
            if installation_count > 0:
                service_message += f" Se crearon {installation_count} servicios de instalación."
            if overdue_count > 0:
                service_message += f" Se pagaron {overdue_count} cuotas de mora."
                # Reactivar servicios cortados si se pagaron todas las moras
                self._reactivate_services_if_no_overdue(subscriptions_with_installments)

            return {
                'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {
                    'title': 'Éxito',
                    'message': f'Se procesaron {len(selected_installments)} cuotas. Factura: {invoice.name}{service_message}',
                    'sticky': False, 'next': {'type': 'ir.actions.client', 'tag': 'reload'},
                }
            }
        except Exception as e:
            raise UserError(f"Error al procesar cuotas: {str(e)}")

    def _create_invoice_from_installments(self, installments):
        partner = installments[0].partner_id
        invoice_vals = {
            'partner_id': partner.id, 'move_type': 'out_invoice',
            'invoice_date': fields.Date.today(), 'invoice_line_ids': [],'payment_methods_id': self.payment_method_id.id,
        }

        # Agrupar por tipo de componente
        total_911 = sum(installments.mapped('tax_911'))
        total_red_cross = sum(installments.mapped('tax_red_cross'))

        # Obtener cuentas contables
        income_account = self._get_income_account()
        tax_account = self._get_tax_account()

        # Buscar productos
        internet_product = self.env['product.product'].search(
            ['|', ('name', 'ilike', 'internet'), ('default_code', '=', 'INTERNET')], limit=1)
        tv_product = self.env['product.product'].search(
            ['|', ('name', 'ilike', 'television'), ('default_code', '=', 'TV')], limit=1)
        sop_product = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)
        pasub_product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
        mora_product = self.env['product.product'].search([('default_code', '=', 'MORA')], limit=1)
        tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
        tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)

        for installment in installments:
            # Determinar tipo de cuota y facturar apropiadamente
            if installment.is_overdue_fee:
                # Cuota de mora - usar producto MORA
                invoice_vals['invoice_line_ids'].append((0, 0, {
                    'name': f'Mora por Cuota Vencida - {installment.name} - Contrato: {installment.contract_number}',
                    'product_id': mora_product.id if mora_product else False,
                    'quantity': 1,
                    'price_unit': installment.amount_total,
                    'account_id': income_account.id,
                    'tax_ids': [(6, 0, mora_product.taxes_id.ids)] if mora_product else [],
                }))
            elif installment.is_installation_fee:
                # Cuota de instalación - usar producto PASUB
                invoice_vals['invoice_line_ids'].append((0, 0, {
                    'name': f'Instalación de Servicio - Cuota {installment.name} - Contrato: {installment.contract_number}',
                    'product_id': pasub_product.id if pasub_product else False,
                    'quantity': 1,
                    'price_unit': installment.amount_total,
                    'account_id': income_account.id,
                    'tax_ids': [(6, 0, pasub_product.taxes_id.ids)] if pasub_product else [],
                }))
            else:
                # Cuotas de servicio normal - descomponer en componentes
                if installment.amount_internet > 0:
                    invoice_vals['invoice_line_ids'].append((0, 0, {
                        'name': f'Servicio Internet - Cuota {installment.name} - Período: {installment.start.strftime("%m/%Y")}',
                        'product_id': internet_product.id if internet_product else False,
                        'quantity': 1,
                        'price_unit': installment.amount_internet,
                        'account_id': income_account.id,
                        'tax_ids': [(6, 0, internet_product.taxes_id.ids)] if internet_product else [],
                    }))

                if installment.amount_tv > 0:
                    invoice_vals['invoice_line_ids'].append((0, 0, {
                        'name': f'Servicio TV - Cuota {installment.name} - Período: {installment.start.strftime("%m/%Y")}',
                        'product_id': tv_product.id if tv_product else False,
                        'quantity': 1,
                        'price_unit': installment.amount_tv,
                        'account_id': income_account.id,
                        'tax_ids': [(6, 0, tv_product.taxes_id.ids)] if tv_product else [],
                    }))

                if installment.amount_sop > 0:
                    invoice_vals['invoice_line_ids'].append((0, 0, {
                        'name': f'Soporte Técnico - Cuota: {installment.name}',
                        'product_id': sop_product.id if sop_product else False,
                        'quantity': 1,
                        'price_unit': installment.amount_sop,
                        'account_id': income_account.id,
                        'tax_ids': [(6, 0, sop_product.taxes_id.ids)] if sop_product else [],
                    }))

        # Agregar impuestos adicionales solo para cuotas de servicio
        service_installments = installments.filtered(lambda x: not x.is_installation_fee)
        if service_installments and total_911 > 0:
            invoice_vals['invoice_line_ids'].append((0, 0, {
                'name': f'Impuesto 911 - Cuotas: {", ".join(service_installments.mapped("name"))}',
                'product_id': tax_911_product.id if tax_911_product else False,
                'quantity': 1,
                'price_unit': total_911,
                'account_id': tax_account.id,
                'tax_ids': [],
            }))

        if service_installments and total_red_cross > 0:
            invoice_vals['invoice_line_ids'].append((0, 0, {
                'name': f'Cruz Roja - Cuotas: {", ".join(service_installments.mapped("name"))}',
                'product_id': tax_red_cross_product.id if tax_red_cross_product else False,
                'quantity': 1,
                'price_unit': total_red_cross,
                'account_id': tax_account.id,
                'tax_ids': [],
            }))

        invoice = self.env['account.move'].create(invoice_vals)
        self._ensure_payment_terms(invoice)
        invoice.action_post()
        return invoice

    def _create_payment_from_invoice(self, invoice):
        payment_method_line = self.session_id.cash_journal_id.inbound_payment_method_line_ids[:1]
        if not payment_method_line:
            raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")

        payment = self.env['account.payment'].create({
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': invoice.partner_id.id,
            'amount': invoice.amount_total,
            'currency_id': invoice.currency_id.id,
            'journal_id': self.session_id.cash_journal_id.id,
            'payment_method_line_id': payment_method_line.id,
            'cashbox_session_id': self.session_id.id,
            'ref': f'Pago cuotas contrato {self.subscription_id.name if self.subscription_id else self.contract_number}',
        })
        payment.action_post()

        # Conciliar pago con factura
        lines_to_reconcile = (payment.line_ids + invoice.line_ids).filtered(
            lambda r: r.account_id.account_type == 'asset_receivable' and not r.reconciled)
        if lines_to_reconcile:
            lines_to_reconcile.reconcile()
        return payment

    def _reactivate_services_if_no_overdue(self, subscriptions):
        """Reactivar servicios si no hay más moras pendientes"""
        for subscription in subscriptions:
            remaining_overdue = self.env['subscription.installment'].get_pending_overdue_fees(subscription.id)
            if not remaining_overdue and subscription.subscription_state == '8_cut':
                # No hay más moras pendientes, reactivar servicio
                subscription.subscription_state = '3_progress'

    def _mark_installments_as_paid(self, installments, invoice, payment):
        for installment in installments:
            installment.write({
                'state': 'paid',
                'payment_date': fields.Date.today(),
                'invoice_id': invoice.id,
                'payment_ref': payment.name
            })
            # Si es cuota de instalación, se creará automáticamente el servicio por el hook en mark_as_paid
            if (installment.name == '100000' and
                    not installment.service_task_created):
                installment._create_installation_service()

    def _get_income_account(self):
        account = self.env['account.account'].search(
            [('account_type', '=', 'income'), ('company_id', '=', self.env.company.id)], limit=1)
        if not account:
            account = self.env['account.account'].search(
                [('code', '=like', '4%'), ('company_id', '=', self.env.company.id)], limit=1)
        if not account:
            raise UserError("No se encontró una cuenta de ingresos configurada.")
        return account

    def _get_tax_account(self):
        account = self.env['account.account'].search(
            [('account_type', '=', 'liability_current'), ('name', 'ilike', 'impuesto'),
             ('company_id', '=', self.env.company.id)], limit=1)
        if not account:
            account = self.env['account.account'].search(
                [('code', '=like', '2%'), ('company_id', '=', self.env.company.id)], limit=1)
        if not account:
            account = self._get_income_account()
        return account

    def _ensure_payment_terms(self, invoice):
        if not invoice.invoice_payment_term_id:
            immediate_term = self.env.ref('account.account_payment_term_immediate', raise_if_not_found=False)
            if immediate_term:
                invoice.invoice_payment_term_id = immediate_term.id


class SubscriptionInstallmentWizardLine(models.TransientModel):
    _name = 'subscription.installment.wizard.line'
    _description = 'Línea del Wizard de Cuotas'

    wizard_id = fields.Many2one('subscription.installment.wizard', ondelete='cascade')
    installment_id = fields.Many2one('subscription.installment', string='Cuota', required=True)
    selected = fields.Boolean(string='Seleccionar', default=False)

    # Campos relacionados
    name = fields.Char(related='installment_id.name', string='No. Cuota')
    start = fields.Date(related='installment_id.start', string='Desde')
    end = fields.Date(related='installment_id.end', string='Hasta')
    due = fields.Date(related='installment_id.due', string='Vencimiento')
    amount_internet = fields.Monetary(related='installment_id.amount_internet', string='Internet')
    amount_tv = fields.Monetary(related='installment_id.amount_tv', string='TV')
    amount_sop = fields.Monetary(related='installment_id.amount_sop', string='Instalación/Soporte')
    tax_iva = fields.Monetary(related='installment_id.tax_iva', string='IVA 13%')
    tax_911 = fields.Monetary(related='installment_id.tax_911', string='Impuesto 911')
    tax_red_cross = fields.Monetary(related='installment_id.tax_red_cross', string='Cruz Roja')
    amount_total = fields.Monetary(related='installment_id.amount_total', string='Total')
    state = fields.Selection(related='installment_id.state', string='Estado')
    currency_id = fields.Many2one(related='installment_id.currency_id')
    payment_date = fields.Date(related='installment_id.payment_date', string='Fecha Pago')
    invoice_id = fields.Many2one(related='installment_id.invoice_id', string='Factura')
    sale_state = fields.Selection(related='installment_id.subscription_id.state', string='Estado Venta')

    # Campos adicionales para identificación
    is_installation_fee = fields.Boolean(related='installment_id.is_installation_fee', string='Es Instalación')
    is_courtesy = fields.Boolean(related='installment_id.is_courtesy', string='Es Cortesía')
    is_overdue_fee = fields.Boolean(related='installment_id.is_overdue_fee', string='Es Mora')
    promotion_applied = fields.Boolean(related='installment_id.promotion_applied', string='Con Promoción')
# class SubscriptionInstallmentWizard(models.TransientModel):
#     _name = 'subscription.installment.wizard'
#     _description = 'Wizard para Gestionar Cuotas de Suscripción'
#
#     session_id = fields.Many2one('cashbox.session', string='Sesión', required=True)
#
#     search_type = fields.Selection([
#         ('contract', 'Por Número de Contrato'),
#         ('partner', 'Por Cliente (Nombre o Cédula)')
#     ], string='Tipo de Búsqueda', default='contract', required=True)
#
#     contract_number = fields.Char(string='No. Contrato')
#
#     partner_search = fields.Char(string='Buscar Cliente')
#     available_contract_ids = fields.Many2many('sale.order',
#                                               string='Contratos Disponibles')
#     selected_contract = fields.Many2one('sale.order', string='Seleccionar Contrato')
#
#     partner_id = fields.Many2one('res.partner', string='Cliente', readonly=True)
#     subscription_id = fields.Many2one('sale.order', string='Orden de Suscripción', readonly=True)
#     state_filter = fields.Selection([
#         ('all', 'Todas'), ('pending', 'Pendientes'),
#         ('paid', 'Pagadas'), ('cancelled', 'Canceladas')
#     ], string='Filtrar por Estado', default='pending')
#
#     installment_ids = fields.One2many(
#         'subscription.installment.wizard.line', 'wizard_id', string='Cuotas')
#
#     total_selected = fields.Monetary(
#         string='Total Seleccionado', compute='_compute_totals', currency_field='currency_id')
#     count_selected = fields.Integer(
#         string='Cuotas Seleccionadas', compute='_compute_totals')
#     currency_id = fields.Many2one(
#         'res.currency', string='Moneda', default=lambda self: self.env.company.currency_id)
#
#     @api.model
#     def default_get(self, fields_list):
#         result = super().default_get(fields_list)
#         session_id = self.env.context.get('default_session_id')
#         if session_id:
#             result['session_id'] = session_id
#         return result
#
#     @api.onchange('contract_number')
#     def _onchange_contract_number(self):
#         if self.search_type == 'contract':
#             self._load_installments_by_contract_number()
#
#     def _load_installments_by_contract_number(self):
#         if self.contract_number:
#             installments = self.env['subscription.installment'].search([
#                 ('contract_number', '=', self.contract_number)
#             ])
#             if installments:
#                 first_installment = installments[0]
#                 self.partner_id = first_installment.partner_id
#                 self.subscription_id = first_installment.subscription_id
#                 self.currency_id = first_installment.currency_id
#
#                 domain = [('contract_number', '=', self.contract_number)]
#                 if self.state_filter != 'all':
#                     domain.append(('state', '=', self.state_filter))
#
#                 filtered_installments = self.env['subscription.installment'].search(domain)
#                 lines = [(5, 0, 0)] + [(0, 0, {'installment_id': inst.id}) for inst in filtered_installments]
#                 self.installment_ids = lines
#             else:
#                 self.partner_id = False
#                 self.subscription_id = False
#                 self.installment_ids = [(5, 0, 0)]
#         else:
#             self.partner_id = False
#             self.subscription_id = False
#             self.installment_ids = [(5, 0, 0)]
#
#     @api.onchange('partner_search')
#     def _onchange_partner_search(self):
#         self.selected_contract = False
#         if self.search_type == 'partner' and self.partner_search:
#             contracts = self.env['sale.order'].search([
#                 ('is_subscription', '=', True),
#                 ('installment_ids', '!=', False),
#                 '|', ('partner_id.name', 'ilike', self.partner_search),
#                 ('partner_id.vat', 'ilike', self.partner_search)
#             ])
#             self.available_contract_ids = [(6, 0, contracts.ids)]
#         else:
#             self.available_contract_ids = [(5, 0, 0)]
#
#     @api.onchange('selected_contract')
#     def _onchange_selected_contract(self):
#         if self.search_type == 'partner':
#             self._load_installments_by_selected_contract()
#
#     def _load_installments_by_selected_contract(self):
#         if self.selected_contract:
#             contract = self.selected_contract
#             self.partner_id = contract.partner_id
#             self.subscription_id = contract
#             self.currency_id = contract.currency_id
#
#             domain = [('subscription_id', '=', contract.id)]
#             if self.state_filter != 'all':
#                 domain.append(('state', '=', self.state_filter))
#
#             installments = self.env['subscription.installment'].search(domain)
#             lines = [(5, 0, 0)] + [(0, 0, {'installment_id': inst.id}) for inst in installments]
#             self.installment_ids = lines
#         else:
#             self.partner_id = False
#             self.subscription_id = False
#             self.installment_ids = [(5, 0, 0)]
#
#     @api.onchange('state_filter')
#     def _onchange_state_filter(self):
#         if self.search_type == 'contract':
#             self._load_installments_by_contract_number()
#         elif self.search_type == 'partner':
#             self._load_installments_by_selected_contract()
#
#     @api.onchange('search_type')
#     def _onchange_search_type(self):
#         self.contract_number = False
#         self.partner_search = False
#         self.selected_contract = False
#         self.partner_id = False
#         self.subscription_id = False
#         self.installment_ids = [(5, 0, 0)]
#         self.available_contract_ids = [(5, 0, 0)]
#
#     @api.depends('installment_ids.selected', 'installment_ids.amount_total')
#     def _compute_totals(self):
#         for wizard in self:
#             selected_lines = wizard.installment_ids.filtered('selected')
#             wizard.total_selected = sum(selected_lines.mapped('amount_total'))
#             wizard.count_selected = len(selected_lines)
#
#     def action_process_installments(self):
#         if not self.installment_ids.filtered('selected'):
#             raise UserError("Debe seleccionar al menos una cuota para procesar")
#
#         selected_installments = self.installment_ids.filtered('selected').mapped('installment_id')
#
#         # Validar que no sean cuotas de cortesía (gratis)
#         courtesy_installments = selected_installments.filtered(lambda x: x.is_installation_fee and x.is_courtesy)
#         if courtesy_installments:
#             raise UserError(
#                 "No puede procesar cuotas de instalación que son cortesía (ya están pagadas y son gratuitas)")
#
#         partners = selected_installments.mapped('partner_id')
#         if len(partners) > 1:
#             raise UserError("Todas las cuotas seleccionadas deben ser del mismo cliente")
#
#         try:
#             invoice = self._create_invoice_from_installments(selected_installments)
#             payment = self._create_payment_from_invoice(invoice)
#             self._mark_installments_as_paid(selected_installments, invoice, payment)
#
#             # Contar cuotas de instalación procesadas para el mensaje
#             installation_count = len(selected_installments.filtered('is_installation_fee'))
#             service_message = f" Se crearon {installation_count} servicios de instalación." if installation_count > 0 else ""
#
#             return {
#                 'type': 'ir.actions.client', 'tag': 'display_notification',
#                 'params': {
#                     'title': 'Éxito',
#                     'message': f'Se procesaron {len(selected_installments)} cuotas. Factura: {invoice.name}{service_message}',
#                     'sticky': False, 'next': {'type': 'ir.actions.client', 'tag': 'reload'},
#                 }
#             }
#         except Exception as e:
#             raise UserError(f"Error al procesar cuotas: {str(e)}")
#
#     def _create_invoice_from_installments(self, installments):
#         partner = installments[0].partner_id
#         invoice_vals = {
#             'partner_id': partner.id, 'move_type': 'out_invoice',
#             'invoice_date': fields.Date.today(), 'invoice_line_ids': [],
#         }
#
#         # Agrupar por tipo de componente
#         total_911 = sum(installments.mapped('tax_911'))
#         total_red_cross = sum(installments.mapped('tax_red_cross'))
#
#         # Obtener cuentas contables
#         income_account = self._get_income_account()
#         tax_account = self._get_tax_account()
#
#         # Buscar productos
#         internet_product = self.env['product.product'].search(
#             ['|', ('name', 'ilike', 'internet'), ('default_code', '=', 'INTERNET')], limit=1)
#         tv_product = self.env['product.product'].search(
#             ['|', ('name', 'ilike', 'television'), ('default_code', '=', 'TV')], limit=1)
#         sop_product = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)
#         pasub_product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
#         tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
#         tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
#
#         for installment in installments:
#             # Determinar si es cuota de instalación
#             if installment.is_installation_fee:
#                 # Usar producto PASUB para instalaciones
#                 invoice_vals['invoice_line_ids'].append((0, 0, {
#                     'name': f'Instalación de Servicio - Cuota {installment.name} - Contrato: {installment.contract_number}',
#                     'product_id': pasub_product.id if pasub_product else False,
#                     'quantity': 1,
#                     'price_unit': installment.amount_total,  # Total de la instalación
#                     'account_id': income_account.id,
#                     'tax_ids': [(6, 0, pasub_product.taxes_id.ids)] if pasub_product else [],
#                 }))
#             else:
#                 # Cuotas de servicio normal
#                 if installment.amount_internet > 0:
#                     invoice_vals['invoice_line_ids'].append((0, 0, {
#                         'name': f'Servicio Internet - Cuota {installment.name} - Período: {installment.start.strftime("%m/%Y")}',
#                         'product_id': internet_product.id if internet_product else False,
#                         'quantity': 1,
#                         'price_unit': installment.amount_internet,
#                         'account_id': income_account.id,
#                         'tax_ids': [(6, 0, internet_product.taxes_id.ids)] if internet_product else [],
#                     }))
#
#                 if installment.amount_tv > 0:
#                     invoice_vals['invoice_line_ids'].append((0, 0, {
#                         'name': f'Servicio TV - Cuota {installment.name} - Período: {installment.start.strftime("%m/%Y")}',
#                         'product_id': tv_product.id if tv_product else False,
#                         'quantity': 1,
#                         'price_unit': installment.amount_tv,
#                         'account_id': income_account.id,
#                         'tax_ids': [(6, 0, tv_product.taxes_id.ids)] if tv_product else [],
#                     }))
#
#                 if installment.amount_sop > 0:
#                     invoice_vals['invoice_line_ids'].append((0, 0, {
#                         'name': f'Soporte Técnico - Cuota: {installment.name}',
#                         'product_id': sop_product.id if sop_product else False,
#                         'quantity': 1,
#                         'price_unit': installment.amount_sop,
#                         'account_id': income_account.id,
#                         'tax_ids': [(6, 0, sop_product.taxes_id.ids)] if sop_product else [],
#                     }))
#
#         # Agregar impuestos adicionales solo para cuotas de servicio
#         service_installments = installments.filtered(lambda x: not x.is_installation_fee)
#         if service_installments and total_911 > 0:
#             invoice_vals['invoice_line_ids'].append((0, 0, {
#                 'name': f'Impuesto 911 - Cuotas: {", ".join(service_installments.mapped("name"))}',
#                 'product_id': tax_911_product.id if tax_911_product else False,
#                 'quantity': 1,
#                 'price_unit': total_911,
#                 'account_id': tax_account.id,
#                 'tax_ids': [],
#             }))
#
#         if service_installments and total_red_cross > 0:
#             invoice_vals['invoice_line_ids'].append((0, 0, {
#                 'name': f'Cruz Roja - Cuotas: {", ".join(service_installments.mapped("name"))}',
#                 'product_id': tax_red_cross_product.id if tax_red_cross_product else False,
#                 'quantity': 1,
#                 'price_unit': total_red_cross,
#                 'account_id': tax_account.id,
#                 'tax_ids': [],
#             }))
#
#         invoice = self.env['account.move'].create(invoice_vals)
#         self._ensure_payment_terms(invoice)
#         invoice.action_post()
#         return invoice
#
#     def _create_payment_from_invoice(self, invoice):
#         payment_method_line = self.session_id.cash_journal_id.inbound_payment_method_line_ids[:1]
#         if not payment_method_line:
#             raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")
#
#         payment = self.env['account.payment'].create({
#             'payment_type': 'inbound',
#             'partner_type': 'customer',
#             'partner_id': invoice.partner_id.id,
#             'amount': invoice.amount_total,
#             'currency_id': invoice.currency_id.id,
#             'journal_id': self.session_id.cash_journal_id.id,
#             'payment_method_line_id': payment_method_line.id,
#             'cashbox_session_id': self.session_id.id,
#             'ref': f'Pago cuotas contrato {self.subscription_id.name if self.subscription_id else self.contract_number}',
#         })
#         payment.action_post()
#
#         # Conciliar pago con factura
#         lines_to_reconcile = (payment.line_ids + invoice.line_ids).filtered(
#             lambda r: r.account_id.account_type == 'asset_receivable' and not r.reconciled)
#         if lines_to_reconcile:
#             lines_to_reconcile.reconcile()
#         return payment
#
#     def _mark_installments_as_paid(self, installments, invoice, payment):
#         for installment in installments:
#             installment.write({
#                 'state': 'paid',
#                 'payment_date': fields.Date.today(),
#                 'invoice_id': invoice.id,
#                 'payment_ref': payment.name
#             })
#             # Si es cuota de instalación, se creará automáticamente el servicio por el hook en mark_as_paid
#
#     def _get_income_account(self):
#         account = self.env['account.account'].search(
#             [('account_type', '=', 'income'), ('company_id', '=', self.env.company.id)], limit=1)
#         if not account:
#             account = self.env['account.account'].search(
#                 [('code', '=like', '4%'), ('company_id', '=', self.env.company.id)], limit=1)
#         if not account:
#             raise UserError("No se encontró una cuenta de ingresos configurada.")
#         return account
#
#     def _get_tax_account(self):
#         account = self.env['account.account'].search(
#             [('account_type', '=', 'liability_current'), ('name', 'ilike', 'impuesto'),
#              ('company_id', '=', self.env.company.id)], limit=1)
#         if not account:
#             account = self.env['account.account'].search(
#                 [('code', '=like', '2%'), ('company_id', '=', self.env.company.id)], limit=1)
#         if not account:
#             account = self._get_income_account()
#         return account
#
#     def _ensure_payment_terms(self, invoice):
#         if not invoice.invoice_payment_term_id:
#             immediate_term = self.env.ref('account.account_payment_term_immediate', raise_if_not_found=False)
#             if immediate_term:
#                 invoice.invoice_payment_term_id = immediate_term.id
#
#
# class SubscriptionInstallmentWizardLine(models.TransientModel):
#     _name = 'subscription.installment.wizard.line'
#     _description = 'Línea del Wizard de Cuotas'
#
#     wizard_id = fields.Many2one('subscription.installment.wizard', ondelete='cascade')
#     installment_id = fields.Many2one('subscription.installment', string='Cuota', required=True)
#     selected = fields.Boolean(string='Seleccionar', default=False)
#
#     # Campos relacionados
#     name = fields.Char(related='installment_id.name', string='No. Cuota')
#     start = fields.Date(related='installment_id.start', string='Desde')
#     end = fields.Date(related='installment_id.end', string='Hasta')
#     due = fields.Date(related='installment_id.due', string='Vencimiento')
#     amount_internet = fields.Monetary(related='installment_id.amount_internet', string='Internet')
#     amount_tv = fields.Monetary(related='installment_id.amount_tv', string='TV')
#     amount_sop = fields.Monetary(related='installment_id.amount_sop', string='Instalación/Soporte')
#     tax_iva = fields.Monetary(related='installment_id.tax_iva', string='IVA 13%')
#     tax_911 = fields.Monetary(related='installment_id.tax_911', string='Impuesto 911')
#     tax_red_cross = fields.Monetary(related='installment_id.tax_red_cross', string='Cruz Roja')
#     amount_total = fields.Monetary(related='installment_id.amount_total', string='Total')
#     state = fields.Selection(related='installment_id.state', string='Estado')
#     currency_id = fields.Many2one(related='installment_id.currency_id')
#     payment_date = fields.Date(related='installment_id.payment_date', string='Fecha Pago')
#     invoice_id = fields.Many2one(related='installment_id.invoice_id', string='Factura')
#     sale_state = fields.Selection(related='installment_id.subscription_id.state', string='Estado Venta')
#
#     # Campos adicionales para identificación
#     is_installation_fee = fields.Boolean(related='installment_id.is_installation_fee', string='Es Instalación')
#     is_courtesy = fields.Boolean(related='installment_id.is_courtesy', string='Es Cortesía')
#     promotion_applied = fields.Boolean(related='installment_id.promotion_applied', string='Con Promoción')


# from odoo import models, fields, api, _
# from odoo.exceptions import UserError
#
#
# class SubscriptionInstallmentWizard(models.TransientModel):
#     _name = 'subscription.installment.wizard'
#     _description = 'Wizard para Gestionar Cuotas de Suscripción'
#
#     session_id = fields.Many2one('cashbox.session', string='Sesión', required=True)
#
#     search_type = fields.Selection([
#         ('contract', 'Por Número de Contrato'),
#         ('partner', 'Por Cliente (Nombre o Cédula)')
#     ], string='Tipo de Búsqueda', default='contract', required=True)
#
#     contract_number = fields.Char(string='No. Contrato')
#
#     partner_search = fields.Char(string='Buscar Cliente')
#     available_contract_ids = fields.Many2many('sale.order',
#                                               string='Contratos Disponibles')  # CORRECCIÓN: Debe ser Many2many
#     selected_contract = fields.Many2one('sale.order', string='Seleccionar Contrato')
#
#     partner_id = fields.Many2one('res.partner', string='Cliente', readonly=True)
#     subscription_id = fields.Many2one('sale.order', string='Orden de Suscripción', readonly=True)
#     state_filter = fields.Selection([
#         ('all', 'Todas'), ('pending', 'Pendientes'),
#         ('paid', 'Pagadas'), ('cancelled', 'Canceladas')
#     ], string='Filtrar por Estado', default='pending')
#
#     installment_ids = fields.One2many(
#         'subscription.installment.wizard.line', 'wizard_id', string='Cuotas')
#
#     total_selected = fields.Monetary(
#         string='Total Seleccionado', compute='_compute_totals', currency_field='currency_id')
#     count_selected = fields.Integer(
#         string='Cuotas Seleccionadas', compute='_compute_totals')
#     currency_id = fields.Many2one(
#         'res.currency', string='Moneda', default=lambda self: self.env.company.currency_id)
#
#     @api.model
#     def default_get(self, fields_list):
#         result = super().default_get(fields_list)
#         session_id = self.env.context.get('default_session_id')
#         if session_id:
#             result['session_id'] = session_id
#         return result
#
#     @api.onchange('contract_number')
#     def _onchange_contract_number(self):
#         if self.search_type == 'contract':
#             self._load_installments_by_contract_number()
#
#     def _load_installments_by_contract_number(self):
#         if self.contract_number:
#             installments = self.env['subscription.installment'].search([
#                 ('contract_number', '=', self.contract_number)
#             ])
#             if installments:
#                 first_installment = installments[0]
#                 self.partner_id = first_installment.partner_id
#                 self.subscription_id = first_installment.subscription_id
#                 self.currency_id = first_installment.currency_id
#
#                 domain = [('contract_number', '=', self.contract_number)]
#                 if self.state_filter != 'all':
#                     domain.append(('state', '=', self.state_filter))
#
#                 filtered_installments = self.env['subscription.installment'].search(domain)
#                 lines = [(5, 0, 0)] + [(0, 0, {'installment_id': inst.id}) for inst in filtered_installments]
#                 self.installment_ids = lines
#             else:
#                 self.partner_id = False
#                 self.subscription_id = False
#                 self.installment_ids = [(5, 0, 0)]
#         else:
#             self.partner_id = False
#             self.subscription_id = False
#             self.installment_ids = [(5, 0, 0)]
#
#     @api.onchange('partner_search')
#     def _onchange_partner_search(self):
#         self.selected_contract = False
#         if self.search_type == 'partner' and self.partner_search:
#             contracts = self.env['sale.order'].search([
#                 ('is_subscription', '=', True),
#                 ('installment_ids', '!=', False),
#                 '|', ('partner_id.name', 'ilike', self.partner_search),
#                 ('partner_id.vat', 'ilike', self.partner_search)
#             ])
#             self.available_contract_ids = [(6, 0, contracts.ids)]
#         else:
#             self.available_contract_ids = [(5, 0, 0)]
#
#     @api.onchange('selected_contract')
#     def _onchange_selected_contract(self):
#         if self.search_type == 'partner':
#             self._load_installments_by_selected_contract()
#
#     def _load_installments_by_selected_contract(self):
#         if self.selected_contract:
#             contract = self.selected_contract
#             self.partner_id = contract.partner_id
#             self.subscription_id = contract
#             self.currency_id = contract.currency_id
#
#             domain = [('subscription_id', '=', contract.id)]
#             if self.state_filter != 'all':
#                 domain.append(('state', '=', self.state_filter))
#
#             installments = self.env['subscription.installment'].search(domain)
#             lines = [(5, 0, 0)] + [(0, 0, {'installment_id': inst.id}) for inst in installments]
#             self.installment_ids = lines
#         else:
#             self.partner_id = False
#             self.subscription_id = False
#             self.installment_ids = [(5, 0, 0)]
#
#     @api.onchange('state_filter')
#     def _onchange_state_filter(self):
#         if self.search_type == 'contract':
#             self._load_installments_by_contract_number()
#         elif self.search_type == 'partner':
#             self._load_installments_by_selected_contract()
#
#     @api.onchange('search_type')
#     def _onchange_search_type(self):
#         self.contract_number = False
#         self.partner_search = False
#         self.selected_contract = False
#         self.partner_id = False
#         self.subscription_id = False
#         self.installment_ids = [(5, 0, 0)]
#         self.available_contract_ids = [(5, 0, 0)]
#
#     @api.depends('installment_ids.selected', 'installment_ids.amount_total')
#     def _compute_totals(self):
#         for wizard in self:
#             selected_lines = wizard.installment_ids.filtered('selected')
#             wizard.total_selected = sum(selected_lines.mapped('amount_total'))
#             wizard.count_selected = len(selected_lines)
#
#     def action_process_installments(self):
#         if not self.installment_ids.filtered('selected'):
#             raise UserError("Debe seleccionar al menos una cuota para procesar")
#         selected_installments = self.installment_ids.filtered('selected').mapped('installment_id')
#         partners = selected_installments.mapped('partner_id')
#         if len(partners) > 1:
#             raise UserError("Todas las cuotas seleccionadas deben ser del mismo cliente")
#         try:
#             invoice = self._create_invoice_from_installments(selected_installments)
#             payment = self._create_payment_from_invoice(invoice)
#             self._mark_installments_as_paid(selected_installments, invoice, payment)
#             return {
#                 'type': 'ir.actions.client', 'tag': 'display_notification',
#                 'params': {
#                     'title': 'Éxito',
#                     'message': f'Se procesaron {len(selected_installments)} cuotas. Factura: {invoice.name}',
#                     'sticky': False, 'next': {'type': 'ir.actions.client', 'tag': 'reload'},
#                 }
#             }
#         except Exception as e:
#             raise UserError(f"Error al procesar cuotas: {str(e)}")
#
#     def _create_invoice_from_installments(self, installments):
#         partner = installments[0].partner_id
#         invoice_vals = {
#             'partner_id': partner.id, 'move_type': 'out_invoice',
#             'invoice_date': fields.Date.today(), 'invoice_line_ids': [],
#         }
#         total_911 = sum(installments.mapped('tax_911'))
#         total_red_cross = sum(installments.mapped('tax_red_cross'))
#         income_account = self._get_income_account()
#         tax_account = self._get_tax_account()
#         internet_product = self.env['product.product'].search(
#             ['|', ('name', 'ilike', 'internet'), ('default_code', '=', 'INTERNET')], limit=1)
#         tv_product = self.env['product.product'].search(
#             ['|', ('name', 'ilike', 'television'), ('default_code', '=', 'TV')], limit=1)
#         sop_product = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)
#         tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
#         tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
#         for installment in installments:
#             if installment.amount_internet > 0:
#                 invoice_vals['invoice_line_ids'].append((0, 0, {
#                     'name': f'Servicio Internet - Cuota {installment.name} - Período: {installment.start.strftime("%m/%Y")}',
#                     'product_id': internet_product.id if internet_product else False, 'quantity': 1,
#                     'price_unit': installment.amount_internet, 'account_id': income_account.id,
#                     'tax_ids': [(6, 0, internet_product.taxes_id.ids)] if internet_product else [],
#                 }))
#             if installment.amount_tv > 0:
#                 invoice_vals['invoice_line_ids'].append((0, 0, {
#                     'name': f'Servicio TV - Cuota {installment.name} - Período: {installment.start.strftime("%m/%Y")}',
#                     'product_id': tv_product.id if tv_product else False, 'quantity': 1,
#                     'price_unit': installment.amount_tv, 'account_id': income_account.id,
#                     'tax_ids': [(6, 0, tv_product.taxes_id.ids)] if tv_product else [],
#                 }))
#             if installment.amount_sop > 0:
#                 invoice_vals['invoice_line_ids'].append((0, 0, {
#                     'name': f'Instalación/Soporte - Cuota: {installment.name}',
#                     'product_id': sop_product.id if sop_product else False, 'quantity': 1,
#                     'price_unit': installment.amount_sop, 'account_id': income_account.id,
#                     'tax_ids': [(6, 0, sop_product.taxes_id.ids)] if sop_product else [],
#                 }))
#         if total_911 > 0:
#             invoice_vals['invoice_line_ids'].append((0, 0, {
#                 'name': f'Impuesto 911 - Cuotas: {", ".join(installments.mapped("name"))}',
#                 'product_id': tax_911_product.id if tax_911_product else False, 'quantity': 1,
#                 'price_unit': total_911, 'account_id': tax_account.id, 'tax_ids': [],
#             }))
#         if total_red_cross > 0:
#             invoice_vals['invoice_line_ids'].append((0, 0, {
#                 'name': f'Cruz Roja - Cuotas: {", ".join(installments.mapped("name"))}',
#                 'product_id': tax_red_cross_product.id if tax_red_cross_product else False,
#                 'quantity': 1, 'price_unit': total_red_cross, 'account_id': tax_account.id, 'tax_ids': [],
#             }))
#         invoice = self.env['account.move'].create(invoice_vals)
#         self._ensure_payment_terms(invoice)
#         invoice.action_post()
#         return invoice
#
#     def _create_payment_from_invoice(self, invoice):
#         payment_method_line = self.session_id.cash_journal_id.inbound_payment_method_line_ids[:1]
#         if not payment_method_line:
#             raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")
#
#         payment = self.env['account.payment'].create({
#             'payment_type': 'inbound', 'partner_type': 'customer',
#             'partner_id': invoice.partner_id.id, 'amount': invoice.amount_total,
#             'currency_id': invoice.currency_id.id, 'journal_id': self.session_id.cash_journal_id.id,
#             'payment_method_line_id': payment_method_line.id, 'cashbox_session_id': self.session_id.id,
#             'ref': f'Pago cuotas contrato {self.subscription_id.name if self.subscription_id else self.contract_number}',
#         })
#         payment.action_post()
#         lines_to_reconcile = (payment.line_ids + invoice.line_ids).filtered(
#             lambda r: r.account_id.account_type == 'asset_receivable' and not r.reconciled)
#         if lines_to_reconcile:
#             lines_to_reconcile.reconcile()
#         return payment
#
#     def _mark_installments_as_paid(self, installments, invoice, payment):
#         for installment in installments:
#             installment.write({'state': 'paid', 'payment_date': fields.Date.today(), 'invoice_id': invoice.id})
#
#     def _get_income_account(self):
#         account = self.env['account.account'].search(
#             [('account_type', '=', 'income'), ('company_id', '=', self.env.company.id)], limit=1)
#         if not account:
#             account = self.env['account.account'].search(
#                 [('code', '=like', '4%'), ('company_id', '=', self.env.company.id)], limit=1)
#         if not account:
#             raise UserError("No se encontró una cuenta de ingresos configurada.")
#         return account
#
#     def _get_tax_account(self):
#         account = self.env['account.account'].search(
#             [('account_type', '=', 'liability_current'), ('name', 'ilike', 'impuesto'),
#              ('company_id', '=', self.env.company.id)], limit=1)
#         if not account:
#             account = self.env['account.account'].search(
#                 [('code', '=like', '2%'), ('company_id', '=', self.env.company.id)], limit=1)
#         if not account:
#             account = self._get_income_account()
#         return account
#
#     def _ensure_payment_terms(self, invoice):
#         if not invoice.invoice_payment_term_id:
#             immediate_term = self.env.ref('account.account_payment_term_immediate', raise_if_not_found=False)
#             if immediate_term:
#                 invoice.invoice_payment_term_id = immediate_term.id
#
#
# class SubscriptionInstallmentWizardLine(models.TransientModel):
#     _name = 'subscription.installment.wizard.line'
#     _description = 'Línea del Wizard de Cuotas'
#     wizard_id = fields.Many2one('subscription.installment.wizard', ondelete='cascade')
#     installment_id = fields.Many2one('subscription.installment', string='Cuota', required=True)
#     selected = fields.Boolean(string='Seleccionar', default=False)
#     name = fields.Char(related='installment_id.name', string='No. Cuota')
#     start = fields.Date(related='installment_id.start', string='Desde')
#     end = fields.Date(related='installment_id.end', string='Hasta')
#     due = fields.Date(related='installment_id.due', string='Vencimiento')
#     amount_internet = fields.Monetary(related='installment_id.amount_internet', string='Internet')
#     amount_tv = fields.Monetary(related='installment_id.amount_tv', string='TV')
#     amount_sop = fields.Monetary(related='installment_id.amount_subsidy', string='Subsidio estatal')
#     tax_iva = fields.Monetary(related='installment_id.tax_iva', string='IVA 13%')
#     tax_911 = fields.Monetary(related='installment_id.tax_911', string='Impuesto 911')
#     tax_red_cross = fields.Monetary(related='installment_id.tax_red_cross', string='Cruz Roja')
#     amount_total = fields.Monetary(related='installment_id.amount_total', string='Total')
#     state = fields.Selection(related='installment_id.state', string='Estado')
#     currency_id = fields.Many2one(related='installment_id.currency_id')
#     payment_date = fields.Date(related='installment_id.payment_date', string='Fecha Pago')
#     invoice_id = fields.Many2one(related='installment_id.invoice_id', string='Factura')
#     sale_state = fields.Selection(related='installment_id.subscription_id.state', string='Estado Venta')
