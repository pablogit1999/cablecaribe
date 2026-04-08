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
    partner_id = fields.Many2one('res.partner', string='Cliente', related='contract_id.partner_id', store=True)
    partner_name = fields.Char(string='Nombre')
    partner_vat_type = fields.Many2one(
        string='Tipo identificación',
        comodel_name='identification.type',
        related='partner_id.identification_id')
    partner_vat = fields.Char(string='Identificación', related='partner_id.vat')
    street = fields.Char(string='Calle')
    street2 = fields.Char(string='Calle 2')
    zone_id = fields.Many2one(
        comodel_name="res.partner.zone",
        string="Zona",
        help="Zona del contacto."
    )
    neighborhood = fields.Char(string="Barrio")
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
        required=False,
    )
    installment_ids = fields.One2many(
        'subscription.installment.wizard.line', 'wizard_id', string='Cuotas')
    total_selected = fields.Monetary(
        string='Total Seleccionado', compute='_compute_totals', currency_field='currency_id')
    total_selected_final = fields.Monetary(
        string='Monto a cobrar', currency_field='currency_id')
    total_tx = fields.Monetary(
        string='Monto recibido', currency_field='currency_id', compute='compute_total_tx')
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

    advance = fields.Monetary('Abono',currency_field='currency_id', readonly=True, related='contract_id.advance_balance')

    allowed_payment_journal_ids = fields.Many2many(
        'account.journal',
        compute='_compute_allowed_payment_journal_ids',
        string='Diarios permitidos',
        store=False,
    )
    payment_wizard_ids = fields.One2many('subscription.payment.wizard','wizard_id', string='Pagos')
    change = fields.Monetary("Cambio", compute='compute_change')

    @api.depends('payment_wizard_ids.amount')
    def compute_change(self):
        for wizard in self:
            other_payments = sum(
                wizard.payment_wizard_ids.filtered(lambda x: x.type != 'cash').mapped('amount'))
            wizard.change = 0
            for rec in wizard.payment_wizard_ids:
                if rec.type == 'cash' and rec.amount > 0:
                    change = rec.amount + other_payments - (wizard.total_selected - wizard.advance)
                    if change > 0:
                        wizard.change = change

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
            bal = (w.total_tx or 0.0) + (w.advance or 0.0) - (w.total_selected or 0.0) - (w.change or 0.0)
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
            w.balance_box = f"""
                            <div style="text-align:center;">
                                <div style="font-size:18px; font-weight:bold; color:{color}; margin-top:4px;">{title} {amount}</div>
                            </div>
                        """

    @api.depends('payment_wizard_ids', 'payment_wizard_ids.amount')
    def compute_total_tx(self):
        for wizard in self:
            total_tx= 0
            for rec in wizard.payment_wizard_ids:
                total_tx += round(rec.amount, 2)
            wizard.total_tx = round(total_tx, 2)

    @api.onchange('total_selected', 'advance')
    def _onchange_total_selected_final(self):
        for wizard in self:
            wizard.total_selected_final = round((wizard.total_selected - wizard.advance),2)

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        session_id = self.env['cashbox.session'].search([('user_id', '=', self.env.uid), ('state', '=', 'open')])
        if session_id:
            result['session_id'] = session_id
        else:
            raise UserError("Debe abrir una sesión para facturar")
        default_payment_method = self.env['account.journal'].search([
            ('name', '=', 'Banco')
        ], limit=1)
        if default_payment_method:
            result['payment_method_id'] = default_payment_method.id
        journals = self.env['account.journal'].search([('use_in_cashbox', '=', True)], order='sequence')
        journal_lines = []
        for journal in journals:
            journal_lines.append(
                Command.create({
                    'journal_id': journal.id,
                    'sequence': journal.sequence,
                })
            )
        result['payment_wizard_ids'] = journal_lines
        return result

    @api.onchange('contract_id')
    def _onchange_contract_id(self):
        self.clear_data()
        if self.contract_id:
            self.write({'contract_id': self.contract_id})
            if not self.contract_id.installment_ids:
                raise UserError('Contratos sin cuotas')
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
        self.zone_id = contract.zone_id.id
        self.neighborhood = contract.neighborhood
        self.country_id = contract.country_id.id
        self.state_id = contract.state_id.id
        self.county_id = contract.county_id.id
        self.district_id = contract.district_id.id
        self.neighborhood_id = contract.neighborhood_id.id
        self.partner_latitude = contract.partner_latitude
        self.partner_longitude = contract.partner_longitude
        self.subscription_id = contract
        self.currency_id = contract.currency_id
        self.advance = contract.advance_balance
        self._onchange_total_selected_final()
        domain = [('subscription_id', '=', contract.id)]
        # if self.state_filter != 'all':
        #     domain.append(('state', '=', self.state_filter))
        if self.state_filter == 'pending':
            domain.append(('state', 'in', ['pending','mora', 'upcoming']))

        installments = self.env['subscription.installment'].search(domain)
        if installments:
            first_installment = installments[0]
            self.partner_id = first_installment.subscription_id.partner_id
            self.subscription_id = first_installment.subscription_id
            self.currency_id = first_installment.currency_id

            domain = [('contract_number', '=', contract.contract_number)]
            # if self.state_filter != 'all':
            #     domain.append(('state', '=', self.state_filter))
            if self.state_filter == 'pending':
                domain.append(('state', 'in', ['pending','mora', 'upcoming']))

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

        selected_installments = self.installment_ids.filtered('selected')

        # Validar que no sean cuotas de cortesía (gratis)
        courtesy_installments = selected_installments.filtered(lambda x: x.is_installation_fee and x.state in [ 'cancelled', 'paid'])
        if courtesy_installments:
            raise UserError(
                "No puede procesar cuotas de instalación que ya están pagadas o canceladas)")

        # NUEVA VALIDACIÓN: Verificar si hay cuotas de mora pendientes
        subscriptions_with_installments = selected_installments.mapped('installment_id')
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

        # try:
        if self.total_tx > 0:
            subscription_installment = self.env['subscription.installment']
            advance_value = self.contract_id.advance_balance
            payment_total = round(self.total_tx + advance_value, 2)
            installments_to_invoice = self.env['subscription.installment.wizard.line']
            for inst in selected_installments:
                if int(payment_total) >= int(inst.amount_total):
                    payment_total -= round(inst.amount_total, 2)
                    installments_to_invoice |= inst
            payment_mayor = max(self.payment_wizard_ids, key=lambda p: p.amount)
            invoice = subscription_installment._create_invoice_from_installments(installments_to_invoice,
                                                                                 payment_mayor.journal_id.payment_methods_id.id,
                                                                                 self.total_tx, self.change)
            for inst in installments_to_invoice:
                inst.installment_id.invoice_id = invoice.id
            for payment_wizard in self.payment_wizard_ids:
                if payment_wizard.amount <= 0:
                    continue
                if invoice:
                    payment_amount = payment_wizard.amount
                    if payment_wizard.type == 'cash':
                        payment_amount = payment_wizard.amount - self.change
                    payment = self._create_payment_from_invoice(invoice, payment_amount, payment_wizard)
                    invoice.session_id = self.session_id
                else:
                    payment = self._create_payment(self.contract_id, payment_wizard.amount, payment_wizard.journal_id.code)
                subscription_installment._create_subscription_payment_detail(installments_to_invoice, invoice, payment)
            # self._mark_installments_as_paid(selected_installments, invoice, payment, advance_value)

            # Contar tipos de cuotas procesadas
            installation_count = len(selected_installments.filtered('is_installation_fee'))
            overdue_count = len(selected_installments.filtered('is_overdue_fee'))

            service_message = ""
            if installation_count > 0:
                service_message += f" Se crearon {installation_count} servicios de instalación."
            vals = {}
            for payment in self.payment_wizard_ids:
                payment.amount_received = 0
                payment.amount = 0
            for name, field in self._fields.items():
                if name in ('id', 'create_uid', 'create_date', 'write_uid',
                            'write_date', 'state_filter', 'session_id', 'currency_id', 'payment_wizard_ids'):
                    continue
                if field.required:
                    continue  # 👈 mantenemos session_id y otros requeridos
                if field.type in ('one2many', 'many2many'):
                    vals[name] = [(5, 0, 0)]
                elif field.type in ('many2one', 'char', 'text', 'selection', 'html'):
                    vals[name] = False
                elif field.type in ('float', 'integer', 'monetary'):
                    vals[name] = 0
                elif field.type == 'boolean':
                    vals[name] = False
            self.write(vals)
            if invoice:
                return self.env.ref('sale_subscription_cashbox.action_ticket_caja_report_invoice').report_action(invoice)
            else:
                return self.env.ref('sale_subscription_cashbox.action_ticket_caja_report_payment').report_action(payment)

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'subscription.installment.wizard',
            'view_mode': 'form',
        }

        # return {
        #     'type': 'ir.actions.client', 'tag': 'display_notification',
        #     'params': {
        #         'title': 'Éxito',
        #         'message': f'Se procesaron {len(selected_installments)} cuotas. Factura: {invoice.name}{service_message}',
        #         'sticky': False, 'next': {'type': 'ir.actions.client', 'tag': 'reload'},
        #     }
        # }
        # except Exception as e:
        #     raise UserError(f"Error al procesar cuotas: {str(e)}")

    def _create_payment_from_invoice(self, invoice, amount, payment_wizard):
        partner = invoice.partner_id
        contract_ref = self.contract_id.contract_number
        payment_lines_to_reconcile = self.env['account.move.line']
        prev_payments = self.env['account.payment'].search([
            ('partner_id', '=', partner.id),
            ('state', '=', 'posted'),
            ('contract_id', '=', self.contract_id.id),
        ])

        # se usa para buscar abonos previos
        for pay in prev_payments:
            credit_lines = pay.line_ids.filtered(
                lambda l: l.account_id.account_type == 'asset_receivable'
                          and not l.reconciled
            )
            payment_lines_to_reconcile += credit_lines

        payment = None
        if amount > 0:
            payment_method_line = payment_wizard.journal_id.inbound_payment_method_line_ids[:1]
            if not payment_method_line:
                raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")

            installment_ids = []
            for installment in self.installment_ids.filtered(lambda x:x.selected):
                installment_ids.append(Command.link(installment.installment_id.id))

            payment = self.env['account.payment'].create({
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': partner.id,
                'advance': self.contract_id.advance_balance,
                'amount': amount,
                'currency_id': invoice.currency_id.id,
                'journal_id': payment_wizard.journal_id.id,
                'payment_method_line_id': payment_method_line.id,
                'cashbox_session_id': self.session_id.id,
                'contract': contract_ref,
                'ref': f'Pago cuotas contrato {contract_ref}',
                'contract_id': self.contract_id.id,
                'installment_ids': installment_ids,
                'bank_id': payment_wizard.bank_id.id,
                'credit_card_id': payment_wizard.credit_card_id.id,
                'lote': payment_wizard.lote,
                'date': payment_wizard.date,
                'payment_file': payment_wizard.payment_file if payment_wizard.payment_file else False,
                'bank_reference': payment_wizard.bank_reference if payment_wizard.bank_reference else False,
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

    def _create_payment(self, contract, amount, journal_code):
        journal_id = self.env['account.journal'].search([('code', '=', journal_code)], limit=1)
        if not journal_id:
            raise UserError("No se encontró método de pago configurado para el código {}".format(journal_code))
        partner = contract.partner_id
        contract_ref = contract.contract_number
        payment = None
        if amount > 0:
            payment_method_line = journal_id.inbound_payment_method_line_ids[:1]
            if not payment_method_line:
                raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")

            payment = self.env['account.payment'].create({
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': partner.id,
                'advance': self.contract_id.advance_balance,
                'amount': amount,
                'currency_id': contract.currency_id.id,
                'journal_id': journal_id.id,
                'payment_method_line_id': payment_method_line.id,
                'cashbox_session_id': self.session_id.id,
                'contract': contract_ref,
                'ref': f'Pago cuotas contrato {contract_ref}',
                'contract_id': contract.id,
            })
            payment.action_post()
        return payment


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




class SubscriptionInstallmentWizardLine(models.TransientModel):
    _name = 'subscription.installment.wizard.line'
    _description = 'Línea del Wizard de Cuotas'

    wizard_id = fields.Many2one('subscription.installment.wizard', ondelete='cascade')
    installment_id = fields.Many2one('subscription.installment', string='Cuota', required=True)
    subscription_id = fields.Many2one('sale.order', related='installment_id.subscription_id')
    selected = fields.Boolean(string='Seleccionar', default=False)

    # Campos relacionados
    name = fields.Char(compute='compute_name', string='No. Cuota')
    partner_id = fields.Many2one('res.partner', related='installment_id.partner_id', string='Cliente')
    subscription_state = fields.Selection(related='subscription_id.subscription_state', string='Estado subscripción')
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
    product_id = fields.Many2one(related='installment_id.product_id')
    product_price = fields.Monetary(related='installment_id.product_price', string='Precio')
    product_qty = fields.Integer(related='installment_id.product_qty')
    promotion_discount_percent = fields.Float(related='installment_id.promotion_discount_percent', string="% Descuento Aplicado",)

    balance = fields.Float('Saldo', related='installment_id.balance')
    advance = fields.Float('Abono', related="installment_id.advance")

    # Campos adicionales para identificación
    is_installation_fee = fields.Boolean(related='installment_id.is_installation_fee', string='Es Instalación')
    is_overdue_fee = fields.Boolean(related='installment_id.is_overdue_fee', string='Es Mora')
    promotion_applied = fields.Boolean(related='installment_id.promotion_applied', string='Con Promoción')
    payment_value =  fields.Monetary('Pago')


    @api.depends('installment_id')
    def compute_name(self):
        for record in self:
            if record.is_overdue_fee or record.is_installation_fee:
                record.name = record.installment_id.installment_observation + '\n' + record.start.strftime('%d/%m/%Y')
            elif record.installment_id.name.startswith('4'):
                record.name = record.installment_id.installment_observation or '' + '\n' + record.start.strftime('%d/%m/%Y')
            else:
                record.name = record.start.strftime('%d/%m/%Y')
