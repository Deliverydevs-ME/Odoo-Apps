# -*- coding: utf-8 -*-
from odoo import api, fields, models


class CargoVehicleRequest(models.Model):
    _name = "cargo.vehicle.request"
    _description = "Cargo Container or Vehicle Request"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    request_date = fields.Datetime(default=fields.Datetime.now)
    booking_order_id = fields.Many2one("cargo.booking.order", string="Booking Order")
    cargo_type = fields.Selection(
        [("containerised", "Containerised"), ("non_containerised", "Non Containerised")]
    )
    yard_location_id = fields.Many2one(
        "stock.location", string="Yard Location", required=True
    )
    line_ids = fields.One2many(
        "cargo.vehicle.request.line", "request_id", string="Request Lines"
    )
    state = fields.Selection(
        [("draft", "Draft"), ("submitted", "Submitted"), ("cancelled", "Cancelled")],
        default="draft",
        tracking=True,
    )
    amended_from_id = fields.Many2one(
        "cargo.vehicle.request", string="Amended From", readonly=True
    )
    cross_stuff_performance_id = fields.Many2one(
        "cargo.cross.stuff.job", string="Cross Stuff Performance", readonly=True
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cargo.vehicle.request"
                ) or "New"
        return super().create(vals_list)

    def action_submit(self):
        self.write({"state": "submitted"})

    def action_cancel(self):
        self.write({"state": "cancelled"})
