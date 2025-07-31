from odoo import models, fields, api, _


class WizardSalesVsCosts(models.TransientModel):
    _name = 'wizard.sales.vs.costs'
    _description = 'Ventas vs costos generales por transacción'

    date_start = fields.Date('Fecha Inicio')
    date_end = fields.Date('Fecha Fin', required=True)

    def get_data(self):
        dict_sale = {}
        domain_sale = [
            ('state', '=', 'sale'),
            ('date_order', '<=', self.date_end),
        ]

        if self.date_start:
            domain_sale.append(('date_order', '>=', self.date_start))

        sales = self.env['sale.order'].search(domain_sale)
        result = []
        lines_dict = []
        # capturar movimientos de factura
        for sale in sales:
            for order_line in sale.order_line:
                price = order_line.currency_id._convert(
                    order_line.price_unit,
                    order_line.company_id.currency_id,
                    order_line.company_id,
                    order_line.order_id.date_order,
                )
                price_subtotal = order_line.currency_id._convert(
                    order_line.price_subtotal,
                    order_line.company_id.currency_id,
                    order_line.company_id,
                    order_line.order_id.date_order,
                )
                dict_order_lines = {
                    'date': order_line.order_id.date_order,
                    'line_id': order_line,
                    'currency_id': order_line.currency_id.id,
                    'order_name': order_line.order_id.name,
                    'l10n_latam_document_number': '',
                    'partner_id': order_line.order_id.partner_id,
                    'code': order_line.product_id.default_code,
                    'product_id': order_line.product_id,
                    'description': order_line.product_id.name,
                    'tracking': order_line.product_id.tracking,
                    'account': 'order_line.account_id',
                    'quantity': order_line.product_uom_qty,
                    'price': price,
                    'discount': order_line.discount,
                    'amount': price_subtotal,
                }

                lines_dict.append(dict_order_lines)
        # capturar movimientos de sale order
        for line in lines_dict:
            moves_ids = line['line_id']._get_outgoing_incoming_moves()
            cost = 0
            if line['product_id']:
                cost = line['product_id']._compute_average_price(0, line['line_id'].product_uom_qty, line['line_id'].move_ids)
            if line['tracking'] == 'none':
                line['serial'] = ''
                line['cost'] = cost
                result.append(line)
            else:
                for moves in moves_ids:
                    for move_line in moves.move_line_ids:
                        report_line = line.copy()
                        if line['order_name'] == 'S00163':
                            print('stop')
                        report_line['quantity'] = move_line.quantity_product_uom
                        report_line['serial'] = move_line.lot_id.name
                        report_line['cost'] = cost
                        result.append(report_line)


        return result


    def action_get_report_xls(self):
        return self.env.ref('sale_stock_cr.report_sales_vs_costs_xlsx').report_action(self)
