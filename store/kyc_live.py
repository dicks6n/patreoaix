"""Live face check for manual KYC (store/templates/store/kyc_submit.html).

The phone tracks the face with MediaPipe Face Landmarker and only moves on when the person really does
each step (centre → turn left / turn right / blink / smile in a random order → look straight). It sends
the straight selfie, the photos taken while the head was turned, and a log of what it measured.

Here the server re-checks that log and that the three photos are really different pictures (a single
photo sent three times, or a printed picture held up, fails). Staff see the photos and the log in the
review queue. This is not a replacement for a certified provider (Didit, store/kyc_auto.py): when that
is switched on, its own liveness check is used.
"""
import json

REQUIRED_STEPS = {'center', 'left', 'right', 'blink', 'smile', 'final'}
MIN_SECONDS, MAX_SECONDS = 8, 15 * 60


def _thumb(f):
    from PIL import Image, ImageOps
    f.seek(0)
    img = ImageOps.exif_transpose(Image.open(f)).convert('L').resize((48, 48))
    f.seek(0)
    return list(img.getdata())


def _diff(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def check(post, files):
    """(problem message or None, liveness record to store)."""
    try:
        log = json.loads(post.get('liveness') or '{}')
    except ValueError:
        log = {}
    steps = {s.get('k'): s for s in (log.get('steps') or []) if isinstance(s, dict)}
    if not REQUIRED_STEPS.issubset(steps):
        return 'Finish the live face check: follow every step on the camera screen.', {}
    try:
        secs = (float(log.get('finished')) - float(log.get('started'))) / 1000
    except (TypeError, ValueError):
        secs = 0
    if not MIN_SECONDS <= secs <= MAX_SECONDS:
        return 'The live face check did not run properly. Please do it again, slowly.', {}
    try:
        left_r, right_r = float(steps['left'].get('r')), float(steps['right'].get('r'))
        blink, smile = float(steps['blink'].get('peak')), float(steps['smile'].get('peak'))
    except (TypeError, ValueError):
        return 'The live face check did not run properly. Please do it again.', {}
    if not (left_r > 0.6 and right_r < 0.4 and blink > 0.45 and smile > 0.45):
        return 'We could not confirm the head turns, blink and smile. Please do the live check again.', {}

    front, left, right = files.get('selfie_image'), files.get('selfie_left'), files.get('selfie_right')
    if not (front and left and right):
        return 'The live face check photos are missing. Please do the check again.', {}
    try:
        tf, tl, tr = _thumb(front), _thumb(left), _thumb(right)
    except Exception:
        return 'The live face check photos could not be read. Please do the check again.', {}
    d_fl, d_fr, d_lr = _diff(tf, tl), _diff(tf, tr), _diff(tl, tr)
    if min(d_fl, d_fr, d_lr) < 2.0:
        return 'The live face check photos are identical. Turn your head when asked and try again.', {}

    record = {
        'v': 1, 'seconds': round(secs, 1), 'order': log.get('order'),
        'left_r': round(left_r, 3), 'right_r': round(right_r, 3), 'blink': round(blink, 2), 'smile': round(smile, 2),
        'frames_checked': log.get('frames'), 'resets': log.get('resets', 0),
        'doc': log.get('doc') or {}, 'photo_diff': [round(d_fl, 1), round(d_fr, 1), round(d_lr, 1)],
        'ua': (post.get('ua') or '')[:200],
    }
    return None, record
