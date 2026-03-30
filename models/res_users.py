from odoo import api, fields, models
from markupsafe import Markup


ASLA_BOT_WELCOME = Markup(
    "<p>Сайн байна уу! Би <b>AslaBot</b></p>"
    "<p>Автосургуулийн системийн тохиргоо, алдаа, хүсэлтийн талаар надад бичнэ үү.</p>"
    "<p>Дараах командуудыг ашиглаж болно:</p>"
    "<ul>"
    "<li><b>/ticket &lt;гарчиг&gt;</b> - Шинэ хүсэлт үүсгэх</li>"
    "<li><b>/my_tickets</b> - Миний хүсэлтүүд</li>"
    "<li><b>/help</b> - Тусламж</li>"
    "</ul>"
)


class ResUsers(models.Model):
    _inherit = 'res.users'

    aslabot_state = fields.Selection([
        ('not_initialized', 'Not initialized'),
        ('initialized', 'Initialized'),
    ], string='AslaBot Status', default='not_initialized', readonly=True)

    def _init_messaging(self):
        if self.aslabot_state in [False, 'not_initialized'] and self._is_internal():
            self._init_aslabot()
        return super()._init_messaging()

    def _init_aslabot(self):
        self.ensure_one()
        aslabot_id = self.env['ir.model.data']._xmlid_to_res_id('asla_bot.partner_aslabot')
        if not aslabot_id:
            return
        channel_info = self.env['mail.channel'].channel_get([aslabot_id, self.partner_id.id])
        channel = self.env['mail.channel'].browse(channel_info['id'])
        channel.sudo().message_post(
            body=ASLA_BOT_WELCOME,
            author_id=aslabot_id,
            message_type='comment',
            subtype_xmlid='mail.mt_comment',
        )
        self.sudo().aslabot_state = 'initialized'
        return channel
