"""
Drawing for Game Day: our own fallback scoreboard, the shrunk score bar, the
stats ticker, and the shrink / grow transition between them.

Everything is laid out at a 32px-tall design scale and multiplied up for
taller panels, except the full-screen ChuckBuilds card, which is drawn at the
panel's real size by their own code.
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

import pixfont

ROLE_COLORS = {"fav": (255, 150, 40), "opp": (140, 170, 255), "name": (245, 245, 245),
               "num": (255, 220, 60), "lbl": (150, 150, 165),
               "win": (80, 230, 110), "loss": (255, 90, 80), "tie": (170, 170, 180)}
DIM = (120, 120, 130)


def hex_color(h, default):
    try:
        h = str(h).lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except (TypeError, ValueError):
        return default


class LogoCache:
    """Team logos from ChuckBuilds' game data or LEDMatrix's bundled assets."""

    def __init__(self, project_root):
        self.root = Path(project_root)
        self.cache = {}

    def get(self, game, side, size):
        abbr = game.get(side + "_abbr", "")
        key = (game.get("league"), abbr, size)
        if key in self.cache:
            return self.cache[key]
        img = None
        paths = []
        if game.get(side + "_logo_path"):
            paths.append(Path(str(game[side + "_logo_path"])))
        paths.append(self.root / "assets" / "sports" / ("%s_logos" % game.get("league", "nba")) / ("%s.png" % abbr))
        for p in paths:
            try:
                if not p.is_absolute():
                    p = self.root / p
                if p.exists():
                    im = Image.open(p).convert("RGBA")
                    bbox = im.getbbox()
                    if bbox:
                        im = im.crop(bbox)
                    im.thumbnail((size, size), Image.LANCZOS)
                    img = im
                    break
            except Exception:
                continue
        self.cache[key] = img
        return img


def paste_logo(canvas, logo, x, y, box):
    if logo is None:
        return
    ox = x + (box - logo.width) // 2
    oy = y + (box - logo.height) // 2
    canvas.paste(logo, (ox, oy), logo)


def status_line(game):
    """Short status for the bar: 'Q3 4:12', 'TOP 7', '2ND & 7'."""
    s = str(game.get("status_text") or "").upper()
    s = s.replace("1ST QUARTER", "Q1").replace("2ND QUARTER", "Q2").replace("3RD QUARTER", "Q3")
    s = s.replace("4TH QUARTER", "Q4").replace(" - ", " ").replace("END OF ", "END ")
    s = s.replace("BOTTOM ", "BOT ").replace("MIDDLE ", "MID ")
    return " ".join(s.split())[:12]


class GameDayRenderer:

    def __init__(self, width, height, project_root):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.logos = LogoCache(project_root)
        self.side_bar = self.dw >= 100           # wide panels: bar on the left
        self.bar_w = 40 if self.side_bar else self.dw
        self.bar_h = self.dh if self.side_bar else 12
        self._strip_key = None
        self._strip = None

    # ------------------------------------------------------------ helpers
    def _up(self, img):
        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img

    def ticker_rect(self):
        if self.side_bar:
            return (self.bar_w + 1, 0, self.dw, self.dh)
        return (0, self.bar_h + 1, self.dw, self.dh)

    # ------------------------------------------------------- full screen
    def fallback_card(self, game):
        """Our own full-screen scoreboard (used if ChuckBuilds' isn't there)."""
        img = Image.new("RGB", (self.dw, self.dh))
        box = min(self.dh - 2, self.dw // 4)
        for side, x in (("away", 1), ("home", self.dw - box - 1)):
            paste_logo(img, self.logos.get(game, side, box), x, (self.dh - box) // 2, box)
        a, h = str(game.get("away_score", "")), str(game.get("home_score", ""))
        scale = 2 if self.dh >= 20 else 1
        txt = "%s-%s" % (a, h)
        tw = pixfont.width(txt, scale)
        pixfont.draw(img, txt, (self.dw - tw) // 2, self.dh // 2 - 5 * scale // 2 - 2, (255, 255, 255), scale)
        st = status_line(game)
        pixfont.draw(img, st, (self.dw - pixfont.width(st)) // 2, self.dh - 7, (255, 220, 60))
        dd = str(game.get("down_distance_text") or "").upper()
        if dd:
            pixfont.draw(img, dd[:10], (self.dw - pixfont.width(dd[:10])) // 2, 1, (180, 180, 190))
        return self._up(img)

    # ------------------------------------------------------- compact bar
    def bar(self, game, favs):
        img = Image.new("RGB", (self.bar_w, self.bar_h))
        rows = (("away",), ("home",))
        if self.side_bar:
            for i, (side,) in enumerate(rows):
                y = i * 13
                paste_logo(img, self.logos.get(game, side, 12), 0, y, 12)
                score = str(game.get(side + "_score", ""))
                col = (255, 255, 255)
                pixfont.draw(img, score, 14, y + 1, col, 2)
            st = status_line(game)
            pixfont.draw(img, st, max(0, (self.bar_w - pixfont.width(st)) // 2), 27, (255, 220, 60))
        else:
            # one row: logo score - score logo   status
            st = status_line(game)
            x = 0
            logo = 11 if self.bar_w >= 80 else 9
            for side in ("away", "home"):
                paste_logo(img, self.logos.get(game, side, logo), x, (self.bar_h - logo) // 2, logo)
                x += logo + 1
                s = str(game.get(side + "_score", ""))
                pixfont.draw(img, s, x, 3, (255, 255, 255))
                x += pixfont.width(s) + 2
            room = self.bar_w - x - 1
            while st and pixfont.width(st) > room:
                st = st[:-1].rstrip()
            pixfont.draw(img, st, self.bar_w - pixfont.width(st) - 1, 3, (255, 220, 60))
        return img

    # ------------------------------------------------------------ ticker
    def _build_strip(self, items, scale):
        gap = 6 * scale
        pieces = []
        for it in items:
            for text, role in it:
                pieces.append((str(text), ROLE_COLORS.get(role, (255, 255, 255))))
            pieces.append(("|", None))
        total = 0
        for text, col in pieces:
            total += (gap if col is None else pixfont.width(text, scale) + 3 * scale)
        strip = Image.new("RGB", (max(1, total), 5 * scale))
        x = 0
        for text, col in pieces:
            if col is None:
                pixfont.draw(strip, "|", x + gap // 2 - scale, 0, (70, 70, 80), scale)
                x += gap
            else:
                x = pixfont.draw(strip, text, x, 0, col, scale) + 2 * scale
        return strip

    def ticker_strip(self, items, scale):
        key = (repr(items), scale)
        if key != self._strip_key:
            self._strip_key = key
            self._strip = self._build_strip(items or [[("STATS LOADING", "lbl")]], scale)
        return self._strip

    def ticker(self, items, offset_px):
        x0, y0, x1, y1 = self.ticker_rect()
        tw, th = x1 - x0, y1 - y0
        scale = 2 if th >= 13 else 1
        strip = self.ticker_strip(items, scale)
        img = Image.new("RGB", (tw, th))
        period = strip.width + tw
        off = int(offset_px) % period
        img.paste(strip, (tw - off, (th - strip.height) // 2))
        return img, strip.width + tw

    # ----------------------------------------------------------- compose
    def stats_frame(self, game, items, favs, offset_px):
        img = Image.new("RGB", (self.dw, self.dh))
        img.paste(self.bar(game, favs), (0, 0))
        x0, y0, x1, y1 = self.ticker_rect()
        tick, period = self.ticker(items, offset_px)
        img.paste(tick, (x0, y0))
        d = ImageDraw.Draw(img)
        if self.side_bar:
            d.line((self.bar_w, 0, self.bar_w, self.dh - 1), fill=(45, 45, 60))
        else:
            d.line((0, self.bar_h, self.dw - 1, self.bar_h), fill=(45, 45, 60))
        return self._up(img), period

    def transition(self, full_img, stats_img, q):
        """q=0 full screen card, q=1 stats layout: the card shrinks into the bar."""
        q = max(0.0, min(1.0, q))
        e = q * q * (3 - 2 * q)
        out = Image.new("RGB", (self.w, self.h))
        bw, bh = self.bar_w * self.k, self.bar_h * self.k
        tw = int(round(self.w + (bw - self.w) * e))
        th = int(round(self.h + (bh - self.h) * e))
        if e > 0.05:
            out = Image.blend(out, stats_img, e)       # stats fade in behind
        small = full_img.resize((max(1, tw), max(1, th)), Image.LANCZOS if e < 0.98 else Image.NEAREST)
        if e < 0.98:
            out.paste(small, (0, 0))
        else:
            out = stats_img
        return out
