"""
notif_utils.py — helper to create dashboard notifications.

Anywhere in the backend you can call `push_notification(...)` to surface an
alert in the header bell. Deduplication prevents identical alerts (e.g. the
same device offline) from spamming the list — they're collapsed by
`dedupe_key` while still unread.
"""
from database import db, Notification


def push_notification(category, source, title, message,
                      submeter_id=None, dedupe_key=None):
    """Create a notification row, unless an unread one with the same
    dedupe_key already exists (in which case we just refresh its timestamp).

    category : 'error' | 'warning' | 'info'
    source   : 'system' | 'esp' | 'reading' | 'device'
    Returns the Notification instance (new or existing), or None on failure.
    """
    try:
        if dedupe_key:
            existing = (Notification.query
                        .filter_by(dedupe_key=dedupe_key, is_read=False)
                        .order_by(Notification.created_at.desc())
                        .first())
            if existing:
                # Bump the message/timestamp so "X minutes ago" stays fresh
                from datetime import datetime
                existing.message    = message
                existing.created_at = datetime.utcnow()
                db.session.commit()
                return existing

        n = Notification(
            category=category, source=source,
            title=title, message=message,
            submeter_id=submeter_id, dedupe_key=dedupe_key,
            is_read=False,
        )
        db.session.add(n)
        db.session.commit()
        return n
    except Exception as e:
        db.session.rollback()
        print(f'[notif] push failed: {e}')
        return None


def resolve_notifications(dedupe_key):
    """Mark all unread notifications with this dedupe_key as read — used when
    a previously-failing condition recovers (e.g. device comes back online).
    """
    try:
        rows = Notification.query.filter_by(dedupe_key=dedupe_key, is_read=False).all()
        for r in rows:
            r.is_read = True
        if rows:
            db.session.commit()
        return len(rows)
    except Exception as e:
        db.session.rollback()
        print(f'[notif] resolve failed: {e}')
        return 0
