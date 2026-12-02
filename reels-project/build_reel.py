#!/usr/bin/env python3
"""
بناء ريلز سينمائي 9:16 من 13 لقطة + ترجمة عربية سطر بسطر — كله مجاني (FFmpeg + Python).

المصدر الوحيد للتوقيتات هو shots.json، ومنه يطلع:
  - poem.ass / poem.srt   (ترجمة عربية بتوقيت مطابق للمونتاج)
  - shot-list.md          (جدول اللقطات مع البرومبتات الجاهزة)
  - reel.mp4              (المونتاج: Ken Burns للصور، والمقاطع تنحط مثل ما هي)

الاستخدام:
  python3 build_reel.py                 # يبني من الملفات الموجودة في media/
  python3 build_reel.py --placeholders  # يسوي صور تجريبية للّقطات الناقصة (للتجربة)
  python3 build_reel.py --audio voice.m4a --music music.mp3
  python3 build_reel.py --docs-only     # بس الترجمة والجدول، بدون فيديو

ضع ملفاتك في media/ بأسماء 01.png ... 13.png، أو 04.mp4 للقطات المتحركة من Flow
(الفيديو يتقدّم على الصورة إذا الاثنين موجودين).
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
W, H, FPS = 1080, 1920, 30
STYLE_LOCK = ("Style: semi-realistic cinematic digital painting, painterly brush texture, warm golden-hour "
              "sunset light, soft volumetric god rays through haze, warm brown and amber color palette, gentle "
              "film grain, shallow depth of field with creamy background bokeh, nostalgic and melancholic mood, "
              "Iraqi setting, vertical 9:16 composition, high detail on faces, no text, no watermark, no logos.")
MOTION_BASE = ("Slow cinematic push-in, subtle parallax between foreground and background, gentle wind moving "
               "leaves and fabric, soft drifting haze and dust particles in the light rays, natural blinking and "
               "very subtle breathing, the character's face stays consistent and stable, no sudden movement, no "
               "camera shake, no morphing, 24fps film look.")
MAN_SHOTS = {"1", "2", "3", "4", "6", "8", "12"}
VIDEO_EXT = (".mp4", ".mov", ".webm", ".mkv")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")


# ---------------------------------------------------------------- timeline
def load():
    data = json.loads((ROOT / "shots.json").read_text(encoding="utf-8"))
    order, t = [], 0.0
    for li, line in enumerate(data["lines"]):
        start = t
        for sid in line["shots"]:
            sid = str(sid)
            order.append({"id": sid, "line": li, "start": t, **data["shots"][sid]})
            t += data["shots"][sid]["dur"]
        line["start"], line["end"] = start, t
    data["order"], data["poem_end"] = order, t
    ids = [o["id"] for o in order]
    missing = set(data["shots"]) - set(ids)
    if missing or len(ids) != len(set(ids)):
        sys.exit(f"shots.json: كل لقطة لازم تنذكر مرة وحدة بالضبط (ناقص: {sorted(missing)})")
    return data


def ts_ass(s):
    cs = round(s * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def ts_srt(s):
    ms = round(s * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


# ---------------------------------------------------------------- docs
def write_subs(data, font):
    RLM = "‏"
    margin_v = int(H * 0.20)  # فوق أزرار إنستغرام
    y_end, y_start = H - margin_v, H - margin_v + 24
    ass = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
        "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding",
        # ظل خفيف (~35% شفافية) بدل الإطار
        f"Style: Poem,{font},78,&H00FFFFFF,&H00FFFFFF,&H00000000,&H5A000000,1,0,0,0,100,100,0,0,1,0,3,2,"
        f"80,80,{margin_v},178",
        f"Style: Handle,{font},54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,"
        "40,40,0,178",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    srt = []
    for i, line in enumerate(data["lines"], 1):
        a, b = line["start"] + 0.10, line["end"] - 0.05
        move = f"\\move({W // 2},{y_start},{W // 2},{y_end},0,300)"
        ass.append(f"Dialogue: 0,{ts_ass(a)},{ts_ass(b)},Poem,,0,0,0,,{{\\fad(300,250){move}}}{line['text']}")
        srt += [str(i), f"{ts_srt(a)} --> {ts_srt(b)}", RLM + line["text"], ""]
    e0 = data["poem_end"]
    ass.append(f"Dialogue: 0,{ts_ass(e0 + 0.15)},{ts_ass(e0 + data['end_card'])},Handle,,0,0,0,,"
               f"{{\\fad(250,0)}}{data['handle']}")
    (ROOT / "poem.ass").write_text("\n".join(ass) + "\n", encoding="utf-8-sig")
    (ROOT / "poem.srt").write_text("\n".join(srt), encoding="utf-8-sig")


def write_shot_list(data):
    total = data["poem_end"] + data["end_card"]
    ai = sum(1 for o in data["order"] if o["method"] == "AI")
    out = [f"# جدول اللقطات — {data['title']}", "",
           f"المدة الكلية ≈ {total:.1f} ثانية ({len(data['order'])} لقطة + شاشة نهاية {data['end_card']} ث). "
           f"لقطات تتحرك بالذكاء الاصطناعي: {ai} — والباقي Ken Burns مجاني.", "",
           "> هذا الملف ينولد تلقائياً من `shots.json`. عدّل هناك وشغّل `python3 build_reel.py --docs-only`.", "",
           "| # بالمونتاج | ملف | من–إلى (ث) | سطر الشعر | المشهد | اللقطة | الطريقة | حركة الكاميرا |",
           "|---|---|---|---|---|---|---|---|"]
    for n, o in enumerate(data["order"], 1):
        line = data["lines"][o["line"]]["text"]
        method = "🎬 AI (Flow)" if o["method"] == "AI" else "🖼️ Ken Burns"
        out.append(f"| {n} | `{int(o['id']):02d}` | {o['start']:.1f}–{o['start'] + o['dur']:.1f} | {line} | "
                   f"{o['scene']} | {o['shot']} | {method} | {o['move']} |")
    out += ["", "## البرومبتات الجاهزة (انسخ والصق)", "",
            "ارفع ورقة الشخصية كمرجع وية كل لقطة بيها الرجل. اللقطات اللي بيها الزوجة/الأم/الأب: ارفع ورقتهم هم هم.", ""]
    for o in sorted(data["order"], key=lambda o: int(o["id"])):
        if o["id"] in MAN_SHOTS:
            img = ("Using the reference image, the same man (glasses, short black beard, dark charcoal thobe) — "
                   f"keep his face identical. Scene: {o['scene']}. Camera: {o['shot']}. {STYLE_LOCK}")
        else:
            img = f"Scene: {o['scene']}. Camera: {o['shot']}. {STYLE_LOCK}"
        out += [f"### لقطة {int(o['id']):02d} — {o['shot']} ({'AI' if o['method'] == 'AI' else 'Ken Burns'})",
                "صورة:", "```", img, "```"]
        if o["method"] == "AI":
            out += ["حركة (Flow / Veo 3.1 Lite، 4 ثواني تكفي):", "```",
                    f"{o['motion']}. {MOTION_BASE}", "```"]
        out.append("")
    (ROOT / "shot-list.md").write_text("\n".join(out), encoding="utf-8")


# ---------------------------------------------------------------- placeholders
def make_placeholders(data):
    from PIL import Image, ImageDraw, ImageFont
    media = ROOT / "media"
    media.mkdir(exist_ok=True)
    try:
        f_big = ImageFont.truetype("DejaVuSans-Bold.ttf", 140)
        f_small = ImageFont.truetype("DejaVuSans.ttf", 44)
    except OSError:
        f_big = f_small = ImageFont.load_default()
    for o in data["order"]:
        if find_media(o["id"]):
            continue
        img = Image.new("RGB", (W, H))
        px = img.load()
        hue = int(o["id"]) * 7
        for y in range(H):  # تدرج غروب دافئ
            t = y / H
            r, g, b = int(250 - 120 * t), int(170 - 110 * t + hue % 30), int(80 - 50 * t)
            for x in range(W):
                px[x, y] = (r, max(g, 0), max(b, 0))
        d = ImageDraw.Draw(img)
        for k in range(0, W, 90):  # خطوط حتى تبين حركة الكاميرا
            d.line([(k, 0), (k + 300, H)], fill=(255, 220, 160), width=2)
        d.ellipse([W / 2 - 160, H * 0.30 - 160, W / 2 + 160, H * 0.30 + 160], fill=(255, 210, 120))
        d.text((W / 2, H * 0.45), f"{int(o['id']):02d}", font=f_big, fill="white", anchor="mm")
        words, rows, row = o["scene"].split(), [], ""
        for w_ in words:
            if len(row) + len(w_) > 34:
                rows.append(row)
                row = ""
            row += w_ + " "
        rows.append(row)
        for i, r in enumerate(rows):
            d.text((W / 2, H * 0.53 + i * 58), r.strip(), font=f_small, fill="white", anchor="mm")
        d.text((W / 2, H * 0.53 + len(rows) * 58 + 40), f"[{o['method']} · {o['move']}]", font=f_small,
               fill=(255, 235, 200), anchor="mm")
        img.save(media / f"{int(o['id']):02d}.png")
    print("✓ placeholders in media/")


# ---------------------------------------------------------------- video
def find_media(sid):
    base = ROOT / "media" / f"{int(sid):02d}"
    for ext in VIDEO_EXT + IMAGE_EXT:
        if base.with_suffix(ext).exists():
            return base.with_suffix(ext)
    return None


def kenburns(move, frames):
    p = f"(on/{max(frames - 1, 1)})"
    e = f"(0.5-0.5*cos(PI*{p}))"  # ease in-out
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    return {
        "push_in":   (f"1+0.10*{e}", cx, cy),
        "pull_out":  (f"1.10-0.10*{e}", cx, cy),
        "pan_right": ("1.08", f"(iw-iw/zoom)*{e}", cy),
        "pan_left":  ("1.08", f"(iw-iw/zoom)*(1-{e})", cy),
        "tilt_up":   ("1.08", cx, f"(ih-ih/zoom)*(1-{e})"),
    }[move]


def build(data, audio, music, out):
    xf, order = data["crossfade"], data["order"]
    inputs, chains = [], []
    cover = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    for i, o in enumerate(order):
        src = find_media(o["id"])
        if not src:
            sys.exit(f"ناقص media/{int(o['id']):02d}.png (أو mp4). شغّل --placeholders للتجربة.")
        clip = o["dur"] + xf  # كل لقطة أطول بمقدار الـcrossfade حتى يظل التوقيت الظاهر مضبوط
        if src.suffix.lower() in VIDEO_EXT:
            inputs += ["-i", str(src)]
            chains.append(f"[{i}:v]{cover},fps={FPS},setsar=1,tpad=stop_mode=clone:stop_duration={clip},"
                          f"trim=0:{clip:.3f},setpts=PTS-STARTPTS,eq=saturation=1.05[v{i}]")
        else:
            frames = round(clip * FPS)
            z, x, y = kenburns(o["move"], frames)
            inputs += ["-i", str(src)]
            # تكبير ×2 قبل zoompan حتى ما يرجف (jitter)
            chains.append(f"[{i}:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,"
                          f"crop={W * 2}:{H * 2},zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={W}x{H}:fps={FPS},"
                          f"setsar=1,trim=0:{clip:.3f},setpts=PTS-STARTPTS[v{i}]")
    n = len(order)
    end_dur = data["end_card"]
    inputs += ["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={FPS}:d={end_dur + xf}"]
    chains.append(f"[{n}:v]setsar=1,format=yuv420p[v{n}]")
    for i in range(n + 1):
        chains[i] = chains[i].replace(f"[v{i}]", f",format=yuv420p[v{i}]") if i < n else chains[i]
    prev, t = "v0", 0.0
    for i in range(1, n + 1):
        t += order[i - 1]["dur"]
        lab = f"x{i}"
        chains.append(f"[{prev}][v{i}]xfade=transition=fade:duration={xf}:offset={t:.3f}[{lab}]")
        prev = lab
    total = data["poem_end"] + end_dur
    # تدرج لوني دافئ موحد + حبيبات فيلم خفيفة + الترجمة
    chains.append(f"[{prev}]colorbalance=rs=0.04:gs=0.01:bs=-0.04,noise=alls=6:allf=t,"
                  f"ass=poem.ass:fontsdir=fonts,trim=0:{total:.3f},format=yuv420p[vout]")

    amaps = []
    k = n + 1
    if audio:
        inputs += ["-i", str(audio)]
        chains.append(f"[{k}:a]aresample=48000,atrim=0:{total:.3f},volume=1.0[voice]")
        amaps.append("[voice]")
        k += 1
    if music:
        inputs += ["-i", str(music)]
        vol = 0.25 if audio else 0.8  # الموسيقى تنزل تحت الصوت
        chains.append(f"[{k}:a]aresample=48000,atrim=0:{total:.3f},volume={vol}[mus]")
        amaps.append("[mus]")
    if amaps:
        mix = (f"{''.join(amaps)}amix=inputs={len(amaps)}:normalize=0" if len(amaps) > 1
               else f"{amaps[0]}anull")
        chains.append(f"{mix},apad,atrim=0:{total:.3f},afade=t=in:d=0.4,"
                      f"afade=t=out:st={total - 1.2:.3f}:d=1.2[aout]")

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-stats_period", "2", "-stats", *inputs,
           "-filter_complex", ";".join(chains), "-map", "[vout]"]
    if amaps:
        cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, cwd=ROOT, check=True)
    print(f"✓ {out}  ({total:.1f}s, {W}x{H}, {FPS}fps)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--placeholders", action="store_true")
    ap.add_argument("--docs-only", action="store_true")
    ap.add_argument("--audio", help="تسجيل الإلقاء بصوتك")
    ap.add_argument("--music", help="موسيقى خلفية (Pixabay)")
    ap.add_argument("--font", default="Noto Naskh Arabic", help="اسم الخط (Cairo / Tajawal / Noto Naskh Arabic)")
    ap.add_argument("--out", default="reel.mp4")
    a = ap.parse_args()
    data = load()
    (ROOT / "fonts").mkdir(exist_ok=True)
    write_subs(data, a.font)
    write_shot_list(data)
    print("✓ poem.ass, poem.srt, shot-list.md")
    if a.docs_only:
        return
    if not shutil.which("ffmpeg"):
        sys.exit("FFmpeg مو منصّب")
    if a.placeholders:
        make_placeholders(data)
    build(data, a.audio, a.music, ROOT / a.out)


if __name__ == "__main__":
    main()
