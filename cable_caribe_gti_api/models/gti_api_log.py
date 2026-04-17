import logging
from odoo import models, fields

_logger = logging.getLogger(__name__)


class GtiApiLog(models.Model):
    _name = 'gti.api.log'
    _description = 'GTI API Log'
    _order = 'fecha_hora desc'

    endpoint = fields.Selection([
        ('consulta_factura',  'ConsultaFactura'),
        ('consulta_nombre',   'ConsultaNombre'),
        ('consulta_rubros',   'ConsultaRubros'),
        ('pagar',             'Pagar'),
        ('reversar',          'Reversar'),
    ], string='Endpoint', required=True, index=True)

    fecha_hora = fields.Datetime(
        string='Fecha / Hora',
        required=True,
        index=True,
        default=fields.Datetime.now,
    )

    usuario_gti      = fields.Char(string='Usuario GTI',      size=128)
    id_deudor        = fields.Char(string='IdDeudor',          size=30)
    factura          = fields.Char(string='Factura',           size=20)
    periodo          = fields.Char(string='Periodo',           size=8)
    cliente_cod      = fields.Char(string='Cliente',           size=10)
    contrato         = fields.Char(string='Contrato',          size=10)
    tipo_busqueda    = fields.Char(string='TipoBusqueda',      size=2)
    monto            = fields.Float(string='Monto')
    banco            = fields.Char(string='Banco',             size=5)
    agencia          = fields.Char(string='Agencia',           size=6)
    nota_credito     = fields.Float(string='NotaCredito')
    codigo_respuesta = fields.Char(string='Cód. Respuesta',    size=10)
    exito            = fields.Boolean(string='Exitoso',        default=False)
    detalle_respuesta= fields.Text(string='Detalle respuesta')
    error_msg        = fields.Text(string='Error')
    partner_id       = fields.Many2one('res.partner', string='Cliente', ondelete='set null')

    exito_label = fields.Char(
        string='Estado',
        compute='_compute_exito_label',
        store=True,
    )

    def _compute_exito_label(self):
        for rec in self:
            rec.exito_label = '✅ OK' if rec.exito else '❌ Error'