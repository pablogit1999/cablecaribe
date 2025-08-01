from odoo import models, fields, api, _
from odoo.osv import expression
from odoo.exceptions import ValidationError


class Equipment(models.Model):
    _name = "fsm.equipment"
    _description = "Partner-Owned Equipment"
    _inherit = ["mail.thread", "mail.activity.mixin", "incrementing.sequence.mixin"]
    _sequence_group = "parent_id"

    name = fields.Char(string="SN")
    code = fields.Char(string="MAC")
    state = fields.Selection(
        selection=[
        ('stock', 'En stock'),
        ('installed', 'Instalado'),
        ('authorize', 'Autorizado'),
        ('assigned', 'Asignado'),
        ('retired', 'Retirado')
    ], default='stock', string="Estado")
    state_onu = fields.Selection(
        selection=[
        ('enable', 'Habilitado'),
        ('disable', 'Deshabilitado'),
    ],
        default='enable', string="Estado")
    state_catv = fields.Selection([
        ('draft', 'Sin servicio'),
        ('enable', 'Habilitado'),
        ('disable', 'Deshabilitado')
    ], default='draft', string="Estado")
    subscription_id = fields.Many2one(comodel_name='sale.order', string="Subscripción")
    picking_id = fields.Many2one(comodel_name='stock.picking', string="Entrega relacionada")
    message = fields.Text()
    tag_ids = fields.Many2many(
        comodel_name="fsm.equipment.tag",
        string="Tags",
    )
    description = fields.Text(tracking=True)
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Physical Address",
        tracking=True,
        ondelete="restrict",
        required=False,
    )
    location_notes = fields.Text(
        string="Physical Location Notes",
        tracking=True,
        help="Any useful information about physical location "
        "(door codes, directions, etc.).",
    )
    task_ids = fields.Many2many(
        comodel_name="project.task",
        relation="fsm_task_equipment_rel",
        column1="equipment_id",
        column2="task_id",
        string="Interventions",
    )
    active = fields.Boolean(
        default=True,
        tracking=True,
    )
    parent_id = fields.Many2one(
        "fsm.equipment",
        tracking=True,
    )
    inherited_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Main Equipment Location",
        readonly=True,
        compute="_compute_inherited_partner_id",
        recursive=True,
    )
    child_ids = fields.One2many(
        "fsm.equipment",
        inverse_name="parent_id",
        string="Components",
        tracking=True,
    )
    product_id = fields.Many2one(
        "product.product",
        ondelete="restrict",
        help="The product that represents this equipment, if any.",
    )

    @api.depends("parent_id", "parent_id.partner_id")
    def _compute_inherited_partner_id(self):
        for rec in self:
            if not rec.parent_id:
                rec.inherited_partner_id = False
                continue
            rec.inherited_partner_id = (
                rec.parent_id.partner_id or rec.parent_id.inherited_partner_id
            )

    @api.constrains("product_id", "partner_id")
    def _constrain_only_root_has_partner(self):
        for rec in self:
            if rec.partner_id and rec.parent_id:
                raise ValidationError(
                    _("Only top-level (root) equipments can be linked to a partner.")
                )
            if not rec.parent_id and not rec.partner_id:
                raise ValidationError(
                    _("Top-level (root) equipments must be linked to a partner.")
                )

    @api.model
    def name_search(self, name="", args=None, operator="ilike", limit=100):

        args = args or []
        domain = expression.AND(
            [
                args,
                [
                    "|",
                    "|",
                    ("code", operator, name),
                    ("name", operator, name),
                    ("partner_id.name", operator, name),
                ],
            ]
        )

        if name:
            equipments = self.search(
                domain,
                limit=limit,
            )
        else:
            equipments = self.search(args, limit=limit)
        return [(equipment.id, equipment.display_name) for equipment in equipments]

    def action_view_equipment(self):
        return {
            "name": "Equipment",
            "view_type": "form",
            "view_mode": "form",
            "res_id": self.id,
            "context": self.env.context,
            "res_model": "fsm.equipment",
            "type": "ir.actions.act_window",
        }

    @api.depends("code", "name")
    def _compute_display_name(self):
        for rec in self:
            tag_part = "[%s] " % rec.code if rec.code else ""
            name = rec.name or ""
            rec.display_name = tag_part + name

    def _get_api_client(self):
        """Devuelve una instancia del cliente API con los datos del wizard."""
        self.ensure_one()
        return ConnectionSmartoltApi(self.url, self.token)

    def action_activate_device(self):
        for device in self:
            self.ensure_one()
            conn = device._get_api_client()
            device.message = ''
            try:
                json_data_u = conn.unconfigured_onus_for_olt(olt_id, sn)
                json_data = conn.get_onu_details(sn)
                payload_authorize = {
                    'olt_id': json_data['data']['onu_details']['olt_id'],
                    'pon_type': json_data_u['data']['response']['pon_type'],
                    'board': json_data['data']['onu_details']['board'],
                    'port': json_data['data']['onu_details']['port'],
                    'sn': json_data['data']['onu_details']['sn'],
                    'vlan': json_data['data']['onu_details']['service_ports'][0]['vlan'],
                    'onu_type': json_data['data']['onu_details']['onu_type_name'],
                    'zone': json_data['data']['onu_details']['zone_name'],
                    'odb': json_data['data']['onu_details']['odb_name'],
                    'name': device.subscription_id.partner_id.name,
                    'address_or_comment': device.subscription_id.partner_id.street,
                    'onu_mode': json_data['data']['onu_details']['mode'],
                    'onu_external_id': json_data['data']['response']['onu'],
                }
                json_data = conn.authorize_onu(payload_authorize)
                if json_data.get('status') and json_data.get('response_code') == 'success':
                    device.state = 'authorize'
                    device.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
                else:
                    device.message = json.dumps(json_data, indent=2, ensure_ascii=False)
            except Exception as e:
                device.message = f"Ocurrió un error: {str(e)}"

    @api.onchange('serial_number')
    def _onchange_serial_number(self):
        if self.serial_number:
            self.name = f'ONU: {self.serial_number}'
        else:
            self.name = 'ONU'