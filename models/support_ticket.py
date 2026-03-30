from odoo import api, fields, models


class SupportTicket(models.Model):
    _name = 'asla.support.ticket'
    _description = 'Support Ticket'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(string='Subject', required=True, tracking=True)
    description = fields.Text(string='Description')
    user_id = fields.Many2one('res.users', string='Submitted By', default=lambda self: self.env.user, readonly=True)
    partner_id = fields.Many2one('res.partner', string='Contact', related='user_id.partner_id', store=True)
    member_id = fields.Many2one('autoschool.member', string='Auto School')
    priority = fields.Selection([
        ('0', 'Low'),
        ('1', 'Normal'),
        ('2', 'High'),
        ('3', 'Urgent'),
    ], string='Priority', default='1', tracking=True)
    state = fields.Selection([
        ('new', 'New'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ], string='Status', default='new', required=True, tracking=True)
    category = fields.Selection([
        ('bug', 'Bug Report'),
        ('feature', 'Feature Request'),
        ('question', 'Question'),
        ('data', 'Data Issue'),
        ('access', 'Access Issue'),
        ('other', 'Other'),
    ], string='Category', default='other', tracking=True)
    channel_id = fields.Many2one('mail.channel', string='Chat Channel')

    def action_in_progress(self):
        self.write({'state': 'in_progress'})

    def action_resolve(self):
        self.write({'state': 'resolved'})

    def action_close(self):
        self.write({'state': 'closed'})

    def action_reopen(self):
        self.write({'state': 'new'})
