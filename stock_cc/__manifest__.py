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
    'name': "Inventario Cable Caribe",
    'summary': '',
    'author': "Manexware S.A",
    'website': "https://www.manexware.com",
    'category': 'Stock',
    "version": "17.0.1.0.0",
    'license': 'LGPL-3',

    # any module necessary for this one to work correctly
    'depends': ['stock'],

    # always loaded
    'data': [
        'views/res_users_view.xml'
    ],

    'installable': True,
    'application': True,
}
