---
name: 3d-video-ad
description: Make a short 3D video ad (product spin, logo reveal, brand promo) with free tools — Blender (headless, Python-scripted) + FFmpeg, optionally Three.js. Use whenever the user asks for a 3D ad, 3D product video, logo animation, or "اعلان ثلاثي الابعاد".
---

# 3D video ad with free tools

## 1. Install (cloud containers are ephemeral — check first)
```bash
which blender ffmpeg || (apt-get update -qq && DEBIAN_FRONTEND=noninteractive \
  apt-get install -y -qq blender ffmpeg libegl1 libegl-mesa0 libgl1-mesa-dri)
```
Optional for browser-based 3D: `npm i three@0.170.0` in a scratch dir.

## 2. Render with the template
```bash
blender -b -P .claude/skills/3d-video-ad/scripts/ad_template.py -- \
  --title "BRAND" --subtitle "Tagline" --model path/to/model.stl \
  --color 1,0.45,0.05 --bg 0.02,0.02,0.05 \
  --seconds 6 --fps 30 --res 1920x1080 --samples 32 --out /path/frames
ffmpeg -y -framerate 30 -i /path/frames/f_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 18 ad.mp4
```
- `--model` accepts STL / OBJ / GLB / GLTF / FBX; omit it for a placeholder bevelled cube.
- Vertical (Reels/TikTok): `--res 1080x1920`. Square: `--res 1080x1080`.
- The template gives: spinning + floating hero object, reflective floor, 3-point area lights,
  emissive pop-in title/subtitle, slow camera push-in. Edit the script for custom scenes.

## 3. Gotchas (learned the hard way)
- Blender aborts without `libEGL.so.1` → install `libegl1 libegl-mesa0 libgl1-mesa-dri`.
- No GPU: use **Cycles on CPU**; Workbench/Eevee need a GL context.
- Distro Blender has no OpenImageDenoise → `scene.cycles.use_denoising = False`
  (compensate with more samples).
- Don't `transform_apply` on imported meshes (multi-user mesh error) — just set scale.
- Speed reference: 3 s, 640x360, 12 samples ≈ 1 min on CPU. Draft small, then render final.
- Arabic text: Blender's default font lacks Arabic shaping — load an Arabic TTF with
  `bpy.data.fonts.load(path)` and pre-shape the string (e.g. `arabic_reshaper` + `python-bidi`),
  or overlay Arabic text in FFmpeg/HTML instead.

## 4. Audio
- Voice-over / music / SFX: ElevenLabs (api.elevenlabs.io is proxy-authenticated here).
- Mix: `ffmpeg -i ad.mp4 -i audio.mp3 -c:v copy -c:a aac -shortest ad_final.mp4`

## 5. Workflow
1. Ask for: product/logo file or description, brand colours, text, duration, aspect ratio.
2. Render a low-res draft, send it, get feedback.
3. Render final, add audio, deliver MP4 via SendUserFile.
