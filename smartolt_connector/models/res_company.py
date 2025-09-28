import logging

from .connection import ConnectionSmartoltApi

from odoo import models, fields

_logger = logging.getLogger(__name__)


class ResCompany(models.Model):
    """ Se adiciona la interfaz con Smartolt"""
    _inherit = 'res.company'

    smartolt_url = fields.Char(
        string='SmartOLT url',
        default='https://cablecaribe.concable.com.mx')
    smartolt_api_key = fields.Char(
        string='SmartOLT Apikey',
        default='09a72facea3f4ebabaf2c0abb197c6be')

    def get_smartolt_token(self):
        data = {
            'api_key': self.smartolt_api_key,
            'url': self.smartolt_url or """https://cablecaribe.concable.com.mx"""
        }
        return data

    def get_smartolt_api_client(self):
        """Devuelve una instancia del cliente API con los datos del wizard."""
        self.ensure_one()
        return ConnectionSmartoltApi(self.smartolt_url, self.smartolt_api_key)
