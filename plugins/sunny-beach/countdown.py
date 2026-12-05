"""
Countdown overlay for Sunny Beach: works out the text and draws it in the sky.

Plain Python + Pillow. The text is drawn with a built-in 3x5 pixel font so it
looks the same on every panel and needs no font files.
"""

from datetime import datetime, timedelta

FONT = {
    "A": ["010", "101", "111", "101", "101"], "B": ["110", "101", "110", "101", "110"],
    "C": ["011", "100", "100", "100", "011"], "D": ["110", "101", "101", "101", "110"],
    "E": ["111", "100", "110", "100", "111"], "F": ["111", "100", "110", "100", "100"],
    "G": ["011", "100", "101", "101", "011"], "H": ["101", "101", "111", "101", "101"],
    "I": ["111", "010", "010", "010", "111"], "J": ["001", "001", "001", "101", "010"],
    "K": ["101", "101", "110", "101", "101"], "L": ["100", "100", "100", "100", "111"],
    "M": ["10001", "11011", "10101", "10001", "10001"],
    "N": ["1001", "1101", "1011", "1001", "1001"],
    "O": ["010", "101", "101", "101", "010"], "P": ["110", "101", "110", "100", "100"],
    "Q": ["010", "101", "101", "110", "011"], "R": ["110", "101", "110", "101", "101"],
    "S": ["011", "100", "010", "001", "110"], "T": ["111", "010", "010", "010", "010"],
    "U": ["101", "101", "101", "101", "111"], "V": ["101", "101", "101", "101", "010"],
    "W": ["10001", "10001", "10101", "11011", "10001"],
    "X": ["101", "101", "010", "101", "101"], "Y": ["101", "101", "010", "010", "010"],
    "Z": ["111", "001", "010", "100", "111"],
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"], "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"], "7": ["111", "001", "010", "010", "010"],
    "8": ["111", "101", "111", "101", "111"], "9": ["111", "101", "111", "001", "111"],
    "!": ["1", "1", "1", "0", "1"], ".": ["0", "0", "0", "0", "1"],
    ":": ["0", "1", "0", "1", "0"], "'": ["1", "1", "0", "0", "0"],
    "-": ["000", "000", "111", "000", "000"], "?": ["111", "001", "010", "000", "010"],
    " ": ["00", "00", "00", "00", "00"],
}
OUTLINE = (10, 25, 60)


def text_width(s):
    s = [ch for ch in s.upper() if ch in FONT]
    return sum(len(FONT[ch][0]) + 1 for ch in s) - 1 if s else 0


def draw_text(img, s, x, y, color):
    """Draw s with a dark outline so it reads over sky, sun and clouds."""
    px = img.load()
    w, h = img.size
    glyph_px = []
    cx = x
    for ch in s.upper():
        g = FONT.get(ch)
        if not g:
            continue
        for gy, row in enumerate(g):
            for gx, bit in enumerate(row):
                if bit == "1":
                    glyph_px.append((cx + gx, y + gy))
        cx += len(g[0]) + 1
    for gx, gy in glyph_px:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                X, Y = gx + dx, gy + dy
                if 0 <= X < w and 0 <= Y < h:
                    px[X, Y] = OUTLINE
    for gx, gy in glyph_px:
        if 0 <= gx < w and 0 <= gy < h:
            px[gx, gy] = color


def parse_target(date_str, time_str="00:00"):
    """'2027-03-14' and '08:30' -> naive datetime, or None if unusable."""
    try:
        d = datetime.strptime(str(date_str).strip(), "%Y-%m-%d")
    except (TypeError, ValueError):
        return None
    try:
        hh, mm = (int(v) for v in str(time_str or "00:00").strip().split(":")[:2])
        d = d.replace(hour=hh % 24, minute=mm % 60)
    except (TypeError, ValueError):
        pass
    return d


def countdown_text(now, target, label, arrival_message, show_hours=True):
    """Return (label_part, count_part) for the overlay, or None to hide it.

    now and target are naive datetimes in the same (LEDMatrix) timezone.
    """
    if target is None:
        return None
    left = target - now
    secs = left.total_seconds()
    if secs <= 0:
        # the whole departure day (and the day after a late-night target)
        if now - target < timedelta(days=1) or now.date() == target.date():
            return (arrival_message, "")
        return None
    if secs >= 86400:
        # whole calendar days left, counted by date so it ticks at midnight
        days = (target.date() - now.date()).days
        if target.hour == 0 and target.minute == 0:
            days = max(1, days)
        return (label, "%d DAY%s" % (days, "" if days == 1 else "S"))
    if not show_hours:
        return (label, "1 DAY")
    hours, rem = divmod(int(secs), 3600)
    mins = rem // 60
    if hours:
        return (label, "%dH %02dM" % (hours, mins))
    return (label, "%d MIN" % max(1, mins))


def layout(label, count, width):
    """One line if it fits, otherwise label on top and count underneath."""
    label, count = label.upper().strip(), count.upper().strip()
    one = (label + " " + count).strip()
    if text_width(one) <= width - 4:
        return [one]
    lines = [l for l in (label, count) if l]
    # trim anything still too wide (very long labels on narrow panels)
    out = []
    for l in lines:
        while l and text_width(l) > width - 2:
            l = l[:-1]
        out.append(l)
    return out
