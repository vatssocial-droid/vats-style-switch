---
name: vats-style-switch
description: Restyle any part of a Reel or video (from second X to second Y) in one of 25 design styles — Cyberpunk, Pop Art, Warli, Madhubani, Truck Art, Film Poster and more — with colour grade, borders, moving elements and an optional title. Use when someone asks to change the look, feel, style or mood of a video section, or types /vats-style-switch.
---

# Vats Style Switch

Turn any part of a video into one of 25 design styles. The person stays in focus; the style changes the colour, frame, moving elements around the edges and the title. Made by Vaibhav Vats (@vatsgrowth).

## What to ask for (only if missing)
1. The video file.
2. The style (any of the 25 below; if unsure, show `assets/all-25-styles.jpg` or make a fresh sheet on their own video, step 2).
3. Start and end time (seconds like `5`, or `0:05`). Default: the whole video.
4. Optional: a short title (2–3 words works best, e.g. "Diwali Sale"), and up to 3 sticker images (PNG with transparency, or on a plain white background).

## Steps
1. Check tools: `ffmpeg -version` and `python3 -c "import numpy, PIL"`. Install if missing: `pip install numpy pillow` (add `--break-system-packages` if pip asks).
2. If they haven't picked a style, make a sheet of all 25 on their own frame and show it:
   `python3 scripts/style_switch.py VIDEO --sheet styles_sheet.jpg --start 3`
3. Make one test frame first and show it:
   `python3 scripts/style_switch.py VIDEO --style STYLE --start X --end Y --title "TITLE" --preview preview.png`
4. After they're happy, render:
   `python3 scripts/style_switch.py VIDEO --style STYLE --start X --end Y --title "TITLE" [--sticker a.png] -o OUTPUT.mp4`
5. Check the result (duration, a few frames), then give them the file.

Notes
- The original audio is kept. Phone HDR footage is converted automatically so it doesn't look washed out.
- Output is capped at 1080 px wide (`--maxw` to change). The style fades in and out over 0.3 s (`--fade`).
- Several sections in different styles: run the command again on the output, one section at a time.
- `--list` prints all styles with a one-line description.

## The 25 styles
cyberpunk · pop-art · ukiyo-e · y2k · brutalism · claymorphism · art-deco · blueprint · collage · neon-noir · minimalism · duotone · isometric-3d · paper-cut · swiss-style · vaporwave · editorial · glassmorphism · bauhaus · risograph · **desi:** madhubani · warli · truck-art · kalighat · film-poster

## Tips for good results
- Keep the face roughly in the centre: elements live on the edges and top/bottom bands.
- Titles sit near the top (below Instagram's header). Keep them short.
- For a full "feel change", pair the style with matching music and one sticker or character made with AI in the same style.
