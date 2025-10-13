# -*- coding: utf-8 -*-
from odoo import models, fields, api

class OnuCreateFSMWizard(models.TransientModel):
    _name = "onu.create.fsm.wizard"
    _description = "Crear Orden FSM desde ONU"

    onu_id = fields.Many2one("smartolt.onu", required=True, string="ONU")
    order_type = fields.Selection([
        ("install", "Instalación"),
        ("migration", "Migración"),
        ("cut", "Corte"),
        ("reconnect", "Reconexión"),
        ("support", "Soporte / Avería"),
    ], required=True, default="install")
    description = fields.Text("Descripción")
    schedule_date_start = fields.Datetime("Inicio Programado")
    # Enlaces con SmartOLT
    pon_id = fields.Many2one("smartolt.pon.port", string="PON")
    olt_id = fields.Many2one(related="pon_id.olt_id", string="OLT", store=True)
    odb_id = fields.Many2one("smartolt.odb", string="ODB")
    zone_id = fields.Many2one("smartolt.zone", string="Zona")
    vlan_id = fields.Many2one("smartolt.vlan", string="VLAN")
    iptv_profile_id = fields.Many2one("smartolt.iptv", string="Perfil IPTV")
    speed_profile_id = fields.Many2one("smartolt.speed_profile", string="Perfil Velocidad")

    # Campos prácticos para cuadrillas
    gps_latitude = fields.Float(related="onu_id.latitude", string="Latitud", store=True)
    gps_longitude = fields.Float(related="onu_id.longitude", string="Longitud", store=True)
    onu_serial = fields.Char(related="onu_id.serial", string="Serial ONU", store=True)
    customer_ref = fields.Char("Referencia Cliente")

    # SLA simple (demostrativo)
    sla_hours = fields.Integer("SLA (horas)", default=24)
    deadline = fields.Datetime("Fecha Límite")

    # checklist_ids = fields.One2many("fsm.checklist.item", "order_id", string="Checklist")
    photo_ids = fields.Many2many("ir.attachment", string="Fotos Evidencia")
    sla_rule_id = fields.Many2one("fsm.sla.rule", string="Regla SLA Aplicada")

    def action_create(self):
        self.ensure_one()
        vals = {
            "name": f"{self.order_type.upper()} - {self.onu_id.serial}",
            "description": self.description or f"Orden {self.order_type} para ONU {self.onu_id.serial}",
            "schedule_date_start": self.schedule_date_start,
            "onu_id": self.onu_id.id,
            "pon_id": self.onu_id.pon_id.id,
            "odb_id": self.onu_id.odb_id.id,
            "zone_id": self.onu_id.zone_id.id,
            "vlan_id": self.onu_id.vlan_id.id,
            "iptv_profile_id": self.onu_id.iptv_profile_id.id,
            "speed_profile_id": self.onu_id.speed_profile_id.id,
            # fieldservice basics
            "location_id": False,  # puedes mapear con un modelo de cliente/lugar si procede
            "stage_id": self.env.ref("smartolt_fsm.stage_pending").id,
        }
        order = self.env["fsm.order"].create(vals)
        return {
            "type": "ir.actions.act_window",
            "res_model": "fsm.order",
            "res_id": order.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_close_order(self):
        for rec in self:
            # Cierra orden FSM y actualiza ONU
            if rec.onu_id:
                rec.onu_id.action_sync_wan()
                rec.onu_id.action_sync_wifi()
            rec.stage_id = self.env.ref("smartolt_fsm.stage_done").id
        return True

    def action_generate_checklist(self):
        for rec in self:
            if not rec.order_type_id:
                continue
            templates = self.env["fsm.checklist.template"].search([("order_type_id", "=", rec.order_type_id.id)])
            for t in templates:
                self.env["fsm.checklist.item"].create({
                    "order_id": rec.id,
                    "name": t.name,
                    "is_done": False,
                })

    @api.onchange("sla_hours")
    def _onchange_sla(self):
        if self.schedule_date_start and self.sla_hours:
            self.deadline = fields.Datetime.add(self.schedule_date_start, hours=self.sla_hours)

    def action_open_onu(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "smartolt.onu",
            "res_id": self.onu_id.id,
            "view_mode": "form",
            "target": "current",
        }

    # Acciones rápidas (invocan API SmartOLT a través de campos de la ONU)
    def action_authorize_onu(self):
        self.ensure_one()
        return self.onu_id.action_authorize(
            self.onu_id.speed_profile_id and self.onu_id.speed_profile_id.profile_id or False,
            self.onu_id.vlan_id and self.onu_id.vlan_id.vlan_id or False)

    def action_move_onu(self):
        self.ensure_one()
        return self.onu_id.action_move(self.pon_id and self.pon_id.pon_id or False)

    def action_update_onu_identity(self, new_serial=False, new_mac=False):
        self.ensure_one()
        return self.onu_id.action_update_identity(new_serial, new_mac)
