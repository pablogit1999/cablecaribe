# Copyright 2025 Manexware S.A. (https://www.manexware.com).
# @author Manuel vega Ulloa <manuel.vega@manexware.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class IapAccount(models.Model):
    _inherit = "iap.account"

    provider = fields.Selection(
        selection_add=[("sms_sngcr", "SMS SNGCR")],
        ondelete={"sms_sngcr": "cascade"},
    )
    sms_sngcr_key = fields.Char(string="SMS Account")
    sms_sngcr_device_id = fields.Integer(string="Device ID")

    def _get_service_from_provider(self):
        if self.provider == "sms_sngcr":
            return "sms"

    @property
    def _server_env_fields(self):
        res = super()._server_env_fields
        res.update(
            {
                "sms_sngcr_key": {}
            }
        )
        return res
