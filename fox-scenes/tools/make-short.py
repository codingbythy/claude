#!/usr/bin/env python3
"""Makes a vertical YouTube Short (1080x1920, looping seamlessly) from a built long video: a 9:16 window onto the scene, a
hook line at the top, and "Full 3 hours" with an arrow pointing down at the related-video link YouTube shows under the
channel name.

Usage: make-short.py <long-video.mp4> <out.mp4> --x <centre, layout px 0-1280> --hook "line one|line two" [--at 60] [--seconds 24] [--hours 3]

The Short is cut from <at> seconds in (well after the opening) and its last second is blended into its first, so when YouTube
replays it the join cannot be seen or heard.
"""
import base64, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
src, out = argv[0], argv[1]
cx, at, secs, hours = float(opt('--x')), float(opt('--at', 60)), float(opt('--seconds', 24)), opt('--hours', '3')
hook = opt('--hook').split('|')
X = 1.0                                                                   # seconds blended from the end into the start

# the source is 16:9; a 9:16 window of its full height, centred on cx (layout pixels of a 1280-wide frame)
W, H = map(int, subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0:s=x', src],
                               capture_output=True, text=True).stdout.strip().split('x'))
cw = round(H * 9 / 16 / 2) * 2; x0 = int(min(max(cx * W / 1280 - cw / 2, 0), W - cw)) // 2 * 2

# the words, drawn once as a transparent picture in the thumbnails' typeface
font = base64.b64encode(open(f'{HERE}/fonts/Anton-Regular.woff2', 'rb').read()).decode()
lines = ''.join(f'<div>{h}</div>' for h in hook)
html = f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: Anton; src: url(data:font/woff2;base64,{font}) format('woff2'); }}
html, body {{ margin: 0; width: 1080px; height: 1920px; background: transparent; }}
#top {{ position: absolute; top: 210px; left: 60px; right: 60px; text-align: center; font: 92px/1.08 Anton, sans-serif; color: #fff7e6; text-transform: uppercase;
       text-shadow: 0 0 22px rgba(0,0,0,.9), 0 6px 0 rgba(0,0,0,.7); -webkit-text-stroke: 4px rgba(10,6,4,.85); paint-order: stroke fill; }}
#top div:nth-child(2) {{ color: #ffcf70; }}
#cue {{ position: absolute; top: 1290px; left: 0; right: 0; text-align: center; font: 64px/1 Anton, sans-serif; color: #fff7e6; letter-spacing: .02em;
       text-shadow: 0 0 18px rgba(0,0,0,.95), 0 4px 0 rgba(0,0,0,.7); -webkit-text-stroke: 3px rgba(10,6,4,.85); paint-order: stroke fill; }}
#cue span {{ display: block; font-size: 84px; margin-top: 4px; }}
</style></head><body><div id="top">{lines}</div><div id="cue">FULL {hours} HOURS<span>&darr;</span></div></body></html>"""
tmp = tempfile.mkdtemp(); open(f'{tmp}/t.html', 'w').write(html)
js = f"""const {{ chromium }} = require('playwright');
(async () => {{ const b = await chromium.launch(), p = await b.newPage({{ viewport: {{ width: 1080, height: 1920 }} }});
  await p.goto('file://{tmp}/t.html'); await p.evaluate(() => document.fonts.ready);
  if (!(await p.evaluate(() => document.fonts.check('92px Anton')))) throw new Error('font did not load');
  await p.screenshot({{ path: '{tmp}/text.png', omitBackground: true }}); await b.close(); }})();"""
open(f'{tmp}/t.js', 'w').write(js); subprocess.run(['node', f'{tmp}/t.js'], check=True)

L = secs + X
graph = (f"[0:v]crop={cw}:{H}:{x0}:0,scale=1080:1920:flags=neighbor,fps=30,split=3[a][b][c];"
         f"[a]trim=0:{X},setpts=PTS-STARTPTS[head];[b]trim={X}:{secs},setpts=PTS-STARTPTS[mid];[c]trim={secs}:{L},setpts=PTS-STARTPTS[tail];"
         f"[tail][head]xfade=transition=fade:duration={X}:offset=0[xf];[mid][xf]concat=n=2:v=1[v0];[v0][1:v]overlay=0:0,format=yuv420p[v];"
         f"[0:a]asplit=3[p][q][r];[p]atrim=0:{X},asetpts=PTS-STARTPTS[ah];[q]atrim={X}:{secs},asetpts=PTS-STARTPTS[am];[r]atrim={secs}:{L},asetpts=PTS-STARTPTS[at];"
         f"[at][ah]acrossfade=d={X}:c1=qsin:c2=qsin[ax];[am][ax]concat=n=2:v=0:a=1[aud]")
subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-ss', str(at), '-t', str(L), '-i', src, '-loop', '1', '-i', f'{tmp}/text.png', '-filter_complex', graph,
                '-map', '[v]', '-map', '[aud]', '-t', str(secs), '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-r', '30', '-c:a', 'aac', '-b:a', '256k',
                '-movflags', '+faststart', out], check=True)
print(f'{out}: {secs:g} s, 1080x1920, window x {x0}-{x0 + cw} of {W}')
