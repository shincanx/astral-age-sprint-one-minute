[![make.fun](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/shincanx/astral-age-sprint-one-minute/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/shincanx/astral-age-sprint-one-minute/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

# Astral Age Sprint: One Minute of Star Magic

Entry for the [Astral Age Sprint: One Minute of Star Magic](https://make.fun/c/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) bounty on make.fun.

A 48-second vertical pilot (720x1280, 24 fps) for an 80s New Age space
magic fantasy series, generated entirely by `render.py` — every pixel and
every sound is procedural, from a fixed seed. No clips, art, music, logos
or characters are borrowed from anywhere.

Eight 6-second shots:

1. **First Light** — a hooded traveller stands under a magenta nebula
   beside a chrome planet.
2. **Chrome Pyramid** — a chrome pyramid under a teal sky, a sigil
   orbiting it.
3. **Sigil Mandala** — a giant rotating mandala of glowing rings.
4. **Star Corridor** — the traveller walks a perspective corridor as
   crystal shards rush past.
5. **Nebula Sea** — aurora ribbons drift over a chrome obelisk.
6. **Portal** — a glowing ring portal opens; the traveller reaches out.
7. **Ringed World** — a chrome planet with rings, a shooting star.
8. **The Remembering** — the traveller returns, staff-orb burning, a
   golden sigil halo behind their head.

The soundtrack is a synthesised pad (Am9 – Fmaj7 – Cmaj9 – G6 – Em9 –
Fmaj7 – Dm9 – Am9) with a bell arpeggio, a low drone and shimmer, all
computed with numpy.

## Build

```sh
MAKEFUN_OUTPUT_DIR=. python3 render.py   # writes video.mp4 (+ audio.wav)
```

Then the stills sheet, exactly as the bounty rules prescribe:

```sh
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)
for i in 0 1 2 3 4 5 6 7; do
  T=$(awk -v i=$i -v d="$D" 'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }')
  ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 \
    -vf "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black" still-$i.png
done
ffmpeg -v error -y -i still-%d.png -vf "tile=4x2:padding=4:color=black" -frames:v 1 -q:v 3 keyframes.jpg
```

`main.py` (standard library only) is the program make.fun runs: it copies
`keyframes.jpg` to `$MAKEFUN_OUTPUT_DIR/entry.png` and prints that path.

Deterministic: re-running `render.py` produces a byte-identical `video.mp4`.
