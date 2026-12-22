# -*- coding: utf-8 -*-
from odoo import api, fields, models


class CargoCrossStuffPerformance(models.Model):
    """Port of the source's "Perform Cross Stuff" doctype. First pass: core
    fields and the completion link to Cross Stuff Job are ported; the
    source's container-reordering/reshuffle logic (417-line controller) is
    a follow-up refinement, not yet ported here."""

    _name = "cargo.cross.stuff.performance"
    _description = "Cargo Perform Cross Stuff"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    date = fields.Datetime(default=fields.Datetime.now)
    booking_order_id = fields.Many2one("cargo.booking.order", string="Booking Order")
    grounded_yard_location_id = fields.Many2one(
        "stock.location", string="Grounded Yard Location", readonly=True
    )
    grounded_filled_line_ids = fields.One2many(
        "cargo.grounded.filled.line", "performance_id", string="Grounded Filled Containers"
    )
    job_before_cross_stuff_id = fields.Many2one(
        "cargo.service.type", string="Job Before Cross Stuff"
    )
    total_weight = fields.Float()
    remaining_weight = fields.Float()
    amended_from_id = fields.Many2one(
        "cargo.cross.stuff.performance", string="Amended From", readonly=True
    )
    expense_line_ids = fields.One2many(
        "cargo.job.expense.line", "performance_id", string="Expenses"
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                booking = vals.get("booking_order_id")
                booking_name = (
                    self.env["cargo.booking.order"].browse(booking).name
                    if booking
                    else "CS"
                )
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cargo.cross.stuff.performance"
                ) or f"{booking_name}-CS-New"
        return super().create(vals_list)
