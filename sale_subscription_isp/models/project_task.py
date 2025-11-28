import logging

from odoo import fields, models, api, _

_logger = logging.getLogger(__name__)


class ProjectTask(models.Model):
    _inherit = "project.task"

    contract_id = fields.Many2one('sale.order', string="Contrato")

    subs_street = fields.Char(string='Calle', related='contract_id.location_id.street', readonly=False, store=True,)
    subs_street2 = fields.Char(string='Calle 2', related='contract_id.location_id.street2', readonly=False, store=True)
    subs_zip = fields.Char(string='Código postal', change_default=True, related='contract_id.location_id.zip', readonly=False, store=True)
    subs_city = fields.Char(string='Ciudad', related='contract_id.location_id.city', readonly=False, store=True)
    subs_state_id = fields.Many2one("res.country.state", string='Provincia', ondelete='restrict',
                               domain="[('country_id', '=?', country_id)]")
    subs_country_id = fields.Many2one('res.country', string='País', ondelete='restrict', related='contract_id.location_id.country_id', readonly=False, store=True)
    subs_country_code = fields.Char(related='subs_country_id.code', string="Código País")
    subs_county_id = fields.Many2one("res.country.county", string="Canton", related='contract_id.location_id.county_id', readonly=False, store=True)
    subs_district_id = fields.Many2one("res.country.district", string="District", related='contract_id.location_id.district_id', readonly=False, store=True)
    subs_neighborhood_id = fields.Many2one("res.country.neighborhood", string="Neighborhood", related='contract_id.location_id.neighborhood_id', readonly=False, store=True)
    subs_partner_latitude = fields.Float(string='Latitud', digits=(10, 7), related='contract_id.location_id.partner_latitude', readonly=False, store=True)
    subs_partner_longitude = fields.Float(string='Longitud', digits=(10, 7), related='contract_id.location_id.partner_longitude', readonly=False, store=True)

    it_is_an_installation = fields.Boolean(_('Es una instalación'))

    service_type = fields.Selection(
        string='Tipo Servicio',
        selection=[
            ('install', 'Instalación'),
            ('support', 'Soporte'),
            ('internet', 'Internet'),
            ('tv', 'TV'),
            ('transfer', 'Traslado'),
            ('tv_additional', 'Mano de Obra TV adicional'),
            ('cut', 'Corte'),
            ('retire', 'Retiro')
        ]
    )
    reason = fields.Selection(
        string='Motivo',
        selection=[
            ('slow_internet', 'Internet Lento'),
            ('no_signal', 'Sin Señal'),
            ('change_password', 'Cambio de Contraseña'),
            ('bad_internet', 'Internet Lento'),
            ('bad_wifi', 'Problemas de Wifi'),
            ('change_onu', 'Cambio de ONU'),
        ]
    )
