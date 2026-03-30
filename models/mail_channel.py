from odoo import api, models
import logging

_logger = logging.getLogger(__name__)


class MailChannel(models.Model):
    _inherit = 'mail.channel'

    def _message_post_after_hook(self, message, msg_vals):
        _logger.info("AslaBot hook fired on channel %s, author=%s", self.id, msg_vals.get('author_id'))
        try:
            self.env['asla.bot']._apply_logic(self, msg_vals)
        except Exception:
            _logger.exception("AslaBot _apply_logic error")
        return super()._message_post_after_hook(message=message, msg_vals=msg_vals)
