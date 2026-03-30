from odoo import api, fields, models, _
from markupsafe import Markup
import logging
import json
import re
import threading

_logger = logging.getLogger(__name__)

ASLA_BOT_WELCOME = Markup(
    "<p>Сайн байна уу! Би <b>AslaBot</b></p>"
    "<p>Автосургуулийн системийн тохиргоо, алдаа, хүсэлтийн талаар надад бичнэ үү.</p>"
    "<p>Дараах командуудыг ашиглаж болно:</p>"
    "<ul>"
    "<li><b>/ticket &lt;гарчиг&gt;</b> - Шинэ хүсэлт үүсгэх</li>"
    "<li><b>/my_tickets</b> - Миний хүсэлтүүд</li>"
    "<li><b>/help</b> - Тусламж</li>"
    "</ul>"
    "<p>Эсвэл ердөө л асуудлаа бичээрэй, AI тусламж өгнө.</p>"
)

ASLA_BOT_HELP = Markup(
    "<p><b>AslaBot тусламж:</b></p>"
    "<ul>"
    "<li><b>/ticket &lt;гарчиг&gt;</b> - Шинэ support ticket үүсгэнэ</li>"
    "<li><b>/my_tickets</b> - Таны нээлттэй хүсэлтүүдийг харуулна</li>"
    "<li><b>/help</b> - Энэ тусламжийг харуулна</li>"
    "</ul>"
    "<p>Эсвэл ердөө л асуудлаа бичээрэй — AI хариулт өгөхийн зэрэгцээ ticket автоматаар үүсгэнэ.</p>"
)

MCP_WEBHOOK_URL = "http://172.19.0.1:8091/odoo/ai-chat"
MCP_API_KEY = "Uma549yHJ-MkzsI05HxlzB1eN9b0HDxxB-NFfnPz6Go"


class AslaBot(models.AbstractModel):
    _name = 'asla.bot'
    _description = 'AslaBot Logic'

    def _get_aslabot_id(self):
        return self.env['ir.model.data']._xmlid_to_res_id('asla_bot.partner_aslabot')

    def _apply_logic(self, record, values, command=None):
        aslabot_id = self._get_aslabot_id()
        _logger.info("AslaBot _apply_logic: aslabot_id=%s, record=%s(%s)", aslabot_id, record._name, record.id)

        if not aslabot_id:
            _logger.warning("AslaBot partner not found")
            return

        author_id = values.get('author_id')
        _logger.info("AslaBot: author_id=%s, body=%s", author_id, values.get('body', '')[:50])

        if author_id == aslabot_id:
            _logger.info("AslaBot: skipping own message")
            return

        body = values.get('body', '')
        is_private = self._is_bot_in_private_channel(record, aslabot_id)
        _logger.info("AslaBot: is_private_channel=%s", is_private)

        if not is_private:
            return

        answer = self._get_answer(record, body, values, author_id)
        _logger.info("AslaBot: answer=%s", str(answer)[:100] if answer else "None")

        if answer:
            record.sudo().with_context(mail_create_nosubscribe=True).message_post(
                body=answer,
                author_id=aslabot_id,
                message_type='comment',
                subtype_xmlid='mail.mt_comment',
            )
            _logger.info("AslaBot: response posted to channel %s", record.id)

    def _is_bot_in_private_channel(self, record, aslabot_id):
        if record._name != 'mail.channel':
            _logger.info("AslaBot: not a mail.channel (%s)", record._name)
            return False
        _logger.info("AslaBot: channel_type=%s, partner_ids=%s", record.channel_type, record.channel_partner_ids.ids)
        if record.channel_type != 'chat':
            return False
        return aslabot_id in record.channel_partner_ids.ids

    def _get_answer(self, record, body, values, author_id):
        clean = re.sub(r'<[^>]+>', '', body.strip()).strip()
        _logger.info("AslaBot: clean message='%s'", clean[:100])

        if clean.startswith('/help'):
            return ASLA_BOT_HELP

        if clean.startswith('/ticket'):
            subject = clean[7:].strip()
            if not subject:
                return Markup("<p>Ticket-ийн гарчгийг бичнэ үү. Жишээ: <b>/ticket Нэвтрэх боломжгүй байна</b></p>")
            return self._create_ticket(record, subject, author_id)

        if clean.startswith('/my_tickets'):
            return self._list_tickets(author_id)

        # Free-form messages: AI response only, no ticket
        if len(clean) > 1:
            self._send_to_ai_async(record.id, clean, author_id)
            return Markup("<p><i>AI хариултыг бэлтгэж байна...</i></p>")

        return None

    def _send_to_ai_async(self, channel_id, message, author_id):
        db_name = self.env.cr.dbname
        aslabot_id = self._get_aslabot_id()
        user = self.env['res.users'].search([('partner_id', '=', author_id)], limit=1)
        user_name = user.name if user else "User"

        def _do_ai_call():
            import urllib.request
            try:
                _logger.info("AslaBot AI: calling MCP for channel %s", channel_id)
                payload = json.dumps({
                    "message": message,
                    "session_id": f"aslabot-{channel_id}",
                    "user_name": user_name,
                }).encode()

                req = urllib.request.Request(
                    MCP_WEBHOOK_URL,
                    data=payload,
                    headers={
                        "Content-Type": "application/json",
                        "X-API-Key": MCP_API_KEY,
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=130) as resp:
                    result = json.loads(resp.read().decode())
                    ai_response = result.get("response", "")

                _logger.info("AslaBot AI: got response (%d chars)", len(ai_response))

                if ai_response:
                    import odoo
                    registry = odoo.registry(db_name)
                    with registry.cursor() as cr:
                        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
                        channel = env['mail.channel'].browse(channel_id)
                        if channel.exists():
                            # Convert markdown-style response to safe HTML
                            import html
                            safe = html.escape(ai_response)
                            safe = safe.replace("\n", "<br/>")
                            safe = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', safe)
                            body_html = Markup("<p>") + Markup(safe) + Markup("</p>")
                            channel.with_context(mail_create_nosubscribe=True).message_post(
                                body=body_html,
                                author_id=aslabot_id,
                                message_type='comment',
                                subtype_xmlid='mail.mt_comment',
                            )
                            _logger.info("AslaBot AI: posted response to channel %s", channel_id)

            except Exception as e:
                _logger.exception("AslaBot AI call failed: %s", e)

        thread = threading.Thread(target=_do_ai_call, daemon=True)
        thread.start()

    def _create_ticket(self, record, subject, author_id):
        user = self.env['res.users'].search([('partner_id', '=', author_id)], limit=1)

        ticket = self.env['asla.support.ticket'].sudo().create({
            'name': subject,
            'user_id': user.id if user else self.env.uid,
            'channel_id': record.id if record._name == 'mail.channel' else False,
        })

        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        ticket_url = f"{base_url}/web#id={ticket.id}&model=asla.support.ticket&view_type=form"

        return Markup(
            '<p>Ticket #%s үүсгэлээ: <b>%s</b> '
            '(<a href="%s">харах</a>)</p>'
        ) % (ticket.id, subject, ticket_url)

    def _list_tickets(self, author_id):
        user = self.env['res.users'].search([('partner_id', '=', author_id)], limit=1)
        if not user:
            return Markup("<p>Хэрэглэгч олдсонгүй.</p>")

        tickets = self.env['asla.support.ticket'].sudo().search([
            ('user_id', '=', user.id),
            ('state', 'not in', ['closed']),
        ], order='create_date desc', limit=10)

        if not tickets:
            return Markup("<p>Танд нээлттэй ticket байхгүй байна.</p>")

        state_labels = {'new': 'Шинэ', 'in_progress': 'Хийгдэж байна', 'resolved': 'Шийдсэн'}
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')

        lines = []
        for t in tickets:
            url = f"{base_url}/web#id={t.id}&model=asla.support.ticket&view_type=form"
            state = state_labels.get(t.state, t.state)
            lines.append(f'<li><a href="{url}">#{t.id}</a> - {t.name} [{state}]</li>')

        return Markup('<p><b>Таны нээлттэй ticket-үүд:</b></p><ul>%s</ul>') % Markup(''.join(lines))
