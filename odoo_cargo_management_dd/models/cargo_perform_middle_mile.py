# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError


class CargoPerformMiddleMile(models.Model):
    """Rail train formation / loading / departure / arrival tracking.

    First-pass port of the source's 571-line controller: the field
    structure and the four stage checkpoints (formation/loading/departure/
    arrival) are faithfully carried over; the full validation rules the
    source enforces per stage are a follow-up refinement, not yet ported
    here.
    """

    _name = "cargo.perform.middle.mile"
    _description = "Cargo Perform Middle Mile (Rail Train)"
    _inherit = ["mail.thread"]
    _order = "rail_number"

    name = fields.Char(compute="_compute_name", store=True)
    rail_number = fields.Char(required=True)
    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda s: s.env.company
    )
    movement_type = fields.Selection([("up", "Up"), ("down", "Down")], required=True)
    status = fields.Selection(
        [
            ("train_formed", "Train Formed"),
            ("loaded", "Loaded"),
            ("departed", "Departed"),
            ("arrived", "Arrived"),
        ],
        default="train_formed",
    )

    # Formation
    departure_location_id = fields.Many2one("stock.location", string="Departure Location")
    expected_departure_time = fields.Datetime(string="Expected Departure (EDA)")
    arrival_location_id = fields.Many2one("stock.location", string="Arrival Location")
    expected_arrival_time = fields.Datetime(string="Expected Arrival (ETA)")
    formation_finished = fields.Boolean(string="Formation Finished", readonly=True)
    wagon_line_ids = fields.One2many(
        "cargo.middle.mile.wagon.line", "train_id", string="Wagons"
    )

    # Loading
    loading_time = fields.Datetime()
    loading_end_time = fields.Datetime()
    loading_finished = fields.Boolean(string="Loading Finished", readonly=True)
    loading_line_ids = fields.One2many(
        "cargo.middle.mile.loading.line",
        "train_id",
        string="Middle Mile (Loading)",
    )

    # Departure
    loco_number = fields.Char()
    break_number = fields.Char()
    departure_time = fields.Datetime()
    departure_finished = fields.Boolean(string="Departure Finished", readonly=True)
    in_loading_line_ids = fields.One2many(
        "cargo.middle.mile.loading.line",
        "train_in_loading_id",
        string="Middle Mile (Departure)",
    )

    # Arrival
    actual_arrival_datetime = fields.Datetime()
    arrival_finished = fields.Boolean(string="Arrival Finished", readonly=True)
    offloading_start_time = fields.Datetime()
    offloading_end_time = fields.Datetime()
    arrival_line_ids = fields.One2many(
        "cargo.middle.mile.arrival.line", "train_id", string="Middle Mile (Arrival/Copy)"
    )

    expense_line_ids = fields.One2many(
        "cargo.job.expense.line", "train_id", string="Expenses"
    )

    _sql_constraints = [
        (
            "rail_movement_uniq",
            "unique(rail_number, movement_type)",
            "A train with this rail number and movement direction already exists.",
        ),
    ]

    @api.depends("rail_number", "movement_type")
    def _compute_name(self):
        for rec in self:
            rec.name = (
                f"{rec.rail_number}-{rec.movement_type}" if rec.rail_number else "New"
            )

    def action_fetch_wagons_from_train(self):
        """Populate wagon_line_ids from the wagons currently assigned to this train."""
        for rec in self:
            wagons = self.env["cargo.wagon"].search([("train_id", "=", rec.id)])
            existing = rec.wagon_line_ids.wagon_id
            for wagon in wagons - existing:
                self.env["cargo.middle.mile.wagon.line"].create(
                    {
                        "train_id": rec.id,
                        "wagon_id": wagon.id,
                        "wagon_type_id": wagon.wagon_type_id.id,
                        "status": wagon.status,
                    }
                )

    def action_cancel_formation(self):
        self.write({"formation_finished": False})

    def action_cancel_loading(self):
        self.write({"loading_finished": False, "status": "train_formed"})

    def action_cancel_departure(self):
        self.write({"departure_finished": False, "status": "loaded"})

    def action_depart_all(self):
        for rec in self:
            if not rec.loading_line_ids.filtered("loaded"):
                raise UserError(
                    "Cannot depart %s: no wagons have been loaded yet." % rec.name
                )
            rec.loading_line_ids.write({"departed": True})
            rec.write({"departure_finished": True, "status": "departed"})
