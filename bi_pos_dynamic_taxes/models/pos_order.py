# -*- coding: utf-8 -*-
# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models, api, _, tools
import logging
_logger = logging.getLogger(__name__)
from odoo.exceptions import UserError, ValidationError


class PosOrder(models.Model):
	_inherit = 'pos.order'

	@api.model
	def create_from_ui(self, orders, draft=False):
		order_ids = super(PosOrder, self).create_from_ui(orders,draft)

		for order in order_ids:
			pos_order_id = self.browse(order['id'])
			if pos_order_id:
				ref_order = [o['data'] for o in orders if o['data'].get('name') == pos_order_id.pos_reference]
				for order in ref_order:
					line1 = order.get('lines')
					for line in pos_order_id.lines:
						for a in line1:
							if a[2].get('product_id'):
								if line.product_id.id == a[2].get('product_id'):
									if a[2].get('tax_id_include_base'):
										bi_taxes_id = a[2].get('tax_id_include_base')
										line.tax_ids = [(6, 0, bi_taxes_id)]
										line.tax_ids_after_fiscal_position = [(6, 0, bi_taxes_id)]

		return order_ids

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4: