# Vats Style Switch

Restyle any part of your Reel in one of 25 design styles — colour grade, borders, moving elements and a title — with one command in Claude.

By **Vaibhav Vats** · [@vatsgrowth](https://instagram.com/vatsgrowth)

![All 25 styles](assets/all-25-styles.jpg)

## Use it
Add the skill to Claude, attach your video and say:
> Switch 0:05 to 0:12 of my Reel to Warli style with the title "Diwali Sale"

Or run it yourself (needs Python 3, numpy, Pillow and ffmpeg):
```
python3 scripts/style_switch.py reel.mp4 --style warli --start 5 --end 12 --title "Diwali Sale" -o reel_warli.mp4
```

## Styles
Cyberpunk, Pop Art, Ukiyo-e, Y2K, Brutalism, Claymorphism, Art Deco, Blueprint, Collage, Neon Noir, Minimalism, Duotone, Isometric 3D, Paper Cut, Swiss Style, Vaporwave, Editorial, Glassmorphism, Bauhaus, Risograph, and 5 Indian styles: Madhubani, Warli, Truck Art, Kalighat, Film Poster.

## License
Code: MIT. Fonts: SIL Open Font License / Apache 2.0 (see `fonts/`).
