"""Turn a recorded walkthrough into the captioned demo video.

Usage: python demo/build_video.py demo/build demo/flowbridge_demo.mp4
Needs ffmpeg (with libass) on PATH and Pillow. Encodes H.264 (-preset veryfast) with burned-in captions,
a title card and an end card. Captions come from scenes.json written by record_demo.py.
"""
import glob
import json
import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1440, 900
BUILD = sys.argv[1] if len(sys.argv) > 1 else 'demo/build'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'demo/flowbridge_demo.mp4'
FONTS = ['/usr/share/fonts/opentype/inter/Inter-{w}.otf', 'C:/Windows/Fonts/segoeuib.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']


def ts(x):
    x = max(0.0, x); return f'{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}'


def font(size, weight='Bold'):
    for p in FONTS:
        try:
            return ImageFont.truetype(p.format(w=weight), size)
        except OSError:
            continue
    return ImageFont.load_default()


def card(path, lines):
    im = Image.new('RGB', (W, H), '#070A1C'); g = ImageDraw.Draw(im)
    for r in range(600, 0, -6):
        a = int(40 * (1 - r / 600)); g.ellipse([W * 0.68 - r, -r * 0.6, W * 0.68 + r, r * 0.9], fill=(7 + a // 2, 10 + a // 4, 28 + a))
    y = 300
    for text, size, color, weight in lines:
        f = font(size, weight); tw = g.textlength(text, font=f); g.text(((W - tw) / 2, y), text, font=f, fill=color); y += size + 26
    im.save(path)


def run(*args):
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', *args], check=True)


def main():
    meta = json.load(open(os.path.join(BUILD, 'scenes.json'), encoding='utf-8'))
    sc, total = meta['scenes'], meta['total']; start = sc[0]['t'] - 0.5
    ass = ['[Script Info]', 'ScriptType: v4.00+', f'PlayResX: {W}', f'PlayResY: {H}', '', '[V4+ Styles]',
           'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, '
           'ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
           'Style: Cap,Inter,30,&H00FFFFFF,&H00FFFFFF,&H40301C0E,&H40301C0E,1,0,0,0,100,100,0,0,3,14,0,2,120,120,46,1', '',
           '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    for i, s in enumerate(sc):
        a = s['t'] - start; b = (sc[i + 1]['t'] if i + 1 < len(sc) else total) - start - 0.15
        ass.append(f"Dialogue: 0,{ts(a)},{ts(b)},Cap,,0,0,0,,{{\\fad(250,200)}}{s['caption']}")
    cap = os.path.join(BUILD, 'captions.ass'); open(cap, 'w', encoding='utf-8').write('\n'.join(ass) + '\n')
    card(os.path.join(BUILD, 'title.png'), [
        ('FlowBridge AI', 84, '#E8EAF8', 'Bold'), ('Smarter routes. Predictable payments. Fewer financial barriers.', 34, '#C4B5FD', 'Medium'),
        ('Explainable cross-border payment intelligence — research & hackathon prototype', 24, '#8D94B8', 'Regular'),
        ('SIMULATED DATA · FICTIONAL INSTITUTIONS · NOT A PAYMENT SERVICE', 20, '#F59E0B', 'SemiBold')])
    card(os.path.join(BUILD, 'end.png'), [
        ('FlowBridge AI', 64, '#E8EAF8', 'Bold'), ('Synthetic data · Random forest + conformal intervals · Monte Carlo resilience', 26, '#C4B5FD', 'Medium'),
        ('ISO 20022 pacs.008.001.08 checks · World Bank RPW benchmarks (CC BY 4.0) · G20 targets', 24, '#8D94B8', 'Regular'),
        ('Simulation only. Real figures are published aggregates; everything else is fictional.', 22, '#F59E0B', 'SemiBold')])
    video = sorted(glob.glob(os.path.join(BUILD, '*.webm')), key=os.path.getmtime)[-1]
    rec, title, end = (os.path.join(BUILD, n) for n in ('rec.mp4', 'title.mp4', 'end.mp4'))
    enc = ['-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p']
    run('-ss', f'{start:.2f}', '-i', video, '-vf', f"fps=30,scale={W}:{H},ass={cap.replace(os.sep, '/')},fade=t=in:st=0:d=0.6", *enc, '-crf', '22', '-an', rec)
    run('-loop', '1', '-t', '4.5', '-i', os.path.join(BUILD, 'title.png'), '-vf', 'fps=30,format=yuv420p,fade=t=in:st=0:d=0.8,fade=t=out:st=3.8:d=0.7', *enc, '-crf', '20', title)
    run('-loop', '1', '-t', '5', '-i', os.path.join(BUILD, 'end.png'), '-vf', 'fps=30,format=yuv420p,fade=t=in:st=0:d=0.8,fade=t=out:st=4.2:d=0.8', *enc, '-crf', '20', end)
    lst = os.path.join(BUILD, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{os.path.abspath(p).replace(os.sep, '/')}'\n" for p in (title, rec, end)))
    run('-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', '-movflags', '+faststart', OUT)
    print('wrote', OUT)


if __name__ == '__main__':
    main()
