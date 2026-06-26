"""
routes/notifications.py — notification feed for the dashboard header bell.

Endpoints (all require a logged-in user; mutations require admin):
  GET  /api/notifications            → recent notifications + unread count
  GET  /api/notifications/all        → full history (admin)
  POST /api/notifications/<id>/read  → mark one read (admin)
  POST /api/notifications/read-all   → mark all read (admin)
  POST /api/notifications/test       → create a sample notification (admin)

The frontend polls GET /api/notifications every ~20 s so new alerts appear
without a page refresh.
"""
from flask import Blueprint, jsonify, request
from database import db, Notification
from auth_utils import login_required, admin_required

notifications_bp = Blueprint('notifications', __name__)


@notifications_bp.route('', methods=['GET'])
@notifications_bp.route('/', methods=['GET'])
@login_required
def list_recent(current_user):
    """Most recent 20 notifications + the current unread count.

    Role-aware: administrators see everything; regular users only see
    operational alerts (water-usage / reading issues), NOT admin tasks like
    access requests or device-management notices.

    Each poll also runs a cheap device-offline sweep so 'device offline'
    alerts appear automatically without a separate cron job.
    """
    is_admin = bool(getattr(current_user, 'is_admin', False))
    if is_admin:
        _sweep_device_offline()   # only admins trigger/clear device alerts

    limit = request.args.get('limit', type=int, default=20)
    limit = max(1, min(limit, 50))

    q = Notification.query
    if not is_admin:
        # Regular users only see informational/usage alerts they can act on.
        # Hide admin-oriented categories/sources.
        q = q.filter(Notification.source.in_(['reading', 'esp']))

    rows   = q.order_by(Notification.created_at.desc()).limit(limit).all()

    unread_q = Notification.query.filter_by(is_read=False)
    if not is_admin:
        unread_q = unread_q.filter(Notification.source.in_(['reading', 'esp']))
    unread = unread_q.count()

    return jsonify({
        'notifications': [n.to_dict() for n in rows],
        'unread': unread,
    })


def _sweep_device_offline():
    """Create/resolve 'device offline' notifications based on last capture.

    A submeter that paired with a device but hasn't produced a reading in
    over 10 hours (longer than the 8-hour capture cycle + grace) is flagged
    offline. When it reports again the success hook in esp32_capture clears
    the alert.
    """
    try:
        from datetime import datetime, timedelta
        from database import Submeter, MeterReading
        from notif_utils import push_notification, resolve_notifications
        OFFLINE_AFTER_HOURS = 10
        cutoff = datetime.utcnow() - timedelta(hours=OFFLINE_AFTER_HOURS)
        subs = Submeter.query.all()
        for sub in subs:
            # Only consider submeters that have a paired device.
            if not sub.device_id:
                continue
            last = (MeterReading.query
                    .filter_by(submeter_id=sub.id)
                    .order_by(MeterReading.reading_time.desc())
                    .first())
            label = sub.submeter_code or f'Submeter {sub.id}'
            key = f'device:{sub.id}:offline'
            if last is None:
                # Paired but never reported — only warn if the device has
                # existed long enough that we'd expect a reading.
                continue
            if last.reading_time < cutoff:
                push_notification(
                    category='error', source='device',
                    title='Device offline',
                    message=(f'{label} has not sent a reading in over '
                             f'{OFFLINE_AFTER_HOURS} hours. Check power and Wi-Fi.'),
                    submeter_id=sub.id,
                    dedupe_key=key,
                )
            else:
                resolve_notifications(key)
    except Exception as e:
        print(f'[notif] offline sweep failed: {e}')


@notifications_bp.route('/all', methods=['GET'])
@admin_required
def list_all(current_user):
    """Full notification history (most recent first), capped at 200."""
    rows = (Notification.query
            .order_by(Notification.created_at.desc())
            .limit(200).all())
    return jsonify({'notifications': [n.to_dict() for n in rows]})


@notifications_bp.route('/<int:notif_id>/read', methods=['POST'])
@admin_required
def mark_read(current_user, notif_id):
    n = Notification.query.get(notif_id)
    if not n:
        return jsonify({'error': 'Not found'}), 404
    n.is_read = True
    db.session.commit()
    return jsonify({'ok': True})


@notifications_bp.route('/read-all', methods=['POST'])
@admin_required
def mark_all_read(current_user):
    rows = Notification.query.filter_by(is_read=False).all()
    for r in rows:
        r.is_read = True
    db.session.commit()
    return jsonify({'ok': True, 'cleared': len(rows)})


@notifications_bp.route('/clear-all', methods=['POST'])
@admin_required
def clear_all(current_user):
    """Permanently delete ALL notifications — used to clear out old test/
    false-alarm alerts accumulated during setup. Admin only."""
    count = Notification.query.delete()
    db.session.commit()
    return jsonify({'ok': True, 'deleted': count})


@notifications_bp.route('/test', methods=['POST'])
@admin_required
def create_test(current_user):
    """Create a sample notification so admins can verify the feed works."""
    from notif_utils import push_notification
    data = request.get_json(silent=True) or {}
    n = push_notification(
        category=data.get('category', 'info'),
        source=data.get('source', 'system'),
        title=data.get('title', 'Test notification'),
        message=data.get('message', 'This is a test notification from the admin panel.'),
    )
    return jsonify({'ok': bool(n), 'notification': n.to_dict() if n else None})
