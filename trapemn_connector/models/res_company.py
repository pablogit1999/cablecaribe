import json
import logging
import urllib3
import requests

from odoo import models, fields, api



class ResCompany(models.Model):
    """ Se adiciona la interfaz con Trapemn"""
    _inherit = 'res.company'

    t_active = fields.Boolean(
        string='Estado')
    t_url = fields.Char()
    t_api_token = fields.Char()
    t_description = fields.Text()

