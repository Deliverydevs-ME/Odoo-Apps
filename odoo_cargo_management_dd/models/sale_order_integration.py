# -*- coding: utf-8 -*-
from odoo import fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    cargo_booking_order_id = fields.Many2one(
        "cargo.booking.order", string="Cargo Booking Order", copy=False
    )

    def unlink(self):
        if not self.env.context.get("cargo_booking_cancel"):
            for order in self:
                booking = order.cargo_booking_order_id
                if booking and booking.state == "confirmed":
                    raise UserError(
                        "Cannot delete Sales Order until the connected Cargo "
                        "Booking Order %s is submitted." % booking.name
                    )
        return super().unlink()


class AccountMove(models.Model):
    _inherit = "account.move"

    cargo_freight_order_id = fields.Many2one(
        "cargo.freight.order", string="Cargo Freight Order", readonly=True
    )
    cargo_booking_order_id = fields.Many2one(
        "cargo.booking.order", string="Cargo Booking Order", readonly=True
    )
    cargo_road_job_id = fields.Many2one(
        "cargo.road.job", string="Cargo Road Job", readonly=True
    )
    cargo_yard_job_id = fields.Many2one(
        "cargo.yard.job", string="Cargo Yard Job", readonly=True
    )
    cargo_cross_stuff_performance_id = fields.Many2one(
        "cargo.cross.stuff.performance", string="Cargo Cross Stuff Performance", readonly=True
    )
    cargo_train_id = fields.Many2one(
        "cargo.perform.middle.mile", string="Cargo Train", readonly=True
    )
