# -*- coding: utf-8 -*-
###################################################################################
#    A part of Contigo Project <https://www.manexware.com>
#
#    Manexware S.A.
#    Copyright (C) 2018-TODAY Manexware S.A. (<https://www.manexware.com>).
#    Author: Manuel Vega (<https://www.manexware.com>)
#
#    This program is free software: you can modify
#    it under the terms of the GNU Affero General Public License (AGPL) as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
#    noinspection PyStatementEffect
###################################################################################

{
    'name': "Reporte Inventario-Ventas Costa Rica",

    'summary': """Modulo personalizado de reportes ventas para Costa Rica""",

    'description': """
    Descuento Global
    """,

    'author': 'Manexware',
    'company': 'Manexware',
    'website': 'https://manexware.com',
    'category': 'Sales',
    'version': '17.0.1.0.1',
    'license': 'LGPL-3',
    'depends': ['sale_stock', 'report_xlsx', 'stock_account'],

    'data': [
        "security/ir.model.access.csv",
        "report/reports.xml",
        "wizard/wizard_sale_vs_cost.xml",
    ],
    'demo': [
    ],
}
