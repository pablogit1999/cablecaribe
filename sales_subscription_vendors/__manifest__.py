# -*- coding: utf-8 -*-
{
    'name': "salespeople",
    'summary': "Subscripción - para vendedores",
    'description': """
                   Subscripción - para vendedores
    """,
    'author': "Manexware S.A.",
    'website': "https://www.manexware.com",
    'category': 'Uncategorized',
    'version': '17.0.1.0.0',
    'depends': ['base', 'sale', 'sale_subscription', 'sale_subscription_isp'],
    'data': [
        # 'security/ir.model.access.csv',
        'views/sale_subscription_view_inherit.xml',
        'views/menu.xml',
    ]
}
