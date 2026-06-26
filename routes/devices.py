"""
routes/devices.py — ESP32 device and submeter management.
"""

from flask import Blueprint, request, jsonify
from database import db, ESP32Device, Submeter
from auth_utils import login_required, admin_required

devices_bp = Blueprint('devices', __name__)


# ── GET /api/devices/ ─────────────────────────────────────────────
@devices_bp.route('/', methods=['GET'])
@login_required
def list_devices(current_user):
    devices = ESP32Device.query.all()
    return jsonify([d.to_dict() for d in devices]), 200


# ── POST /api/devices/ ────────────────────────────────────────────
@devices_bp.route('/', methods=['POST'])
@admin_required
def create_device(current_user):
    data = request.get_json() or {}
    if not data.get('device_code'):
        return jsonify({'error': 'device_code is required'}), 400

    if ESP32Device.query.filter_by(device_code=data['device_code']).first():
        return jsonify({'error': 'device_code already exists'}), 409

    device = ESP32Device(
        device_code = data['device_code'],
        location    = data.get('location', ''),
        ip_address  = data.get('ip_address', ''),
        status      = data.get('status', 'active'),
    )
    db.session.add(device)
    db.session.commit()
    return jsonify(device.to_dict()), 201


# ── GET /api/devices/<id> ─────────────────────────────────────────
@devices_bp.route('/<int:device_id>', methods=['GET'])
@login_required
def get_device(device_id, current_user):
    device = ESP32Device.query.get_or_404(device_id)
    data = device.to_dict()
    data['submeters'] = [s.to_dict() for s in device.submeters]
    return jsonify(data), 200


# ── PUT /api/devices/<id> ─────────────────────────────────────────
@devices_bp.route('/<int:device_id>', methods=['PUT'])
@admin_required
def update_device(device_id, current_user):
    device = ESP32Device.query.get_or_404(device_id)
    data   = request.get_json() or {}

    device.location   = data.get('location',   device.location)
    device.ip_address = data.get('ip_address', device.ip_address)
    device.status     = data.get('status',     device.status)
    db.session.commit()
    return jsonify(device.to_dict()), 200


# ── DELETE /api/devices/<id> ──────────────────────────────────────
@devices_bp.route('/<int:device_id>', methods=['DELETE'])
@admin_required
def delete_device(device_id, current_user):
    device = ESP32Device.query.get_or_404(device_id)
    db.session.delete(device)
    db.session.commit()
    return jsonify({'message': 'Device deleted'}), 200


# ─────────────────────────────────────────────────────────────────
#  Submeters
# ─────────────────────────────────────────────────────────────────

# ── GET /api/devices/submeters/ ───────────────────────────────────
@devices_bp.route('/submeters/', methods=['GET'])
@login_required
def list_submeters(current_user):
    submeters = Submeter.query.all()
    return jsonify([s.to_dict() for s in submeters]), 200


# ── POST /api/devices/submeters/ ──────────────────────────────────
@devices_bp.route('/submeters/', methods=['POST'])
@admin_required
def create_submeter(current_user):
    """Create a new submeter (admin only).

    Body fields (all optional except submeter_code):
      submeter_code  required, unique
      location       free-text label for the new ESP32 device
      baseline       starting meter reading in m³
      device_id      attach to existing device; otherwise auto-create one
      type           single char; auto-assigned to next free letter if omitted
    """
    data = request.get_json() or {}
    if not data.get('submeter_code'):
        return jsonify({'error': 'submeter_code is required'}), 400
    if Submeter.query.filter_by(submeter_code=data['submeter_code']).first():
        return jsonify({'error': 'submeter_code already exists'}), 409

    # Auto-assign a single-char `type` (A, B, C, …) if the caller didn't pick one.
    used_types = {s.type for s in Submeter.query.with_entities(Submeter.type).all() if s.type}
    sub_type = data.get('type')
    if not sub_type:
        for ch in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            if ch not in used_types:
                sub_type = ch
                break
        else:
            sub_type = 'X'  # fallback if 26 already used

    # If no device_id, auto-create a dedicated ESP32 device. This lets the
    # sidebar's "Add Submeter" button create the full stack in one call.
    device_id = data.get('device_id')
    if not device_id:
        loc = data.get('location') or f"Water Meter {sub_type}"
        # Auto-generate a unique device_code from the location/submeter_code
        base_code = (data.get('submeter_code') or f'ESP32-CAM-{sub_type}').upper()
        device_code = base_code
        n = 2
        while ESP32Device.query.filter_by(device_code=device_code).first():
            device_code = f'{base_code}-{n}'
            n += 1
        new_device = ESP32Device(device_code=device_code, location=loc,
                                 ip_address='', status='active')
        db.session.add(new_device)
        db.session.flush()
        device_id = new_device.id

    baseline = data.get('baseline')
    try:
        baseline_val = float(baseline) if baseline is not None else 0
    except (TypeError, ValueError):
        baseline_val = 0

    sub = Submeter(
        submeter_code = data['submeter_code'],
        device_id     = device_id,
        type          = sub_type,
        baseline      = baseline_val,
    )
    db.session.add(sub)
    db.session.commit()
    return jsonify(sub.to_dict()), 201


# ── GET /api/devices/submeters/<id> ──────────────────────────────
@devices_bp.route('/submeters/<int:sub_id>', methods=['GET'])
@login_required
def get_submeter(sub_id, current_user):
    sub = Submeter.query.get_or_404(sub_id)
    return jsonify(sub.to_dict()), 200


# ── PUT /api/devices/submeters/<id> ──────────────────────────────
@devices_bp.route('/submeters/<int:sub_id>', methods=['PUT'])
@admin_required
def update_submeter(sub_id, current_user):
    """Edit a submeter (admin only).

    Editable fields (all optional):
      submeter_code  rename the submeter (must stay unique)
      location       update the paired ESP32 device's location label
      baseline       change the starting baseline (m³)
      type           single-char key
      device_id      re-pair to a different device
    """
    sub  = Submeter.query.get_or_404(sub_id)
    data = request.get_json() or {}

    # Rename — enforce uniqueness
    new_code = data.get('submeter_code')
    if new_code is not None:
        new_code = str(new_code).strip()
        if not new_code:
            return jsonify({'error': 'submeter_code cannot be empty'}), 400
        clash = Submeter.query.filter(
            Submeter.submeter_code == new_code, Submeter.id != sub_id).first()
        if clash:
            return jsonify({'error': 'submeter_code already exists'}), 409
        sub.submeter_code = new_code

    # Baseline
    if 'baseline' in data and data['baseline'] is not None:
        try:
            sub.baseline = float(data['baseline'])
        except (TypeError, ValueError):
            return jsonify({'error': 'baseline must be a number'}), 400

    # Re-pair / type
    sub.device_id = data.get('device_id', sub.device_id)
    sub.type      = data.get('type',      sub.type)

    # Location lives on the paired ESP32 device
    if 'location' in data and sub.device_id:
        dev = ESP32Device.query.get(sub.device_id)
        if dev:
            dev.location = str(data['location']).strip()

    db.session.commit()
    return jsonify(sub.to_dict()), 200


# ── DELETE /api/devices/submeters/<id> ───────────────────────────
@devices_bp.route('/submeters/<int:sub_id>', methods=['DELETE'])
@admin_required
def delete_submeter(sub_id, current_user):
    """Remove a submeter (admin only). The paired device row is left intact
    so historical readings remain attributable."""
    sub = Submeter.query.get_or_404(sub_id)
    db.session.delete(sub)
    db.session.commit()
    return jsonify({'ok': True, 'deleted': sub_id}), 200
