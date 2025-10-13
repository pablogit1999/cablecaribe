# -*- coding: utf-8 -*-
from odoo import models, fields, _


class SmartOLTEthernetPort(models.Model):
    _name = "smartolt.ethernet.port"
    _description = "Puerto Ethernet ONU"

    name = fields.Char('Port')
    onu_id = fields.Many2one("smartolt.onu", string="ONU" )
    admin_state = fields.Char(string="Admin State")
    mode = fields.Char(string="Mode")
    dhcp = fields.Char("DHCP Mode")
    vlan = fields.Char("VLAN")
    allowed_vlans = fields.Char("Allowed VLANs")

    def import_from_array(self, data_list, onu_id=None):
        for item in data_list:
            vals = {
                'name': item.get('port'),
                'onu_id': onu_id,
                'admin_state': item.get('admin_state'),
                'mode': item.get('mode'),
                'dhcp': item.get('dhcp'),
                'vlan': item.get('vlan'),
                'allowed_vlans': item.get('allowed_vlans'),
            }
            existing = self.search([('name', '=', item.get('port'))], limit=1)
            if existing:
                existing.write(vals)
            else:
                self.create(vals)
