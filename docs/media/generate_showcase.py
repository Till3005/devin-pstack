#!/usr/bin/env python3
"""Premium motion identity for devin-pstack v1.2.0 — editorial typographic system."""
import math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1920, 1080, 24
OUT = '/tmp/pstk-anim/frames'
os.makedirs(OUT, exist_ok=True)

BG = (10, 10, 10)
PAPER = (242, 240, 234)      # warm off-white
INK_DIM = (120, 118, 112)
ACCENT = (232, 165, 86)      # poteto warm amber
GREEN = (98, 210, 130)
MONO_FALLBACK = '/System/Library/Fonts/Menlo.ttc'
SF = '/System/Library/Fonts/SFNS.ttf'

def sf(sz, light=False):
    # SFNS.ttf is a single weight; simulate lightness via thinner rendering (use as-is)
    return ImageFont.truetype(SF, sz)

def mono(sz):
    return ImageFont.truetype(MONO_FALLBACK, sz)

def ease_out_cubic(t): return 1 - (1 - t) ** 3
def ease_in_out(t): return t * t * (3 - 2 * t)
def clamp(t, a=0.0, b=1.0): return max(a, min(b, t))

# load mascots/logos once
mascot = Image.open('/Users/till3005/devin pstack/repo/assets/logo.png').convert('RGBA')
devin_mark = Image.open('/Applications/Devin.app/Contents/Resources/Devin.default.png').convert('RGBA')

def grain_layer():
    import random
    random.seed(7)
    g = Image.new('L', (W // 4, H // 4), 0)
    g.putdata([random.randint(0, 22) for _ in range((W // 4) * (H // 4))])
    return g.resize((W, H), Image.NEAREST)
GRAIN = grain_layer()

def base_frame():
    img = Image.new('RGB', (W, H), BG)
    return img, ImageDraw.Draw(img)

def finish(img, frame_no):
    # subtle vignette + grain
    img = img.convert('RGB')
    img = Image.blend(img, Image.merge('RGB', (GRAIN, GRAIN, GRAIN)).point(lambda x: x), 0.05)
    return img

def draw_tracked(d, xy, text, font, fill, tracking=0):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        x += d.textlength(ch, font=font) + tracking
    return x

def alpha_paste(canvas, overlay_img, pos, alpha):
    if alpha <= 0: return
    o = overlay_img.copy()
    r, g, b, a = o.split()
    a = a.point(lambda v: int(v * clamp(alpha)))
    o.putalpha(a)
    canvas.paste(o, pos, o)

def text_block(d, x, y, text, font, fill, alpha=1.0, rise=0):
    # draw onto RGBA overlay for alpha control
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.text((x, y + (1 - alpha) * rise if rise else y), text, font=font, fill=fill + (int(255 * clamp(alpha)),) if len(fill) == 3 else fill)
    return ov

# ---------- scene timeline ----------
TOTAL = int(27.5 * FPS)

def render(n):
    t = n / FPS
    img, d = base_frame()

    # ===== SCENE 1 (0–5.5s): identity =====
    if t < 6.2:
        # mono label tracked out
        a1 = clamp((t - 0.4) / 0.9)
        if a1 > 0:
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            x = 140
            f = mono(26)
            for ch in 'A  P L U G I N  F O R  D E V I N':
                od.text((x, 340), ch, font=f, fill=INK_DIM + (int(200 * a1),))
                x += od.textlength(ch, font=f) + 10
            img.paste(ov, (0, 0), ov)
        # giant wordmark, rising
        a2 = clamp((t - 1.0) / 1.2)
        if a2 > 0:
            e = ease_out_cubic(a2)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            fbig = sf(150)
            od.text((136, 420 + (1 - e) * 40), 'devin-pstack', font=fbig, fill=PAPER + (int(255 * e),))
            img.paste(ov, (0, 0), ov)
        # hairline rule grows
        a3 = clamp((t - 1.8) / 0.8)
        if a3 > 0:
            w_line = int(1060 * ease_out_cubic(a3))
            d.line([(140, 660), (140 + w_line, 660)], fill=(60, 58, 55), width=2)
        # subtitle
        a4 = clamp((t - 2.2) / 0.9)
        if a4 > 0:
            e = ease_out_cubic(a4)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.text((142, 700 + (1 - e) * 24), 'The pstack workflow, re-derived — native to Devin.', font=sf(44), fill=INK_DIM + (int(255 * e),))
            img.paste(ov, (0, 0), ov)
        # mascot enters from right edge, slight settle scale
        am = clamp((t - 1.4) / 1.3)
        if am > 0:
            e = ease_out_cubic(am)
            size = int(520 * (0.96 + 0.04 * e))
            m = mascot.resize((size, size), Image.LANCZOS)
            mx = W - 140 - size + int((1 - e) * 120)
            my = 300
            alpha_paste(img, m, (mx, my), e)
        # fade out of scene
        if t > 5.4:
            fade = clamp((t - 5.4) / 0.8)
            d.rectangle([0, 0, W, H], fill=(10, 10, 10), outline=None)
            # simpler: black overlay handled by alpha blend below
            img = Image.blend(img, Image.new('RGB', (W, H), BG), fade)

    # ===== SCENE 2 (6.2–11.5s): editorial kinetic lines =====
    if 6.2 <= t < 12.2:
        lt = t - 6.2
        lines = [
            ('62', 'skills, ported and re-derived'),
            ('4', 'surfaces — desktop, cli, unattended, cloud'),
            ('1', 'afternoon of verification'),
        ]
        y = 300
        for i, (num, rest) in enumerate(lines):
            start = 0.4 + i * 1.1
            a = clamp((lt - start) / 0.9)
            if a <= 0: continue
            e = ease_out_cubic(a)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            rise = (1 - e) * 36
            od.text((140, y + rise), num, font=sf(110), fill=ACCENT + (int(255 * e),))
            nx = 140 + od.textlength(num, font=sf(110)) + 40
            od.text((nx, y + 34 + rise), rest, font=sf(52), fill=PAPER + (int(230 * e),))
            img.paste(ov, (0, 0), ov)
            y += 190
        # corner mono tag
        f = mono(22)
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).text((140, 940), 'INDEX / 01 — SCALE OF THE PORT', font=f, fill=INK_DIM + (160,))
        img.paste(ov, (0, 0), ov)
        if t > 11.4:
            img = Image.blend(img, Image.new('RGB', (W, H), BG), clamp((t - 11.4) / 0.8))

    # ===== SCENE 3 (12.2–18.5s): the terminal crown =====
    if 12.2 <= t < 19.2:
        lt = t - 12.2
        # window frame
        wx, wy, ww, wh = 240, 200, 1440, 640
        a = clamp(lt / 0.7)
        e = ease_out_cubic(a)
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        alpha = int(255 * e)
        od.rounded_rectangle([wx, wy, wx + ww, wy + wh], radius=14, fill=(16, 16, 17, alpha), outline=(48, 46, 44, alpha), width=2)
        od.ellipse([wx + 26, wy + 22, wx + 40, wy + 36], fill=(64, 62, 60, alpha))
        od.ellipse([wx + 50, wy + 22, wx + 64, wy + 36], fill=(64, 62, 60, alpha))
        od.ellipse([wx + 74, wy + 22, wx + 88, wy + 36], fill=(64, 62, 60, alpha))
        img.paste(ov, (0, 0), ov)
        # typed lines
        f = mono(30)
        term_lines = [
            ('$ local_schedule.py install --name crown --workspace . --prompt wake …', PAPER, 0.7),
            ('  installed · launchd job registered', INK_DIM, 1.9),
            ('$ # 19.4 seconds later', INK_DIM, 2.9),
            ('  session woke · model executed · file written', PAPER, 3.8),
            ('✓ LAUNCHD-E2E-OK', GREEN, 4.9),
        ]
        ty = wy + 80
        for text, color, start in term_lines:
            la = clamp((lt - start) / 0.25)
            if la <= 0:
                ty += 78
                continue
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            if text.startswith('$'):
                # typewriter
                full = text
                chars = int(len(full) * clamp((lt - start) / 1.1))
                od.text((wx + 48, ty), full[:chars], font=f, fill=color + (235,))
            else:
                od.text((wx + 48, ty), text, font=f, fill=color + (int(255 * la),))
            img.paste(ov, (0, 0), ov)
            ty += 78
        # cursor blink
        if int(lt * 2.4) % 2 == 0 and lt < 5.6:
            d.rectangle([wx + 48, ty - 66, wx + 66, ty - 30], fill=(PAPER[0], PAPER[1], PAPER[2]))
        # caption
        cap_a = clamp((lt - 5.2) / 0.8)
        if cap_a > 0:
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.text((140, 930), 'UNATTENDED, ON A LAPTOP — NO CLOUD CONTROL PLANE', font=mono(22), fill=INK_DIM + (int(200 * cap_a),))
            img.paste(ov, (0, 0), ov)
        if t > 18.4:
            img = Image.blend(img, Image.new('RGB', (W, H), BG), clamp((t - 18.4) / 0.8))

    # ===== SCENE 4 (19.2–24.5s): stats with hairlines =====
    if 19.2 <= t < 25.2:
        lt = t - 19.2
        stats = [('6/6', 'surfaces verified'), ('9/9', 'mappings tested'), ('0', 'cloud dependency locally')]
        col_w = 520
        x0 = 140
        a0 = clamp(lt / 0.6)
        if a0 > 0:
            d.line([(140, 300), (140 + int(1640 * ease_out_cubic(a0)), 300)], fill=(52, 50, 48), width=2)
        for i, (big, small) in enumerate(stats):
            start = 0.5 + i * 0.9
            aa = clamp((lt - start) / 0.9)
            if aa <= 0: continue
            e = ease_out_cubic(aa)
            x = x0 + i * (col_w + 40)
            rise = (1 - e) * 30
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            color = ACCENT if i < 2 else GREEN
            od.text((x, 380 + rise), big, font=sf(120), fill=color + (int(255 * e),))
            od.text((x + 4, 540 + rise), small, font=sf(36), fill=INK_DIM + (int(255 * e),))
            img.paste(ov, (0, 0), ov)
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).text((140, 940), 'INDEX / 02 — VERIFICATION MATRIX, docs/harness', font=mono(22), fill=INK_DIM + (150,))
        img.paste(ov, (0, 0), ov)
        if t > 24.4:
            img = Image.blend(img, Image.new('RGB', (W, H), BG), clamp((t - 24.4) / 0.8))

    # ===== SCENE 5 (25.2–27.5s): end card =====
    if t >= 25.2:
        lt = t - 25.2
        # mascot center-left, devin mark, wordmark
        am = clamp(lt / 0.9)
        e = ease_out_cubic(am)
        size = int(300 * (0.97 + 0.03 * e))
        m = mascot.resize((size, size), Image.LANCZOS)
        alpha_paste(img, m, (140, 360), e)
        # devin mark small
        dm_size = 88
        dm = devin_mark.resize((dm_size, dm_size), Image.LANCZOS)
        alpha_paste(img, dm, (140 + size + 30, 380), e)
        a2 = clamp((lt - 0.4) / 0.9)
        if a2 > 0:
            e2 = ease_out_cubic(a2)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.text((140 + size + 30, 480 + (1 - e2) * 20), 'devin-pstack', font=sf(84), fill=PAPER + (int(255 * e2),))
            img.paste(ov, (0, 0), ov)
        a3 = clamp((lt - 0.9) / 0.9)
        if a3 > 0:
            e3 = ease_out_cubic(a3)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.text((140 + size + 34, 620), 'v1.2.0 — the verified release', font=mono(30), fill=ACCENT + (int(255 * e3),))
            od.text((140 + size + 34, 680), 'github.com/Till3005/devin-pstack', font=mono(30), fill=INK_DIM + (int(255 * e3),))
            img.paste(ov, (0, 0), ov)

    return finish(img, n)

# render loop
start_frame = int(os.environ.get('START', '0'))
end_frame = int(os.environ.get('END', str(TOTAL)))
for n in range(start_frame, end_frame):
    img = render(n)
    img.save(f'{OUT}/f{n:04d}.png')
    if n % 48 == 0:
        print('frame', n, '/', TOTAL, flush=True)
print('done')
