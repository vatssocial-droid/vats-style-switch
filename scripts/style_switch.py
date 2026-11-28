#!/usr/bin/env python3
"""Vats Style Switch: restyle seconds X to Y of a video in one of 25 design styles.

Examples
  python3 style_switch.py in.mp4 --style warli --start 5 --end 12 --title "Diwali Sale" -o out.mp4
  python3 style_switch.py in.mp4 --style pop-art --start 0:03 --end 0:07 --sticker wow.png -o out.mp4
  python3 style_switch.py in.mp4 --style cyberpunk --start 4 --preview prev.png      # one test frame
  python3 style_switch.py in.mp4 --sheet sheet.jpg --start 4                         # all 25 styles on one frame
  python3 style_switch.py --list
"""
import argparse, json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import styles as ST

def tsec(v):
    if v is None: return None
    v = str(v)
    if ':' in v:
        p = [float(x) for x in v.split(':')]; return p[0] * 60 + p[1] if len(p) == 2 else p[0] * 3600 + p[1] * 60 + p[2]
    return float(v)

def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=index,codec_type,width,height,r_frame_rate,color_transfer:stream_side_data=rotation:format=duration',
                          '-of', 'json', path], capture_output=True, text=True).stdout
    j = json.loads(out); v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    has_audio = any(s['codec_type'] == 'audio' for s in j['streams'])
    rot = 0
    for sd in v.get('side_data_list', []) or []:
        if 'rotation' in sd: rot = int(sd['rotation'])
    w, h = v['width'], v['height']
    if abs(rot) in (90, 270): w, h = h, w
    n, d = v.get('r_frame_rate', '30/1').split('/'); fps = float(n) / float(d) if float(d) else 30.0
    return dict(w=w, h=h, fps=fps if 10 < fps < 121 else 30.0, dur=float(j['format'].get('duration', 0)),
                hdr=v.get('color_transfer') in ('arib-std-b67', 'smpte2084'), audio=has_audio)

def out_size(w, h, maxw):
    if w <= maxw: W, H = w, h
    else: W, H = maxw, int(round(h * maxw / w))
    return W - W % 2, H - H % 2

def vfilter(info, W, H):
    f = []
    if info['hdr']:
        f.append('zscale=t=linear:npl=160,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p')
    f.append(f'scale={W}:{H}:flags=lanczos'); return ','.join(f)

def load_stickers(paths, W):
    out = []
    for p in paths or []:
        im = Image.open(p).convert('RGBA')
        a = np.asarray(im).astype(np.int16)
        if a[..., 3].min() == 255:   # no transparency: knock out near-white background
            white = (a[..., :3] > 236).all(axis=2); al = np.where(white, 0, 255).astype(np.uint8)
            im.putalpha(Image.fromarray(al).filter(ImageFilter.GaussianBlur(1)))
        s = int(W * 0.3); im.thumbnail((s, s), Image.LANCZOS); out.append(im)
    return out[:3]

class Styler:
    def __init__(self, name, W, H, title=None, stickers=None, seed=7):
        self.key = ST.get(name); self.s = ST.S[self.key]; self.W, self.H = W, H; self.title = title
        self.deco = self.s['deco'](W, H, random.Random(seed)); self.stickers = stickers or []
    def frame(self, img, t):
        W, H = self.W, self.H
        a = np.asarray(img.convert('RGB'), np.float32)
        g = np.clip(self.s['grade'](a), 0, 255).astype(np.uint8)
        im = Image.fromarray(g).convert('RGBA')
        if self.deco is not None: im.alpha_composite(self.deco)
        an = self.s['anim'](W, H, t, None)
        if an is not None: im.alpha_composite(an)
        spots = [(.18, .3), (.82, .62), (.2, .74)]
        for i, st in enumerate(self.stickers):
            k = ST.eob((t - .2 - i * .15) / .35)
            if k <= 0.02: continue
            s = st.resize((max(2, int(st.width * k)), max(2, int(st.height * k))))
            bob = math.sin(t * 2.5 + i) * H * .006
            im.alpha_composite(s, (int(W * spots[i][0] - s.width / 2), int(H * spots[i][1] - s.height / 2 + bob)))
        if self.title and self.s['title']:
            tl = self.s['title'](W, H, t, self.title)
            if tl is not None: im.alpha_composite(tl)
        return im

def frames(path, vf, W, H, start=0.0, dur=None):
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(start), '-i', path]
    if dur: cmd += ['-t', str(dur)]
    cmd += ['-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE); n = W * H * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n: break
            yield Image.frombytes('RGB', (W, H), b)
    finally:
        p.stdout.close(); p.wait()

def grab(path, vf, W, H, t):
    return next(frames(path, vf, W, H, t, 0.2))

def main():
    ap = argparse.ArgumentParser(description='Vats Style Switch')
    ap.add_argument('input', nargs='?'); ap.add_argument('--style'); ap.add_argument('--start', default='0'); ap.add_argument('--end')
    ap.add_argument('--title'); ap.add_argument('--sticker', action='append'); ap.add_argument('-o', '--out')
    ap.add_argument('--fade', type=float, default=0.3); ap.add_argument('--maxw', type=int, default=1080)
    ap.add_argument('--preview'); ap.add_argument('--sheet'); ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    if a.list:
        for i, (k, v) in enumerate(ST.S.items(), 1): print(f'{i:2d}. {k:14s} {v["desc"]}')
        return
    info = probe(a.input); W, H = out_size(info['w'], info['h'], a.maxw); vf = vfilter(info, W, H)
    start = tsec(a.start); end = tsec(a.end) if a.end else info['dur']
    if a.sheet:
        src = grab(a.input, vf, W, H, start + 0.5); tw = 216; th = int(H * tw / W); cols = 5
        sheet = Image.new('RGB', (tw * cols, (th + 30) * 5), (20, 20, 20)); d = ImageDraw.Draw(sheet)
        for i, k in enumerate(ST.S):
            im = Styler(k, W, H, a.title or k.replace('-', ' ').title()).frame(src, 1.5).convert('RGB').resize((tw, th))
            x, y = (i % cols) * tw, (i // cols) * (th + 30); sheet.paste(im, (x, y)); d.text((x + 6, y + th + 6), f'{i+1}. {k}', fill=(240, 240, 240))
        sheet.save(a.sheet, quality=90); print('sheet:', a.sheet); return
    if not a.style: sys.exit('Pick a style with --style (see --list)')
    stickers = load_stickers(a.sticker, W)
    if a.preview:
        src = grab(a.input, vf, W, H, start + min(1.0, (end - start) / 2))
        Styler(a.style, W, H, a.title, stickers).frame(src, 1.2).convert('RGB').save(a.preview); print('preview:', a.preview); return
    out = a.out or os.path.splitext(a.input)[0] + f'_{ST.get(a.style)}.mp4'
    sty = Styler(a.style, W, H, a.title, stickers); fps = info['fps']
    enc = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', f'{fps:.5f}', '-i', '-']
    if info['audio']: enc += ['-i', a.input, '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '192k']
    enc += ['-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
            '-color_trc', 'bt709', '-movflags', '+faststart', '-shortest', out]
    e = subprocess.Popen(enc, stdin=subprocess.PIPE)
    for i, fr in enumerate(frames(a.input, vf, W, H)):
        t = i / fps
        if start <= t <= end:
            ls = t - start; k = min(1.0, ls / a.fade if a.fade else 1, (end - t) / a.fade if a.fade else 1)
            styled = sty.frame(fr, ls)
            fr = Image.blend(fr.convert('RGBA'), styled, max(0.0, min(1.0, k))) if k < 1 else styled
        e.stdin.write(fr.convert('RGB').tobytes())
        if i % 150 == 0: print(f'  {t:6.1f}s', flush=True)
    e.stdin.close(); e.wait(); print('done:', out)

if __name__ == '__main__':
    main()
