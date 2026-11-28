"""Vats Style Switch: 25 style looks.

Each style has three parts:
  grade(a)            -> colour treatment on the video frame (float32 HxWx3, 0..255)
  deco(W, H, rng)     -> static RGBA layer: border, frame, background elements (kept to the edges)
  anim(W, H, t, ctx)  -> moving RGBA layer at time t (seconds since the style started)
The title (optional) is drawn by the style's title() function.
Elements stay on the edges and top/bottom bands so the person's face stays clear.
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fonts')

def font(name, size, wght=None):
    f = ImageFont.truetype(os.path.join(FD, name), max(8, int(size)))
    if wght is not None:
        try: f.set_variation_by_axes([min(32, max(14, size / 3)), wght])
        except Exception:
            try: f.set_variation_by_axes([wght])
            except Exception: pass
    return f

INTER = lambda s, w=800: font('Inter.ttf', s, w)
ANTON = lambda s: font('Anton-Regular.ttf', s)
ARCHIVO = lambda s: font('ArchivoBlack-Regular.ttf', s)
SERIF = lambda s: font('PlayfairDisplay.ttf', s, 800)
MONO = lambda s: font('SpaceMono-Bold.ttf', s)
MARKER = lambda s: font('PermanentMarker-Regular.ttf', s)

def ease(x): x = min(1.0, max(0.0, x)); return 1 - (1 - x) ** 3
def eob(x):
    x = min(1.0, max(0.0, x)); c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

# ---------------------------------------------------------------- grade helpers
def lum(a): return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114
def sat(a, s): l = lum(a)[..., None]; return l + (a - l) * s
def contrast(a, c, mid=128.0): return (a - mid) * c + mid
def tint(a, col, amt): return a * (1 - amt) + np.array(col, np.float32) * amt
def split(a, shad, high, amt=0.35):
    """Split-tone: shadows pulled to one colour, highlights to another."""
    l = (lum(a) / 255.0)[..., None]
    t = np.array(shad, np.float32) * (1 - l) + np.array(high, np.float32) * l
    return a * (1 - amt) + t * amt
def duotone(a, dark, light, amt=1.0):
    l = (lum(a) / 255.0)[..., None]
    d = np.array(dark, np.float32) * (1 - l) + np.array(light, np.float32) * l
    return a * (1 - amt) + d * amt
def mono(a): l = lum(a)[..., None]; return np.repeat(l, 3, axis=2)
def posterize(a, n): s = 255.0 / (n - 1); return np.round(a / s) * s
def lift(a, b): return a * (1 - b / 255.0) + b
def edges(a, k=1.0):
    l = lum(a); gx = np.zeros_like(l); gy = np.zeros_like(l)
    gx[:, 1:-1] = l[:, 2:] - l[:, :-2]; gy[1:-1] = l[2:] - l[:-2]
    return np.clip(np.sqrt(gx * gx + gy * gy) * k, 0, 255)

# ---------------------------------------------------------------- drawing helpers
def layer(W, H): im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); return im, ImageDraw.Draw(im)

def edge_fade_mask(W, H, inner=0.62):
    """255 at the edges, 0 in the middle: elements live around the person."""
    m = Image.new('L', (W, H), 255); d = ImageDraw.Draw(m)
    d.ellipse([W * (1 - inner) / 2 - W * 0.12, H * 0.2, W * (1 + inner) / 2 + W * 0.12, H * 0.86], fill=0)
    return m.filter(ImageFilter.GaussianBlur(W * 0.08))

def keep_edges(lay, W, H, inner=0.62):
    a = np.asarray(lay.split()[3], np.float32) * np.asarray(edge_fade_mask(W, H, inner), np.float32) / 255.0
    lay.putalpha(Image.fromarray(a.astype(np.uint8))); return lay

def star(d, x, y, s, fill):
    d.polygon([(x, y - s), (x + s * .22, y - s * .22), (x + s, y), (x + s * .22, y + s * .22), (x, y + s), (x - s * .22, y + s * .22), (x - s, y), (x - s * .22, y - s * .22)], fill=fill)

def flower(d, x, y, s, petal, centre=(250, 205, 60, 255), n=5):
    for k in range(n):
        a0 = k * math.pi * 2 / n; px, py = x + s * math.cos(a0), y + s * math.sin(a0)
        d.ellipse([px - s * .62, py - s * .62, px + s * .62, py + s * .62], fill=petal)
    d.ellipse([x - s * .42, y - s * .42, x + s * .42, y + s * .42], fill=centre)

def warli(d, x, y, s, fill, phase=0.0):
    d.ellipse([x - s * .3, y - s * 1.0, x + s * .3, y - s * .45], fill=fill)
    d.polygon([(x - s * .45, y - s * .4), (x + s * .45, y - s * .4), (x, y + s * .05)], fill=fill)
    d.polygon([(x - s * .45, y + s * .55), (x + s * .45, y + s * .55), (x, y + s * .05)], fill=fill)
    sw = math.sin(phase) * s * .25; lw = max(2, int(s * .09))
    d.line([x - s * .4, y - s * .3, x - s * .85, y - s * .1 + sw], fill=fill, width=lw)
    d.line([x + s * .4, y - s * .3, x + s * .85, y - s * .1 - sw], fill=fill, width=lw)
    d.line([x - s * .2, y + s * .55, x - s * .35, y + s * 1.0], fill=fill, width=lw)
    d.line([x + s * .2, y + s * .55, x + s * .35, y + s * 1.0], fill=fill, width=lw)

def halftone(d, x0, y0, x1, y1, step, rmax, fill, fade='down'):
    for y in range(int(y0), int(y1), step):
        for x in range(int(x0), int(x1), step):
            f = (y - y0) / max(1, (y1 - y0))
            r = rmax * ((1 - f) if fade == 'down' else f)
            if r > 0.6: d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

def text_center(d, x, y, txt, f, fill, **kw): d.text((x, y), txt, font=f, fill=fill, anchor='mm', **kw)

def fit_font(fn, txt, maxw, start):
    s = start
    while s > 16:
        f = fn(s)
        if f.getlength(txt) <= maxw: return f
        s -= 4
    return fn(16)

def glow_text(W, H, x, y, txt, f, col, blur=None):
    blur = blur or max(6, int(f.size * 0.18))
    g, gd = layer(W, H); gd.text((x, y), txt, font=f, fill=col + (255,), anchor='mm')
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    out.alpha_composite(g.filter(ImageFilter.GaussianBlur(blur * 2)))
    out.alpha_composite(g.filter(ImageFilter.GaussianBlur(blur * 0.6)))
    _, od = None, ImageDraw.Draw(out)
    od.text((x, y), txt, font=f, fill=tuple(min(255, c + 150) for c in col) + (255,), anchor='mm')
    return out

def title_y(H): return int(H * 0.15)   # below Instagram's top header

def noise_layer(W, H, seed, alpha=26):
    n = (np.random.RandomState(seed).rand(H // 2 + 1, W // 2 + 1) * 255).astype(np.uint8)
    g = Image.fromarray(n).resize((W, H)); lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    lay.putalpha(g.point(lambda v: alpha if v > 205 else 0)); return lay

# ================================================================ the 25 styles
S = {}
def style(name, desc):
    def reg(fn): S[name] = fn(); S[name]['desc'] = desc; return fn
    return reg

def base(**k):
    d = dict(grade=lambda a: a, deco=lambda W, H, r: None, anim=lambda W, H, t, c: None, title=None, inset=0.0, bg=(0, 0, 0))
    d.update(k); return d

# 1 Cyberpunk
@style('cyberpunk', 'Neon purple/cyan grade, glowing neon frame, grid and scanlines, flickering neon title')
def _():
    def grade(a): return contrast(sat(split(a * .72, (60, 0, 120), (20, 220, 255), 0.45), 1.35), 1.25, 110)
    def deco(W, H, r):
        lay, d = layer(W, H)
        for x in range(0, W, max(40, W // 16)): d.line([x, H * .82, W / 2 + (x - W / 2) * 2.2, H], fill=(255, 60, 220, 120), width=2)
        for k in range(7): y = H * .82 + (H * .18) * (k / 7) ** 1.6; d.line([0, y, W, y], fill=(255, 60, 220, 120), width=2)
        for y in range(0, H, 6): d.line([0, y, W, y], fill=(0, 0, 0, 26))
        g, gd = layer(W, H); m = int(W * .035)
        gd.rounded_rectangle([m, m, W - m, H - m], int(W * .04), outline=(255, 40, 200, 255), width=max(4, W // 180))
        lay.alpha_composite(g.filter(ImageFilter.GaussianBlur(W // 60))); lay.alpha_composite(g)
        return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); y = (t * 0.35 % 1) * H
        d.rectangle([0, y, W, y + H * .004], fill=(0, 255, 255, 70)); return lay
    def title(W, H, t, txt):
        if int(t * 18) % 7 == 0 and t < 0.6: return None
        return glow_text(W, H, W / 2, title_y(H), txt.upper(), fit_font(INTER, txt.upper(), W * .84, W * .11), (255, 40, 200))
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 2 Pop Art
@style('pop-art', 'Posterised comic colours, thick black + yellow border, halftone corners, WOW-style speech bubble title')
def _():
    def grade(a): return contrast(sat(posterize(a, 6), 1.6), 1.1)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .03)
        d.rectangle([0, 0, W, H], outline=(0, 0, 0, 255), width=m * 2)
        d.rectangle([m * 2, m * 2, W - m * 2, H - m * 2], outline=(255, 221, 0, 255), width=m)
        halftone(d, m * 3, m * 3, W * .45, H * .3, max(14, W // 50), W / 110, (232, 30, 60, 200))
        halftone(d, W * .55, H * .72, W - m * 3, H - m * 3, max(14, W // 50), W / 110, (0, 110, 230, 200), 'up')
        return lay
    def title(W, H, t, txt):
        k = eob(t / 0.35); lay, d = layer(W, H)
        f = fit_font(ARCHIVO, txt.upper(), W * .62, W * .1); tw = f.getlength(txt.upper())
        bw, bh = (tw + W * .14) * k, (f.size * 2.2) * k; bx, by = W * .5, title_y(H) + H * .02
        if bw < 10: return lay
        d.polygon([(bx - bw * .1, by + bh * .35), (bx - bw * .3, by + bh * .85), (bx + bw * .05, by + bh * .45)], fill=(0, 0, 0, 255))
        d.ellipse([bx - bw / 2 - 8, by - bh / 2 - 8, bx + bw / 2 + 8, by + bh / 2 + 8], fill=(0, 0, 0, 255))
        d.ellipse([bx - bw / 2, by - bh / 2, bx + bw / 2, by + bh / 2], fill=(255, 221, 0, 255))
        if k > 0.7:
            d.text((bx + 5, by + 5), txt.upper(), font=f, fill=(0, 0, 0, 255), anchor='mm')
            d.text((bx, by), txt.upper(), font=f, fill=(232, 30, 60, 255), anchor='mm', stroke_width=max(2, f.size // 18), stroke_fill=(0, 0, 0, 255))
        return lay
    return base(grade=grade, deco=deco, title=title)

# 3 Ukiyo-e
@style('ukiyo-e', 'Aged woodblock-print paper tone, cream double-line frame, drifting clouds, brush-style title')
def _():
    def grade(a): return lift(contrast(sat(tint(a, (235, 215, 175), 0.22), 0.75), 0.95), 10)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .045)
        d.rectangle([0, 0, W, H], outline=(240, 228, 200, 255), width=m)
        d.rectangle([m, m, W - m, H - m], outline=(30, 30, 30, 255), width=max(3, W // 220))
        d.rectangle([m + W // 90, m + W // 90, W - m - W // 90, H - m - W // 90], outline=(30, 30, 30, 255), width=max(2, W // 400))
        d.rectangle([W - m - W * .09, m + H * .02, W - m - W * .03, m + H * .06], fill=(190, 40, 40, 230))
        lay.alpha_composite(noise_layer(W, H, 3, 22)); return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H)
        for k, (yy, sp) in enumerate([(.08, 30), (.25, -20), (.78, 25)]):
            x0 = (W * (k * .37) + t * sp * W / 400) % (W * 1.3) - W * .3; y0 = H * yy; s = W * .12
            for j in range(4): d.ellipse([x0 + j * s * .5, y0 - (j % 2) * s * .22, x0 + j * s * .5 + s, y0 - (j % 2) * s * .22 + s * .45], fill=(245, 225, 210, 170))
            d.arc([x0, y0, x0 + s * 2.2, y0 + s * .5], 180, 360, fill=(220, 130, 110, 200), width=3)
        return keep_edges(lay, W, H)
    def title(W, H, t, txt):
        lay, d = layer(W, H); k = ease(t / .4)
        d.text((W / 2, title_y(H)), txt, font=fit_font(MARKER, txt, W * .8, W * .11), fill=(25, 25, 25, int(255 * k)), anchor='mm'); return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 4 Y2K
@style('y2k', 'Glossy pastel pink/blue glow, twinkling sparkles, holographic edge, chrome bubble title')
def _():
    def grade(a):
        b = sat(split(a, (120, 140, 255), (255, 180, 230), 0.3), 1.15); return lift(b, 18)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .03)
        for k in range(m):
            c = (int(200 + 55 * math.sin(k * .3)), int(170 + 60 * math.sin(k * .3 + 2)), 255, 200)
            d.rectangle([k, k, W - k, H - k], outline=c)
        return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); rng = random.Random(7)
        for i in range(26):
            x, y = rng.uniform(0, W), rng.uniform(0, H); s = W * rng.uniform(.012, .035)
            tw = 0.5 + 0.5 * math.sin(t * 5 + i); star(d, x, y, s * (0.5 + tw), (255, 255, 255, int(120 + 135 * tw)))
        return keep_edges(lay, W, H)
    def title(W, H, t, txt):
        k = eob(t / .4); f = fit_font(ARCHIVO, txt, W * .8, W * .12 * max(.2, k)); lay, d = layer(W, H)
        d.text((W / 2 + 4, title_y(H) + 6), txt, font=f, fill=(150, 90, 200, 200), anchor='mm')
        d.text((W / 2, title_y(H)), txt, font=f, fill=(235, 235, 250, 255), anchor='mm', stroke_width=max(2, f.size // 16), stroke_fill=(255, 120, 210, 255))
        return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 5 Brutalism
@style('brutalism', 'Harsh black-and-white, grain, raw concrete feel, giant heavy title slammed across the frame')
def _():
    def grade(a): return contrast(mono(a), 1.35)
    def deco(W, H, r): return noise_layer(W, H, 5, 40)
    def title(W, H, t, txt):
        k = eob(t / .25); lay, d = layer(W, H); f = fit_font(ANTON, txt.upper(), W * .96, W * .26)
        y = H * .66; d.rectangle([0, y - f.size * .62, W * k, y + f.size * .62], fill=(255, 255, 255, 235))
        if k > .5: d.text((W / 2, y), txt.upper(), font=f, fill=(0, 0, 0, 255), anchor='mm')
        return lay
    return base(grade=grade, deco=deco, title=title)

# 6 Claymorphism
@style('claymorphism', 'Soft pastel low-contrast look, chunky rounded clay frame, bobbing clay clouds, puffy title')
def _():
    def grade(a): return lift(contrast(sat(tint(a, (255, 200, 200), .12), 1.05), .88), 14)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .05)
        d.rounded_rectangle([0, 0, W, H], 0, outline=(250, 190, 190, 255), width=m)
        d.rounded_rectangle([m - 2, m - 2, W - m + 2, H - m + 2], int(W * .07), outline=(255, 225, 215, 255), width=max(4, m // 3))
        return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H)
        for k, (x, y, col) in enumerate([(.15, .1, (255, 255, 255)), (.8, .2, (180, 230, 220)), (.2, .82, (255, 230, 150)), (.82, .86, (200, 210, 255))]):
            yy = H * y + math.sin(t * 2.4 + k) * H * .008; s = W * .1
            for j in range(3): d.ellipse([W * x - s + j * s * .55, yy - (j % 2) * s * .25, W * x + j * s * .55, yy - (j % 2) * s * .25 + s * .7], fill=col + (235,))
        return lay
    def title(W, H, t, txt):
        k = eob(t / .35); lay, d = layer(W, H); f = fit_font(ARCHIVO, txt, W * .8, W * .11)
        cols = [(250, 120, 110), (255, 200, 90), (110, 200, 190), (150, 170, 250)]
        x = W / 2 - f.getlength(txt) / 2; y = title_y(H) + (1 - k) * 40
        for i, ch in enumerate(txt):
            d.text((x + 4, y + 6), ch, font=f, fill=(0, 0, 0, 60), anchor='lm')
            d.text((x, y), ch, font=f, fill=cols[i % 4] + (255,), anchor='lm'); x += f.getlength(ch)
        return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 7 Art Deco
@style('art-deco', 'Black and gold 1920s grade, geometric gold frame with corner fans, slow sunburst, gold serif title')
def _():
    GOLD = (212, 175, 90)
    def grade(a): return contrast(split(a * .78, (10, 8, 4), (255, 210, 130), .4), 1.25, 110)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .04); lw = max(3, W // 260)
        d.rectangle([0, 0, W, H], outline=(12, 12, 12, 255), width=m)
        for k in range(3): o = m + k * lw * 3; d.rectangle([o, o, W - o, H - o], outline=GOLD + (255,), width=lw)
        for cx, cy, a0 in [(m, m, 0), (W - m, m, 90), (W - m, H - m, 180), (m, H - m, 270)]:
            for j in range(7):
                a = math.radians(a0 + j * 15); d.line([cx, cy, cx + W * .14 * math.cos(a), cy + W * .14 * math.sin(a)], fill=GOLD + (255,), width=lw)
        return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); cx, cy = W / 2, H * .42
        for k in range(24):
            a0 = math.radians(k * 15 + t * 6); a1 = a0 + math.radians(5)
            d.polygon([(cx, cy), (cx + H * math.cos(a0), cy + H * math.sin(a0)), (cx + H * math.cos(a1), cy + H * math.sin(a1))], fill=GOLD + (55,))
        return keep_edges(lay, W, H, .7)
    def title(W, H, t, txt):
        k = ease(t / .4); lay, d = layer(W, H); f = fit_font(SERIF, txt.upper(), W * .74, W * .1); tw = f.getlength(txt.upper())
        y = title_y(H); d.rectangle([W / 2 - tw / 2 - W * .05, y - f.size * .85, W / 2 + tw / 2 + W * .05, y + f.size * .85], fill=(12, 12, 12, int(230 * k)), outline=GOLD + (int(255 * k),), width=3)
        d.text((W / 2, y), txt.upper(), font=f, fill=GOLD + (int(255 * k),), anchor='mm'); return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 8 Blueprint
@style('blueprint', 'Deep blue technical-drawing look with white line edges, grid, measurement arrows, mono title')
def _():
    def grade(a):
        b = duotone(a, (10, 40, 110), (120, 170, 235), .85); e = edges(a, 1.4)[..., None]
        return np.clip(b + e * 0.55, 0, 255)
    def deco(W, H, r):
        lay, d = layer(W, H); st = max(30, W // 18)
        for x in range(0, W, st): d.line([x, 0, x, H], fill=(255, 255, 255, 40), width=1)
        for y in range(0, H, st): d.line([0, y, W, y], fill=(255, 255, 255, 40), width=1)
        m = int(W * .04); d.rectangle([m, m, W - m, H - m], outline=(255, 255, 255, 200), width=max(2, W // 300))
        return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); k = ease(t / 1.0); m = int(W * .08)
        d.line([m, H * .88, m + (W - 2 * m) * k, H * .88], fill=(255, 255, 255, 220), width=max(2, W // 300))
        d.line([W * .92, H * .25, W * .92, H * .25 + H * .5 * k], fill=(255, 255, 255, 220), width=max(2, W // 300))
        if k > .95:
            d.text((W / 2, H * .9), 'FRONT ELEVATION', font=MONO(W * .03), fill=(255, 255, 255, 230), anchor='mm')
        return lay
    def title(W, H, t, txt):
        lay, d = layer(W, H); n = int(len(txt) * min(1, t / .6))
        d.text((W / 2, title_y(H)), txt.upper()[:n], font=fit_font(MONO, txt.upper(), W * .8, W * .08), fill=(255, 255, 255, 255), anchor='mm'); return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 9 Collage
@style('collage', 'Zine look: torn paper scraps and tape around the edges, popping stickers, cut-out letter title')
def _():
    def grade(a): return contrast(sat(a, .9), 1.05)
    def deco(W, H, r):
        lay, d = layer(W, H); cols = [(235, 222, 195), (200, 170, 120), (230, 80, 70), (60, 110, 190), (245, 205, 60), (30, 30, 30)]
        for _ in range(30):
            side = r.choice(['t', 'b', 'l', 'r']); w, h = int(W * r.uniform(.12, .3)), int(W * r.uniform(.08, .2))
            x = r.uniform(-w * .3, W - w * .7) if side in 'tb' else (r.uniform(-w * .5, w * .1) if side == 'l' else r.uniform(W - w * .9, W - w * .4))
            y = r.uniform(-h * .4, H * .1) if side == 't' else (r.uniform(H * .86, H - h * .5) if side == 'b' else r.uniform(0, H))
            p = Image.new('RGBA', (w, h), r.choice(cols) + (255,)); pd = ImageDraw.Draw(p)
            for k in range(0, w, 6): pd.line([k, 0, k + 3, r.randint(0, 5)], fill=(0, 0, 0, 0), width=4)
            lay.alpha_composite(p.rotate(r.uniform(-20, 20), expand=True), (int(x), int(y)))
        for _ in range(6):
            tp = Image.new('RGBA', (int(W * .16), int(W * .05)), (240, 230, 180, 170))
            lay.alpha_composite(tp.rotate(r.uniform(-35, 35), expand=True), (int(r.uniform(0, W * .9)), int(r.choice([r.uniform(0, H * .15), r.uniform(H * .85, H * .97)]))))
        return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H)
        for i, (x, y) in enumerate([(.12, .3), (.88, .45), (.15, .7)]):
            k = eob((t - .15 * i) / .3); s = W * .05 * k
            if s > 1: star(d, W * x, H * y, s, (245, 205, 60, 255));
        return lay
    def title(W, H, t, txt):
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); rng = random.Random(4)
        f = fit_font(ARCHIVO, txt.upper(), W * .7, W * .09); x = W / 2 - (f.getlength(txt.upper()) + len(txt) * 10) / 2
        for i, ch in enumerate(txt.upper()):
            if (t - i * .04) < 0: break
            cw = int(f.getlength(ch)) + 18; bg = rng.choice([(245, 205, 60), (230, 80, 70), (250, 250, 245), (30, 30, 30), (60, 110, 190)])
            tile = Image.new('RGBA', (cw, int(f.size * 1.35)), bg + (255,)); td = ImageDraw.Draw(tile)
            td.text((cw / 2, tile.height / 2), ch, font=f, fill=(250, 250, 245) if bg in [(30, 30, 30), (60, 110, 190), (230, 80, 70)] else (20, 20, 20), anchor='mm')
            tile = tile.rotate(rng.uniform(-8, 8), expand=True); lay.alpha_composite(tile, (int(x), int(title_y(H) - tile.height / 2))); x += cw - 4
        return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 10 Neon Noir
@style('neon-noir', 'Dark moody red grade, grain, smoke-dark vignette, red neon light sweep, flickering red neon title')
def _():
    def grade(a): return contrast(split(a * .8, (10, 5, 10), (255, 70, 70), .3), 1.25)
    def deco(W, H, r):
        lay = noise_layer(W, H, 10, 34); v, vd = layer(W, H)
        vd.rectangle([0, 0, W, H], fill=(0, 0, 0, 150)); m = Image.new('L', (W, H), 255)
        ImageDraw.Draw(m).ellipse([-W * .2, H * .05, W * 1.2, H * .95], fill=0); m = m.filter(ImageFilter.GaussianBlur(W * .15))
        v.putalpha(m.point(lambda p: int(p * .7))); lay.alpha_composite(v); return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); y = H * (.3 + .4 * ((t * .25) % 1))
        d.rectangle([0, y, W, y + H * .006], fill=(255, 40, 60, 150)); return lay.filter(ImageFilter.GaussianBlur(3))
    def title(W, H, t, txt):
        if t < .7 and int(t * 20) % 3 == 0: return None
        return glow_text(W, H, W / 2, title_y(H), txt.upper(), fit_font(INTER, txt.upper(), W * .84, W * .11), (255, 40, 60))
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 11 Minimalism
@style('minimalism', 'Calm desaturated look, video sits inside a wide off-white margin with one thin line, tiny spaced title')
def _():
    def grade(a): return lift(sat(a, .55), 12)
    def deco(W, H, r):
        lay, d = layer(W, H); mx, mt, mb = int(W * .09), int(H * .14), int(H * .16)
        d.rectangle([0, 0, W, mt], fill=(245, 243, 238, 255)); d.rectangle([0, H - mb, W, H], fill=(245, 243, 238, 255))
        d.rectangle([0, 0, mx, H], fill=(245, 243, 238, 255)); d.rectangle([W - mx, 0, W, H], fill=(245, 243, 238, 255))
        d.line([mx, H - mb + H * .03, W - mx, H - mb + H * .03], fill=(20, 20, 20, 255), width=max(2, W // 500)); return lay
    def title(W, H, t, txt):
        lay, d = layer(W, H); k = ease(t / .6); f = INTER(W * .032, 500); s = '  '.join(txt.upper())
        d.text((W / 2, H * .075), s, font=f, fill=(20, 20, 20, int(255 * k)), anchor='mm'); return lay
    return base(grade=grade, deco=deco, title=title)

# 12 Duotone
@style('duotone', 'Two-colour purple and orange duotone, thick orange border, bold condensed title')
def _():
    def grade(a): return contrast(duotone(a, (40, 0, 70), (255, 110, 20)), 1.1)
    def deco(W, H, r):
        lay, d = layer(W, H); d.rectangle([0, 0, W, H], outline=(255, 110, 20, 255), width=int(W * .035)); return lay
    def title(W, H, t, txt):
        k = ease(t / .3); lay, d = layer(W, H); f = fit_font(ANTON, txt.upper(), W * .86, W * .17)
        d.text((W / 2, title_y(H) + (1 - k) * 60), txt.upper(), font=f, fill=(255, 110, 20, int(255 * k)), anchor='mm'); return lay
    return base(grade=grade, deco=deco, title=title)

# 13 Isometric 3D
@style('isometric-3d', 'Bright clean look with floating 3D app-icon tiles bobbing at the sides, soft shadow title')
def _():
    def grade(a): return lift(sat(contrast(a, 1.05), 1.15), 8)
    def anim(W, H, t, c):
        lay, d = layer(W, H); cols = [(255, 110, 100), (90, 180, 255), (120, 210, 140), (255, 190, 70), (170, 130, 255), (255, 140, 200)]
        for i, (x, y) in enumerate([(.1, .28), (.88, .24), (.08, .58), (.9, .55), (.14, .84), (.86, .82)]):
            s = W * .1; yy = H * y + math.sin(t * 2.2 + i) * H * .01; xx = W * x
            d.rounded_rectangle([xx - s / 2 + 8, yy - s / 2 + 12, xx + s / 2 + 8, yy + s / 2 + 12], s * .25, fill=(0, 0, 0, 50))
            d.rounded_rectangle([xx - s / 2, yy - s / 2, xx + s / 2, yy + s / 2], s * .25, fill=cols[i] + (255,))
            d.rounded_rectangle([xx - s * .28, yy - s * .28, xx + s * .28, yy + s * .28], s * .12, fill=(255, 255, 255, 200))
        return lay
    def title(W, H, t, txt):
        k = eob(t / .35); lay, d = layer(W, H); f = fit_font(ARCHIVO, txt, W * .8, W * .1)
        y = title_y(H) + (1 - k) * 50; d.text((W / 2 + 5, y + 7), txt, font=f, fill=(120, 140, 200, 120), anchor='mm')
        d.text((W / 2, y), txt, font=f, fill=(255, 255, 255, 255), anchor='mm', stroke_width=max(2, f.size // 14), stroke_fill=(230, 100, 90, 255)); return lay
    return base(grade=grade, anim=anim, title=title)

# 14 Paper Cut
@style('paper-cut', 'Layered paper waves with shadows at top and bottom, warm crafted tint, paper-layer title')
def _():
    def grade(a): return sat(tint(a, (240, 200, 160), .1), 1.05)
    def deco(W, H, r):
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); cols = [(30, 60, 100), (60, 140, 140), (240, 170, 80), (230, 110, 90)]
        for k, c in enumerate(cols):
            for top in (True, False):
                w, wd = layer(W, H); pts = []
                base_y = H * (.03 + .03 * k) if top else H * (.97 - .03 * k)
                for x in range(0, W + 20, 20): pts.append((x, base_y + math.sin(x / W * math.pi * (2 + k) + k) * H * .015))
                poly = ([(0, 0)] + pts + [(W, 0)]) if top else ([(0, H)] + pts + [(W, H)])
                wd.polygon(poly, fill=c + (255,)); sh = w.filter(ImageFilter.GaussianBlur(8)); sh2 = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                sh2.putalpha(sh.split()[3].point(lambda v: v // 3)); lay.alpha_composite(sh2, (0, 6 if top else -6)); lay.alpha_composite(w)
        return lay
    def title(W, H, t, txt):
        k = eob(t / .35); lay, d = layer(W, H); f = fit_font(ARCHIVO, txt.upper(), W * .8, W * .1); y = title_y(H) + H * .03
        for i, c in enumerate([(230, 110, 90), (240, 170, 80), (250, 240, 220)]):
            o = (2 - i) * 6 * k; d.text((W / 2 + o, y + o), txt.upper(), font=f, fill=c + (255,), anchor='mm')
        return lay
    return base(grade=grade, deco=deco, title=title)

# 15 Swiss Style
@style('swiss-style', 'High-contrast black and white with bold red grid blocks sliding in, flush-left grotesk title')
def _():
    def grade(a): return contrast(mono(a), 1.2)
    def anim(W, H, t, c):
        lay, d = layer(W, H); k1, k2, k3 = eob(t / .35), eob((t - .1) / .35), eob((t - .2) / .35)
        d.rectangle([0, 0, W * .3 * k1, H * .22], fill=(225, 30, 35, 255))
        d.rectangle([W - W * .18 * k2, H * .55, W, H * .8], fill=(225, 30, 35, 255))
        d.rectangle([0, H * .86, W * .45 * k3, H], fill=(20, 20, 20, 255)); return lay
    def title(W, H, t, txt):
        k = ease(t / .3); lay, d = layer(W, H); f = fit_font(lambda s: INTER(s, 850), txt, W * .62, W * .1)
        d.rectangle([W * .06, title_y(H) - f.size * .75, W * .06 + f.getlength(txt) + W * .06, title_y(H) + f.size * .75], fill=(250, 250, 245, int(255 * k)))
        d.text((W * .09, title_y(H)), txt, font=f, fill=(15, 15, 15, int(255 * k)), anchor='lm'); return lay
    return base(grade=grade, anim=anim, title=title)

# 16 Vaporwave
@style('vaporwave', 'Pastel pink/teal grade, scanlines, moving sunset grid floor, retro chrome title')
def _():
    def grade(a): return lift(sat(split(a, (60, 200, 200), (255, 130, 210), .32), 1.1), 10)
    def deco(W, H, r):
        lay, d = layer(W, H)
        for y in range(0, H, 5): d.line([0, y, W, y], fill=(0, 0, 0, 20));
        cx, cy, R = W / 2, H * .14, W * .2
        s, sd = layer(W, H); sd.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(255, 200, 120, 160))
        for k in range(6): yy = cy + k * R * .18; sd.rectangle([cx - R, yy, cx + R, yy + R * .06], fill=(0, 0, 0, 0))
        lay.alpha_composite(keep_edges(s, W, H, .5)); return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); top = H * .84
        for x in range(-10, 11): d.line([W / 2 + x * W * .04, top, W / 2 + x * W * .3, H], fill=(255, 80, 220, 170), width=2)
        for k in range(8):
            f = ((k + (t * 1.2) % 1) / 8) ** 2; y = top + (H - top) * f; d.line([0, y, W, y], fill=(80, 230, 230, 170), width=2)
        return lay
    def title(W, H, t, txt):
        lay, d = layer(W, H); f = fit_font(ARCHIVO, txt.upper(), W * .84, W * .1); y = title_y(H) + H * .06
        d.text((W / 2 + 5, y + 5), txt.upper(), font=f, fill=(255, 60, 200, 255), anchor='mm')
        d.text((W / 2, y), txt.upper(), font=f, fill=(170, 240, 255, 255), anchor='mm'); return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 17 Editorial
@style('editorial', 'Muted filmic magazine grade, thin cover frame, big serif masthead and small cover lines')
def _():
    def grade(a): return lift(contrast(sat(tint(a, (200, 185, 165), .1), .8), 1.08), 8)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .03)
        d.rectangle([m, m, W - m, H - m], outline=(245, 240, 230, 220), width=max(2, W // 400))
        f = INTER(W * .026, 600)
        for i, s in enumerate(['THE STYLE ISSUE', 'NO. 25', 'MADE WITH AI']):
            d.text((W * .07, H * .78 + i * H * .03), s, font=f, fill=(245, 240, 230, 230), anchor='lm')
        return lay
    def title(W, H, t, txt):
        k = ease(t / .5); lay, d = layer(W, H); f = fit_font(SERIF, txt.upper(), W * .9, W * .17)
        d.text((W / 2, H * .13), txt.upper(), font=f, fill=(250, 246, 238, int(255 * k)), anchor='mm'); return lay
    return base(grade=grade, deco=deco, title=title)

# 18 Glassmorphism
@style('glassmorphism', 'Colourful gradient glow with frosted glass panels floating at the sides, glass-card title')
def _():
    def grade(a): return sat(split(a, (90, 40, 200), (255, 120, 170), .2), 1.15)
    def anim(W, H, t, c):
        lay, d = layer(W, H)
        for i, (x, y, w, h) in enumerate([(.02, .25, .2, .22), (.8, .18, .18, .26), (.03, .62, .18, .2), (.82, .6, .17, .24)]):
            yy = H * y + math.sin(t * 1.8 + i) * H * .008
            d.rounded_rectangle([W * x, yy, W * (x + w), yy + H * h], W * .03, fill=(255, 255, 255, 70), outline=(255, 255, 255, 150), width=max(2, W // 400))
        return lay
    def title(W, H, t, txt):
        k = ease(t / .4); lay, d = layer(W, H); f = fit_font(lambda s: INTER(s, 700), txt, W * .7, W * .08); tw = f.getlength(txt)
        y = title_y(H); d.rounded_rectangle([W / 2 - tw / 2 - W * .05, y - f.size, W / 2 + tw / 2 + W * .05, y + f.size], W * .04,
                                           fill=(255, 255, 255, int(90 * k)), outline=(255, 255, 255, int(170 * k)), width=2)
        d.text((W / 2, y), txt, font=f, fill=(255, 255, 255, int(255 * k)), anchor='mm'); return lay
    return base(grade=grade, anim=anim, title=title)

# 19 Bauhaus
@style('bauhaus', 'Primary red, yellow and blue shapes sliding in around the person, cream frame, geometric title')
def _():
    def grade(a): return contrast(sat(a, .85), 1.08)
    def deco(W, H, r):
        lay, d = layer(W, H); d.rectangle([0, 0, W, H], outline=(242, 236, 222, 255), width=int(W * .035)); return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); k1, k2, k3, k4 = [eob((t - i * .1) / .4) for i in range(4)]
        d.ellipse([W * .02 - (1 - k1) * W * .5, H * .2, W * .3 - (1 - k1) * W * .5, H * .2 + W * .28], fill=(222, 50, 40, 255))
        d.rectangle([W * .76 + (1 - k2) * W * .5, H * .3, W * .97 + (1 - k2) * W * .5, H * .3 + W * .21], fill=(28, 72, 160, 255))
        d.polygon([(W * .7, H * .2 - (1 - k3) * H * .3), (W * .9, H * .2 - (1 - k3) * H * .3), (W * .8, H * .2 - W * .17 - (1 - k3) * H * .3)], fill=(245, 196, 0, 255))
        ks = ease(t / .5); d.line([(-W * .05, H * .9), (-W * .05 + ks * W * 1.2, H * .9 - ks * H * .25)], fill=(20, 20, 20, 255), width=max(8, W // 45))
        return lay
    def title(W, H, t, txt):
        lay, d = layer(W, H); k = ease(t / .4); f = fit_font(lambda s: INTER(s, 900), txt.upper(), W * .8, W * .1)
        d.text((W / 2, title_y(H) - H * .04), txt.upper(), font=f, fill=(20, 20, 20, int(255 * k)), anchor='mm'); return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 20 Risograph
@style('risograph', 'Two-colour pink and blue print with slight misregistration, grain, halftone edges, overprint title')
def _():
    def grade(a):
        l = lum(a) / 255.0; pink = np.array([255, 72, 150], np.float32); blue = np.array([40, 60, 200], np.float32)
        paper = np.array([245, 240, 230], np.float32)
        lb = np.roll(l, 6, axis=1)[..., None]; lp = l[..., None]
        out = paper * np.ones_like(a); out = out * (1 - (1 - lb) * .75) + blue * (1 - lb) * .75
        out = out * (1 - (1 - lp) * .35) + pink * (1 - lp) * .35; return out
    def deco(W, H, r):
        lay, d = layer(W, H); halftone(d, 0, 0, W, H * .12, max(12, W // 60), W / 160, (255, 72, 150, 160))
        halftone(d, 0, H * .88, W, H, max(12, W // 60), W / 160, (40, 60, 200, 160), 'up'); lay.alpha_composite(noise_layer(W, H, 20, 30)); return lay
    def title(W, H, t, txt):
        lay, d = layer(W, H); f = fit_font(ANTON, txt.upper(), W * .86, W * .14); y = title_y(H)
        d.text((W / 2 + 6, y + 4), txt.upper(), font=f, fill=(255, 72, 150, 230), anchor='mm')
        d.text((W / 2, y), txt.upper(), font=f, fill=(40, 60, 200, 210), anchor='mm'); return lay
    return base(grade=grade, deco=deco, title=title)

# 21 Madhubani
@style('madhubani', 'Warm Mithila palette, patterned triangle-and-flower border, peacock-colour flowers and fish in the corners')
def _():
    def grade(a): return sat(tint(a, (240, 205, 150), .14), 1.15)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .06)
        d.rectangle([0, 0, W, H], outline=(245, 230, 200, 255), width=m)
        d.rectangle([m * .15, m * .15, W - m * .15, H - m * .15], outline=(180, 40, 40, 255), width=max(3, W // 300))
        d.rectangle([m * .9, m * .9, W - m * .9, H - m * .9], outline=(180, 40, 40, 255), width=max(3, W // 300))
        st = int(m * .7)
        for x in range(0, W, st):
            for y0 in (m * .25, H - m * .85):
                d.polygon([(x, y0 + m * .6), (x + st / 2, y0), (x + st, y0 + m * .6)], fill=(230, 170, 40, 255) if (x // st) % 2 else (180, 40, 40, 255))
        for y in range(0, H, st):
            for x0 in (m * .25, W - m * .85):
                flower(d, x0 + m * .3, y + st / 2, st * .28, (180, 40, 40, 255), (240, 180, 40, 255))
        return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H)
        for i, (x, y) in enumerate([(.16, .12), (.84, .12), (.16, .88), (.84, .88)]):
            k = eob((t - i * .08) / .4); s = W * .05 * k
            if s > 1: flower(d, W * x, H * y, s, (40, 120, 160, 255) if i % 2 else (210, 60, 80, 255), (245, 200, 50, 255), 8)
        for i, side in enumerate((1, -1)):
            k = ease((t - .3) / .5); x = W / 2 + side * W * .25 * k; y = H * .92; s = W * .07
            if k > 0:
                d.ellipse([x - s, y - s * .35, x + s, y + s * .35], fill=(235, 160, 40, 255), outline=(120, 40, 20, 255), width=3)
                d.polygon([(x - side * s, y), (x - side * s * 1.5, y - s * .35), (x - side * s * 1.5, y + s * .35)], fill=(235, 160, 40, 255))
                d.ellipse([x + side * s * .55 - 6, y - 8, x + side * s * .55 + 6, y + 4], fill=(20, 20, 20, 255))
        return lay
    def title(W, H, t, txt):
        lay, d = layer(W, H); k = ease(t / .4); f = fit_font(SERIF, txt.upper(), W * .74, W * .1)
        d.text((W / 2, title_y(H)), txt.upper(), font=f, fill=(180, 40, 40, int(255 * k)), anchor='mm', stroke_width=max(1, f.size // 30), stroke_fill=(245, 230, 200, int(255 * k))); return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 22 Warli
@style('warli', 'Terracotta mud-wall grade, white Warli dancers circling the edges, triangle border, chalk-white title')
def _():
    def grade(a): return contrast(duotone(a, (95, 32, 18), (250, 205, 170), .8), 1.08)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .04); st = int(m * 1.1)
        d.rectangle([0, 0, W, H], outline=(150, 60, 40, 255), width=m)
        for x in range(0, W, st):
            d.polygon([(x, m * .85), (x + st / 2, m * .2), (x + st, m * .85)], outline=(250, 245, 235, 255), width=2)
            d.polygon([(x, H - m * .85), (x + st / 2, H - m * .2), (x + st, H - m * .85)], outline=(250, 245, 235, 255), width=2)
        return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); n = 22; s = W * .042
        for k in range(n):
            a = k / n * math.pi * 2 + t * .5; x = W / 2 + W * .52 * math.cos(a); y = H / 2 + H * .46 * math.sin(a)
            warli(d, x, y, s, (250, 245, 235, 235), t * 6 + k)
        return keep_edges(lay, W, H, .66)
    def title(W, H, t, txt):
        lay, d = layer(W, H); k = ease(t / .4); f = fit_font(MARKER, txt.upper(), W * .78, W * .1)
        d.text((W / 2, title_y(H)), txt.upper(), font=f, fill=(250, 245, 235, int(255 * k)), anchor='mm'); return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 23 Truck Art
@style('truck-art', 'Saturated hand-painted truck panel: flower border, marigold garland swinging on top, HORN OK PLEASE strip')
def _():
    def grade(a): return contrast(sat(a, 1.45), 1.08)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .055)
        d.rectangle([0, 0, W, H], outline=(250, 200, 30, 255), width=m)
        d.rectangle([m * .2, m * .2, W - m * .2, H - m * .2], outline=(210, 30, 50, 255), width=max(4, W // 200))
        d.rectangle([m * .85, m * .85, W - m * .85, H - m * .85], outline=(30, 80, 190, 255), width=max(4, W // 200))
        cols = [(230, 40, 70), (40, 160, 90), (30, 90, 200), (240, 120, 30)]
        for i, y in enumerate(range(int(m), H - int(m), int(m * 1.3))):
            flower(d, m * .52, y, m * .22, cols[i % 4] + (255,)); flower(d, W - m * .52, y, m * .22, cols[(i + 2) % 4] + (255,))
        f = fit_font(lambda s: INTER(s, 900), 'HORN OK PLEASE', W * .6, W * .055); y = H - m * 2.2
        d.rounded_rectangle([W / 2 - W * .34, y - f.size * .8, W / 2 + W * .34, y + f.size * .8], 20, fill=(250, 200, 30, 255), outline=(210, 30, 50, 255), width=4)
        d.text((W / 2, y), 'HORN OK PLEASE', font=f, fill=(210, 30, 50, 255), anchor='mm'); return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); m = W * .055; sw = math.sin(t * 3) * W * .006
        for k in range(26):
            x = m + (W - 2 * m) * k / 25; y = m * 1.1 + math.sin(k / 25 * math.pi) * H * .045 + sw
            r = W * .018; d.ellipse([x - r, y - r, x + r, y + r], fill=((250, 150, 20) if k % 2 else (255, 200, 40)) + (255,))
        return lay
    def title(W, H, t, txt):
        lay, d = layer(W, H); k = eob(t / .35); f = fit_font(ARCHIVO, txt.upper(), W * .74, W * .1 * max(.3, k)); y = title_y(H) + H * .04
        d.text((W / 2, y), txt.upper(), font=f, fill=(210, 30, 50, 255), anchor='mm', stroke_width=max(3, f.size // 10), stroke_fill=(250, 200, 30, 255)); return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

# 24 Kalighat
@style('kalighat', 'Kalighat pat painting feel: warm paper, bold dark outlines, flat colour, thin red frame, painted serif title')
def _():
    def grade(a):
        b = lift(posterize(sat(tint(a, (240, 220, 190), .18), 1.1), 11), 10); e = edges(a, 1.5)[..., None]
        return np.clip(b - e * .6, 0, 255)
    def deco(W, H, r):
        lay, d = layer(W, H); m = int(W * .045)
        d.rectangle([0, 0, W, H], outline=(242, 230, 205, 255), width=m)
        d.rectangle([m, m, W - m, H - m], outline=(170, 40, 35, 255), width=max(4, W // 200))
        d.rectangle([m * .45, m * .45, W - m * .45, H - m * .45], outline=(30, 25, 20, 255), width=max(2, W // 400))
        lay.alpha_composite(noise_layer(W, H, 24, 20)); return lay
    def title(W, H, t, txt):
        lay, d = layer(W, H); k = ease(t / .4); f = fit_font(SERIF, txt.upper(), W * .78, W * .1)
        d.text((W / 2 + 3, title_y(H) + 3), txt.upper(), font=f, fill=(170, 40, 35, int(255 * k)), anchor='mm')
        d.text((W / 2, title_y(H)), txt.upper(), font=f, fill=(25, 20, 15, int(255 * k)), anchor='mm'); return lay
    return base(grade=grade, deco=deco, title=title)

# 25 Film Poster
@style('film-poster', '1970s hand-painted Indian cinema hoarding: warm orange-teal grade, grain, sun rays, big 3D painted title')
def _():
    def grade(a): return contrast(sat(split(a, (20, 70, 90), (255, 160, 60), .32), 1.3), 1.12)
    def deco(W, H, r):
        lay = noise_layer(W, H, 25, 34); d = ImageDraw.Draw(lay)
        d.line([0, H * .5, W, H * .5], fill=(255, 255, 255, 25), width=3); d.line([W * .5, 0, W * .5, H], fill=(255, 255, 255, 25), width=3)
        return lay
    def anim(W, H, t, c):
        lay, d = layer(W, H); cx, cy = W * .85, -H * .05
        for k in range(10):
            a0 = math.radians(95 + k * 7 + math.sin(t) * 2); a1 = a0 + math.radians(2.5)
            d.polygon([(cx, cy), (cx + H * 1.4 * math.cos(a0), cy + H * 1.4 * math.sin(a0)), (cx + H * 1.4 * math.cos(a1), cy + H * 1.4 * math.sin(a1))], fill=(255, 220, 140, 45))
        return keep_edges(lay, W, H, .6)
    def title(W, H, t, txt):
        lay, d = layer(W, H); k = eob(t / .35); f = fit_font(ARCHIVO, txt.upper(), W * .88, W * .14 * max(.3, k)); y = H * .78
        for o in range(int(W * .012), 0, -1): d.text((W / 2 + o, y + o), txt.upper(), font=f, fill=(90, 30, 10, 255), anchor='mm')
        d.text((W / 2, y), txt.upper(), font=f, fill=(255, 190, 40, 255), anchor='mm', stroke_width=max(2, f.size // 20), stroke_fill=(130, 40, 10, 255)); return lay
    return base(grade=grade, deco=deco, anim=anim, title=title)

ALIASES = {k.replace('-', ''): k for k in S}
ALIASES.update({'popart': 'pop-art', 'ukiyoe': 'ukiyo-e', 'artdeco': 'art-deco', 'neonnoir': 'neon-noir', 'isometric': 'isometric-3d',
                'papercut': 'paper-cut', 'swiss': 'swiss-style', 'glass': 'glassmorphism', 'riso': 'risograph', 'truckart': 'truck-art',
                'truck': 'truck-art', 'filmposter': 'film-poster', 'bollywood': 'film-poster', 'clay': 'claymorphism'})

def get(name):
    k = name.strip().lower().replace(' ', '-').replace('_', '-')
    if k in S: return k
    k2 = k.replace('-', '')
    if k2 in ALIASES: return ALIASES[k2]
    raise SystemExit(f"Unknown style '{name}'. Available: {', '.join(S)}")
