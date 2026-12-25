# Artwork

This table lists every drawing, chart and icon that the house style adds to the site. Each row says where the drawing is shown and where it came from.

- **Reused**: taken from the house kit as it is. Only the words or the data are ours.
- **Adapted**: started from a house kit drawing and changed in shape.
- **New**: drawn for this site.

The house kit is the vendored copy in `writeups/kit/` and `writeups/house-kit/`. Its drawing rules are in `writeups/kit/DRAWING.md`.

## Home page (`writeups/index.html`)

| Drawing | Kind | Origin | Kit source | Label | Data |
| --- | --- | --- | --- | --- | --- |
| Fig. 1 · From a list of videos to possible speaking patterns | Isometric scene, one rust focus | Reused | `drawkit.scene.Scene` through `pipeline_figure()` in `scripts/house_style_site.py` | Measured | `research/corpus-overview.json`, `research/all-55-pattern-evidence.json` |
| Fig. 2 · How many listed videos have a transcript with words | Bar chart drawn to scale, bars from a common baseline | New | Kit chart classes (`cx`, `f-rust`, `f-mute`, `f-sand`) through `scale_bars()` in `scripts/house_style_site.py` | Measured | `research/corpus-overview.json` (`video_count`, `nonempty_transcript_count`) |
| Route card icons: pencil, check, nodes, badge, lines, database | Line icons | Reused | `writeups/kit/glyphs/icons/` through `icon()` in `scripts/house_style_site.py` | None (no numbers) | None |

## Route pages

These rows come in the next pull requests, one page at a time.
