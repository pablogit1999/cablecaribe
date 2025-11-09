from odoo import models, fields, api, Command
from odoo.exceptions import UserError


class SubscriptionInstallmentWizard(models.TransientModel):
    _name = 'subscription.installment.wizard'
    _description = 'Wizard para Gestionar Cuotas de Suscripción'
    _rec_name = 'contract_number'

    session_id = fields.Many2one('cashbox.session', string='Sesión', required=True)
    contract_number = fields.Char(string='No. Contrato')
    contract_id = fields.Many2one(string='Contrato', comodel_name='sale.order')
    available_contract_ids = fields.Many2many('sale.order',
                                              string='Contratos Disponibles')
    selected_contract = fields.Many2one('sale.order', string='Contrato')
    partner_id = fields.Many2one('res.partner', string='Cliente')
    partner_name = fields.Char(string='Nombre')
    partner_vat_type = fields.Many2one(
        string='Tipo identificación',
        comodel_name='identification.type',
        related='partner_id.identification_id')
    partner_vat = fields.Char(string='Identificación', related='partner_id.vat')
    street = fields.Char(string='Calle')
    street2 = fields.Char(string='Calle 2')
    zip = fields.Char(string='Código postal', change_default=True)
    city = fields.Char(string='Ciudad')
    state_id = fields.Many2one("res.country.state", string='Provincia', ondelete='restrict',
                               domain="[('country_id', '=?', country_id)]")
    country_id = fields.Many2one('res.country', string='País', ondelete='restrict')
    county_id = fields.Many2one("res.country.county", string="Canton")
    district_id = fields.Many2one("res.country.district", string="Distrito")
    neighborhood_id = fields.Many2one("res.country.neighborhood", string="Barrio")
    partner_latitude = fields.Float(string='Latitud', digits=(10, 7))
    partner_longitude = fields.Float(string='Longitud', digits=(10, 7))
    partner_mobile = fields.Char(string='Teléfono', related='partner_id.mobile')
    precinto = fields.Char(string='Precinto', related='selected_contract.precinto')
    contract_plan = fields.Char(string='Plan', readonly=True)
    subscription_id = fields.Many2one(
        comodel_name='sale.order',
        string='Suscripción',
        readonly=True,
        # context={"form_view_ref": "sale_subscription_isp.cc_isp_sale_form_view"}
    )
    state_filter = fields.Selection([
        ('all', 'Todas'), ('pending', 'Pendientes'),
        ('paid', 'Pagadas'), ('mora', 'En Mora'), ('cancelled', 'Canceladas')
    ], string='Filtrar por Estado', default='pending')
    payment_method_id = fields.Many2one(
        'account.journal',
        string='Forma de pago',
        domain=[('type', 'in', ['cash', 'bank'])],
        required=True,
    )
    installment_ids = fields.One2many(
        'subscription.installment.wizard.line', 'wizard_id', string='Cuotas')
    total_selected = fields.Monetary(
        string='Total Seleccionado', compute='_compute_totals', currency_field='currency_id')
    total_selected_final = fields.Monetary(
        string='Monto a cobrar', currency_field='currency_id')
    total_tx = fields.Monetary(
        string='Monto recibido', currency_field='currency_id')
    count_selected = fields.Integer(
        string='Cuotas Seleccionadas', compute='_compute_totals')
    currency_id = fields.Many2one(
        'res.currency', string='Moneda', default=lambda self: self.env.company.currency_id)
    serial_no = fields.Char(
        string='Equipo',
        required=False)
    payment_note = fields.Char(string='Nota')

    balance = fields.Monetary('Saldo', compute='_compute_balance',currency_field='currency_id', store=True)

    balance_box = fields.Html(string=' ', compute='_compute_balance_box', sanitize=False)

    advance = fields.Monetary('Abono',currency_field='currency_id', readonly=True)

    allowed_payment_journal_ids = fields.Many2many(
        'account.journal',
        compute='_compute_allowed_payment_journal_ids',
        string='Diarios permitidos',
        store=False,
    )

    @api.depends('session_id')
    def _compute_allowed_payment_journal_ids(self):
        Journal = self.env['account.journal']
        for rec in self:
            company = getattr(rec, 'company_id', self.env.company)
            bank_domain = [('type', '=', 'bank')]
            if 'company_id' in Journal._fields:
                bank_domain.append(('company_id', 'in', [False, company.id]))
            bank_ids = Journal.search(bank_domain).ids

            allowed = set(bank_ids)
            cash = rec.session_id.cash_journal_id
            if cash and cash.type == 'cash':
                allowed.add(cash.id)

            rec.allowed_payment_journal_ids = [(6, 0, list(allowed))]


    @api.depends('advance', 'total_tx', 'total_selected')
    def _compute_balance(self):
        for wizard in self:
            wizard.balance = wizard.total_tx + wizard.advance - wizard.total_selected

    @api.depends('advance', 'total_tx', 'total_selected', 'currency_id')
    def _compute_balance_box(self):
        for w in self:
            bal = (w.total_tx or 0.0) + (w.advance or 0.0) - (w.total_selected or 0.0)
            w.balance = bal

            currency = w.currency_id or w.env.company.currency_id
            decimals = getattr(currency, 'decimal_places', 2)
            rounded_bal = round(bal, decimals)

            if abs(rounded_bal) < 10 ** (-decimals):
                w.balance_box = ''
                continue

            amount = f"{currency.symbol} {abs(rounded_bal):,.{decimals}f}"

            if rounded_bal > 0:
                title = "Monto a Abonar"
                color = "#28a745"
            else:
                title = "Monto Pendiente"
                color = "#d9534f"

            w.balance_box = f"""
                <div style="margin-top:8px; border-top:1px solid #ddd; padding-top:10px; text-align:center;">
                    <div style="font-weight:bold; color:{color};">{title}</div>
                    <div style="font-size:18px; font-weight:bold; color:{color}; margin-top:4px;">{amount}</div>
                </div>
            """

    @api.onchange('total_selected', 'advance')
    def _onchange_total_selected_final(self):
        for wizard in self:
            wizard.total_selected_final = round((wizard.total_selected - wizard.advance),2)

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        session_id = self.env.context.get('default_session_id')
        if session_id:
            result['session_id'] = session_id
        default_payment_method = self.env['account.journal'].search([
            ('name', '=', 'Banco')
        ], limit=1)
        if default_payment_method:
            result['payment_method_id'] = default_payment_method.id
        return result

    @api.onchange('contract_id')
    def _onchange_contract_id(self):
        self.clear_data()
        if self.contract_id:
            if not self.contract_id.installment_ids:
                self.contract_id.create_quotas()
            self._load_installments_by_contract(self.contract_id)

    def _load_installments_by_contract(self, contract):
        self.partner_id = contract.partner_id.id
        plan_name = contract.sale_plan_id.name if contract.sale_plan_id else ''
        plan_type = contract.plan_type or ''
        self.contract_plan = f"{plan_name} - {plan_type}"
        self.contract_number = contract.contract_number
        self.serial_no = contract.serial_no
        self.street = contract.street
        self.street2 = contract.street2
        self.zip = contract.zip
        self.city = contract.city
        self.country_id = contract.country_id.id
        self.state_id = contract.state_id.id
        self.county_id = contract.county_id.id
        self.district_id = contract.district_id.id
        self.neighborhood_id = contract.neighborhood_id.id
        self.partner_latitude = contract.partner_latitude
        self.partner_longitude = contract.partner_longitude
        self.subscription_id = contract
        self.currency_id = contract.currency_id
        self.advance = self._get_customer_advance_balance(contract)
        self._onchange_total_selected_final()
        domain = [('subscription_id', '=', contract.id)]
        if self.state_filter != 'all':
            domain.append(('state', '=', self.state_filter))

        installments = self.env['subscription.installment'].search(domain)
        if installments:
            first_installment = installments[0]
            self.partner_id = first_installment.partner_id
            self.subscription_id = first_installment.subscription_id
            self.currency_id = first_installment.currency_id

            domain = [('contract_number', '=', contract.contract_number)]
            if self.state_filter != 'all':
                domain.append(('state', '=', self.state_filter))

            filtered_installments = self.env['subscription.installment'].search(domain)
            lines = [(5, 0, 0)] + [(0, 0, {'installment_id': inst.id}) for inst in filtered_installments]
            self.installment_ids = lines
        else:
            self.installment_ids = [(5, 0, 0)]

    def _get_customer_advance_balance(self, contract):
        """Busca pagos del cliente asociados al contrato (por referencia)
        que no estén conciliados, y devuelve el total como abono disponible."""
        if not contract or not contract.partner_id:
            return 0.0

        payments = self.env['account.payment'].search([
            ('partner_id', '=', contract.partner_id.id),
            ('state', '=', 'posted'),
            ('ref', 'ilike', contract.contract_number),
        ])

        advance_total = 0.0
        for pay in payments:
            receivable_lines = pay.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable')
            for line in receivable_lines:
                unreconciled = abs(line.amount_residual)
                if unreconciled > 0:
                    advance_total += unreconciled

        return round(advance_total,2)

    @api.onchange('state_filter')
    def _onchange_state_filter(self):
        self._load_installments_by_contract(self.contract_id)

    def clear_data(self):
        self.contract_number = False
        self.partner_id = False
        self.subscription_id = False
        self.installment_ids = [(5, 0, 0)]

    @api.depends('installment_ids.selected', 'installment_ids.amount_total')
    def _compute_totals(self):
        for wizard in self:
            selected_lines = wizard.installment_ids.filtered('selected')
            wizard.total_selected = round(sum(selected_lines.mapped('amount_total')),2)
            wizard.count_selected = len(selected_lines)

    def action_process_installments(self):
        if not self.installment_ids.filtered('selected'):
            raise UserError("Debe seleccionar al menos una cuota para procesar")

        selected_installments = self.installment_ids.filtered('selected').mapped('installment_id')

        # Validar que no sean cuotas de cortesía (gratis)
        courtesy_installments = selected_installments.filtered(lambda x: x.is_installation_fee and x.state in [ 'cancelled', 'paid'])
        if courtesy_installments:
            raise UserError(
                "No puede procesar cuotas de instalación que ya están pagadas o canceladas)")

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
            advance_value = self._get_customer_advance_balance(self.contract_id)
            invoice = self._create_invoice_from_installments(selected_installments)
            payment = self._create_payment_from_invoice(invoice, self.total_tx)
            self._mark_installments_as_paid(selected_installments, invoice, payment, advance_value)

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
            'invoice_date': fields.Date.today(), 'invoice_line_ids': [],
            'payment_methods_id': self.payment_method_id.payment_methods_id.id,
        }

        # Agrupar por tipo de componente
        total_911 = sum(installments.mapped('tax_911'))
        total_red_cross = sum(installments.mapped('tax_red_cross'))

        # Obtener cuentas contables
        income_account = self._get_income_account()
        tax_account = self._get_tax_account()

        # Buscar productos

        internet_product = self.env['product.product'].search(
            [('name', 'ilike', installments.subscription_id.sale_plan_id.name)], limit=1)
        sop_product = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)
        pasub_product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
        mora_product = self.env['product.product'].search([('default_code', '=', 'MORA')], limit=1)
        tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
        tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)

        sale_iva = self.env['account.tax'].search(
            [('tax_code', '=', '01'), ('name', '=', 'IVA'), ('type_tax_use', '=', 'sale')])
        sale_iva_0 = self.env['account.tax'].search(
            [('tax_code', '=', '01'), ('name', '=', 'IVA 0%'), ('type_tax_use', '=', 'sale')])
        code_discount = self.env['discount.code'].search([('code', '=', '07')])

        for installment in installments:
            # Determinar tipo de cuota y facturar apropiadamente
            if installment.is_overdue_fee:
                # Cuota de mora - usar producto MORA
                invoice_vals['invoice_line_ids'].append((0, 0, {
                    'name': f'Mora por Cuota Vencida - {installment.name} - Contrato: {installment.contract_number}',
                    'product_id': mora_product.id if mora_product else False,
                    'quantity': 1,
                    'price_unit': installment.amount_sop,
                    'account_id': income_account.id,
                    'tax_ids': [(6, 0, mora_product.taxes_id.ids)] if mora_product else [],
                }))
            elif installment.is_installation_fee:
                # Cuota de instalación - usar producto PASUB
                invoice_vals['invoice_line_ids'].append((0, 0, {
                    'name': f'Cuota {installment.name} - Contrato: {installment.contract_number}',
                    'product_id': pasub_product.id if pasub_product else False,
                    'quantity': 1,
                    'price_unit': installment.amount_sop,
                    'account_id': income_account.id,
                    'tax_ids': [(6, 0, pasub_product.taxes_id.ids)] if pasub_product else [],
                }))
            else:
                # Cuotas de servicio normal - descomponer en componentes
                if installment.amount_internet > 0 or installment.amount_tv > 0:
                    invoice_vals['invoice_line_ids'].append((0, 0, {
                        'name': f'Cuota {installment.name} - Período: {installment.start.strftime("%m/%Y")} - Contrato: {installment.contract_number}',
                        'product_id': internet_product.id if internet_product else False,
                        'quantity': 1,
                        'price_unit': installment.amount_internet + installment.amount_tv,
                        'account_id': income_account.id,
                        'tax_ids': [(6, 0, sale_iva.ids)] if sale_iva else [],
                        'discount': installment.promotion_discount_percent,
                        'discount_code_id': code_discount.id,
                    }))

                if installment.amount_sop > 0:
                    invoice_vals['invoice_line_ids'].append((0, 0, {
                        'name': f'Cuota {installment.name} - Período: {installment.start.strftime("%m/%Y")} - Contrato: {installment.contract_number}',
                        'product_id': sop_product.id if sop_product else False,
                        'quantity': 1,
                        'price_unit': installment.amount_sop,
                        'account_id': income_account.id,
                        'tax_ids': [(6, 0, sale_iva.ids)] if sale_iva else [],
                        'discount': installment.promotion_discount_percent,
                        'discount_code_id': code_discount.id,
                    }))

        # Agregar impuestos adicionales solo para cuotas de servicio
        service_installments = installments.filtered(lambda x: not x.is_installation_fee)
        if service_installments and total_911 > 0:
            invoice_vals['invoice_line_ids'].append((0, 0, {
                'name': f'Cuotas: {", ".join(service_installments.mapped("name"))}',
                'product_id': tax_911_product.id if tax_911_product else False,
                'quantity': 1,
                'price_unit': total_911,
                'account_id': tax_account.id,
                'tax_ids': [(6, 0, sale_iva_0.ids)] if sale_iva_0 else [],
            }))

        if service_installments and total_red_cross > 0:
            invoice_vals['invoice_line_ids'].append((0, 0, {
                'name': f'Cuotas: {", ".join(service_installments.mapped("name"))}',
                'product_id': tax_red_cross_product.id if tax_red_cross_product else False,
                'quantity': 1,
                'price_unit': total_red_cross,
                'account_id': tax_account.id,
                'tax_ids': [(6, 0, sale_iva_0.ids)] if sale_iva_0 else [],
            }))

        invoice = self.env['account.move'].create(invoice_vals)
        self._ensure_payment_terms(invoice)
        invoice.action_post()
        return invoice

    def _create_payment_from_invoice(self, invoice, amount):
        partner = invoice.partner_id
        contract_ref = self.contract_id.contract_number

        payment_lines_to_reconcile = self.env['account.move.line']

        prev_payments = self.env['account.payment'].search([
            ('partner_id', '=', partner.id),
            ('state', '=', 'posted'),
            ('ref', 'ilike', contract_ref),
        ])

        for pay in prev_payments:
            credit_lines = pay.line_ids.filtered(
                lambda l: l.account_id.account_type == 'asset_receivable'
                          and not l.reconciled
            )
            payment_lines_to_reconcile += credit_lines

        payment = None
        if amount > 0:
            payment_method_line = self.payment_method_id.inbound_payment_method_line_ids[:1]
            if not payment_method_line:
                raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")

            installment_ids = []
            for installment in self.installment_ids.filtered(lambda x:x.selected):
                installment_ids.append(Command.link(installment.installment_id.id))

            payment = self.env['account.payment'].create({
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': partner.id,
                'amount': amount,
                'currency_id': invoice.currency_id.id,
                'journal_id': self.payment_method_id.id,
                'payment_method_line_id': payment_method_line.id,
                'cashbox_session_id': self.session_id.id,
                'contract': contract_ref,
                'ref': f'Pago cuotas contrato {contract_ref}',
                'contract_id': self.contract_id.id,
                'installment_ids': installment_ids
            })
            payment.action_post()

            new_lines = payment.line_ids.filtered(
                lambda l: l.account_id.account_type == 'asset_receivable' and not l.reconciled
            )
            payment_lines_to_reconcile += new_lines

        inv_lines = invoice.line_ids.filtered(
            lambda r: r.account_id.account_type == 'asset_receivable' and not r.reconciled
        )
        all_lines = payment_lines_to_reconcile + inv_lines
        if all_lines:
            try:
                all_lines.reconcile()
            except Exception as e:
                raise UserError(f"Error al conciliar pagos con la factura: {str(e)}")

        open_receivable = payment_lines_to_reconcile.filtered(lambda l: not l.reconciled)
        extra_credit = sum(abs(l.amount_residual) for l in open_receivable)
        if extra_credit > 0:
            last_line = self.installment_ids.filtered('selected')[-1] if self.installment_ids.filtered(
                'selected') else False
            if last_line:
                inst = last_line.installment_id
                if inst:
                    inst.advance = (inst.advance or 0.0) + extra_credit
                last_line.advance = inst.advance
            self.payment_note = (
                f"El cliente pagó {extra_credit:.2f} {invoice.currency_id.name} de más. Registrado como abono."
            )

        return payment

    def _reactivate_services_if_no_overdue(self, subscriptions):
        """Reactivar servicios si no hay más moras pendientes"""
        for subscription in subscriptions:
            remaining_overdue = self.env['subscription.installment'].get_pending_overdue_fees(subscription.id)
            if not remaining_overdue and subscription.subscription_state == '8_cut':
                # No hay más moras pendientes, reactivar servicio
                subscription.subscription_state = '3_progress'

    @staticmethod
    def _mark_installments_as_paid(installments, invoice, payment, advance=0.0):
        """
        Distribuye payment.amount sobre installments en orden:

        - Totalmente cubierta => state='paid', amount_total=0
        - Primera parcialmente cubierta => state='pending', amount_total=faltante y se detiene
        - Overpayment => todas 'paid' (amount_total=0)
        - Cuotas con amount_total=0 nunca quedan 'pending'
        - Ejecuta hooks solo para las que quedan 'paid'
        """
        if not installments:
            return

        currency = invoice.currency_id
        company = invoice.company_id
        pay_currency = getattr(payment, 'currency_id', currency) or currency
        pay_date = getattr(payment, 'date', fields.Date.context_today(invoice))

        # Obtener monto del pago en la moneda de la factura
        pay_amount = (getattr(payment, 'amount', 0.0) or 0.0) + advance
        if pay_currency.id != currency.id:
            pay_amount_in_invoice_cur = pay_currency._convert(pay_amount, currency, company, pay_date)
        else:
            pay_amount_in_invoice_cur = pay_amount

        # Total debido en este lote (sólo > 0)
        totals = [currency.round(inst.amount_total or 0.0) for inst in installments]
        batch_due = sum(a for a in totals if a > 0)

        # Si pagas de más o igual (considerando redondeo) => pagado
        if pay_amount_in_invoice_cur >= batch_due or currency.is_zero(batch_due - pay_amount_in_invoice_cur):
            for inst in installments:
                # Si la cuota ya es 0, igual marcamos como pagada (idempotente)
                vals = {
                    'state': 'paid',
                    'payment_date': fields.Date.today(),
                    'invoice_id': invoice.id,
                    'payment_ref': payment.name,
                }
                inst.write(vals)
                if inst.name == '100000' and not getattr(inst, 'service_task_created', False):
                    inst._create_installation_service()
                inst.quintil_tax_verificate()
            return

        # Pago parcial: distribuir y parar en la primera parcial
        remaining = max(0.0, pay_amount_in_invoice_cur)

        for inst in installments:
            due = currency.round(inst.amount_total or 0.0)

            # Cuotas ya en cero: siempre pagadas
            if currency.is_zero(due):
                vals = {
                    'state': 'paid',
                    'payment_date': fields.Date.today(),
                    'invoice_id': invoice.id,
                    'payment_ref': payment.name,
                }
                inst.write(vals)
                if inst.name == '100000' and not getattr(inst, 'service_task_created', False):
                    inst._create_installation_service()
                inst.quintil_tax_verificate()
                continue

            # ¿Alcanza para cubrirla completa?
            if remaining >= due or currency.is_zero(remaining - due):
                vals = {
                    'state': 'paid',
                    'payment_date': fields.Date.today(),
                    'invoice_id': invoice.id,
                    'payment_ref': payment.name,
                }
                inst.write(vals)
                if inst.name == '100000' and not getattr(inst, 'service_task_created', False):
                    inst._create_installation_service()
                inst.quintil_tax_verificate()

                remaining -= due
                if remaining < 0:
                    remaining = 0.0
                continue

            # No alcanza del esta es la ÚNICA que queda pendiente con el faltante
            if remaining > 0:
                faltante = currency.round(due - remaining)
                # Si el faltante son sólo decimales, consideramos pagada
                if currency.is_zero(faltante):
                    vals = {
                        'state': 'paid',
                        'payment_date': fields.Date.today(),
                        'invoice_id': invoice.id,
                        'payment_ref': payment.name,
                    }
                    inst.write(vals)
                    if inst.name == '100000' and not getattr(inst, 'service_task_created', False):
                        inst._create_installation_service()
                    inst.quintil_tax_verificate()
                else:
                    vals = {
                        'state': 'pending',
                        'payment_date': fields.Date.today(),
                        'invoice_id': invoice.id,
                        'payment_ref': payment.name,
                    }
                    inst.write(vals)
                break
            break

    # def _mark_installments_as_paid(installments, invoice, payment):
    #     for installment in installments:
    #         installment.write({
    #             'state': 'paid',
    #             'payment_date': fields.Date.today(),
    #             'invoice_id': invoice.id,
    #             'payment_ref': payment.name
    #         })
    #         # Si es cuota de instalación, se creará automáticamente el servicio por el hook en mark_as_paid
    #         if (installment.name == '100000' and
    #                 not installment.service_task_created):
    #             installment._create_installation_service()
    #         installment.quintil_tax_verificate()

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

    def print_ticket(self):
        return self.env.ref('sale_subscription_cashbox.action_ticket_caja_report').report_action(self)
        # return {
        #     'type': 'ir.actions.act_window',
        #     'res_model': self._name,
        #     'res_id': self.id,
        #     'view_mode': 'form',
        #     'target': 'new',
        #     'context': self.env.context,
        # }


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

    balance = fields.Float('Saldo', compute='_compute_balance')
    advance = fields.Float('Abono', related="installment_id.advance")

    # Campos adicionales para identificación
    is_installation_fee = fields.Boolean(related='installment_id.is_installation_fee', string='Es Instalación')
    is_overdue_fee = fields.Boolean(related='installment_id.is_overdue_fee', string='Es Mora')
    promotion_applied = fields.Boolean(related='installment_id.promotion_applied', string='Con Promoción')


    @api.depends('advance', 'amount_total')
    def _compute_balance(self):
        for wizard in self:
            wizard.balance = wizard.amount_total - wizard.advance
