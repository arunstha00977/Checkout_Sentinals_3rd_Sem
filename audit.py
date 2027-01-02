"""Audit log: a permanent record of every change an admin makes.

If an admin account is misused (stolen password, a rogue employee), the audit log shows
who did what and when. The admin's username is copied into each row, so the record
stays readable even after that admin account is deleted.
"""
from flask import g, request

from db import execute

ACTIONS = (
    "product_create", "product_update", "product_delete",
    "category_create", "category_update", "category_delete",
    "sale_create", "sale_update", "sale_delete",
    "coupon_create", "coupon_update", "coupon_delete",
    "alert_create", "alert_update", "alert_delete",
    "order_status",
    "user_update", "user_delete",
    "message_status", "message_delete",
)

# The kinds of thing an action can change (the target_type column)
TARGET_TYPES = ("product", "category", "sale", "coupon", "alert", "order", "user", "message")


def record_admin_action(action, target_type, target_id=None, details=""):
    """Save one admin action. Call it right after the change has been saved."""
    if action not in ACTIONS:
        raise ValueError(f"Unknown audit action: {action}")
    execute(
        """INSERT INTO admin_audit_log
               (admin_id, admin_username, action, target_type, target_id, details, ip_address)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (g.user["id"], g.user["username"], action, target_type, target_id,
         details[:255], request.remote_addr),
    )
