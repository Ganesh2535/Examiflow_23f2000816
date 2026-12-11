"""Helpers and constants shared by all models."""

ACTIVE = ("Booked", "Completed")  # booking statuses that occupy a seat


def iso(v):
    return v.isoformat() if v else None
