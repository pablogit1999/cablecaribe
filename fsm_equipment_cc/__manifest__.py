{
    "name": "FSM Equipment Management",
    "version": "17.0.0.2.0",
    "summary": "Gestiona ONUs instaladas en FSM y movimientos de stock",
    "category": "Services/Field Service",
    'description': """
                   Extiende FSM (Field Service) para:
                   - Seleccionar ONUs instaladas por número de serie.
                   - Restringir selección a bodega asignada al técnico.
                   - Permitir que varios usuarios compartan la misma bodega.
                   - Al terminar el servicio, trasladar ONUs a bodega del cliente y registrar el contrato.
                   """,
    "author": "Manexware S.A.",
    "website": "http://www.manexware.com",
    "license": "LGPL-3",
    "depends": ["industry_fsm",
                "account",
                "contacts",
                "incrementing_sequence_mixin",
                'sale_subscription_isp',
                "smartolt_connector",
                "stock",
                'fsm_equipment'],
    "data": [
        "security/ir.model.access.csv",
        'data/fsm_data.xml',
        'wizards/fsm_add_material.xml',
        "views/project_task_views.xml",
    ],
    "assets": {},
    "installable": True,
    "auto_install": False,
}
