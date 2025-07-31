from odoo import fields, models, _

class Website(models.Model):
    _inherit = 'website'
    _description = 'Website B2B mode Configurations'

    cs_b2b_mode = fields.Boolean('Enable B2B mode')


    def _get_b2b_config(self,user):
        b2b_config = {}
        if user.is_public:
            b2b_config['b2b_enabled'] = self.cs_b2b_mode
        return b2b_config