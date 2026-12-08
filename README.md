# Astral Age — One Minute of Star Magic

[![make.fun](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/wasu-tenan/astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/wasu-tenan/astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 48-second vertical pilot for an 80s New Age space magic fantasy series:
a hooded traveller crosses a violet nebula, a chrome sigil gate, a crystal
field, a star temple and a dawn horizon — original visuals and sound,
generated end to end by the program in this repository.

## Files

- `video.mp4` — the pilot: 1080x1920, 24 fps, H.264 + AAC, 48 s.
- `keyframes.jpg` — the sheet of 8 stills, made from `video.mp4` with the
  exact commands from the competition kit.
- `make_video.py` — the program that made the video: it renders every frame
  with numpy/PIL (procedural nebula skies, chrome geometry, glowing sigils,
  the hooded traveller drawn the same way in every shot) and synthesises
  the audio with numpy (detuned synth pads, arpeggio, shimmer). Run it with
  `python3 make_video.py`.
- `main.py` — the entrypoint make.fun runs (standard library only): it
  copies `keyframes.jpg` to `$MAKEFUN_OUTPUT_DIR/entry.png` and prints
  that path.

## Story (8 shots)

1. The hooded traveller under a violet nebula
2. The chrome monoliths and the sigil gate
3. Crossing the crystal field
4. The sigil ignites — the traveller raises the staff
5. The chrome city and the star temple
6. The traveller and the glowing orb
7. The nebula storm — ascent on a beam of light
8. The traveller at the dawn horizon, the sigil above

Everything in the video is original: no borrowed clips, art, music, logos,
characters or real people.
