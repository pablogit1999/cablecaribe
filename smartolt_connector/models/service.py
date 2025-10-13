# -*- coding: utf-8 -*-
from odoo import models, fields, _


class SmartOLTService(models.Model):
    _name = "smartolt.service"
    _description = "Puerto Ethernet ONU"

    name = fields.Char("service port")
    onu_id = fields.Many2one("smartolt.onu", string="ONU" )
    cvlan = fields.Char("CVLAN")
    svlan = fields.Char("SVLAN")
    vlan = fields.Char("VLAN")
    tag_transform_mode = fields.Char("Tag Transform Mode")
    download_speed = fields.Char("Download Speed")
    upload_speed = fields.Char("Upload Speed")

    def import_from_array(self, data_list, onu_id=None):
        for item in data_list:
            vals = {
                'name': item.get('service_port'),
                'onu_id': onu_id,
                'cvlan': item.get('cvlan'),
                'svlan': item.get('svlan'),
                'vlan': item.get('vlan'),
                'tag_transform_mode': item.get('tag_transform_mode'),
                'download_speed': item.get('download_speed'),
                'upload_speed': item.get('upload_speed'),
            }
            existing = self.search([('name', '=', item.get('service_port'))], limit=1)
            if existing:
                existing.write(vals)
            else:
                self.create(vals)
