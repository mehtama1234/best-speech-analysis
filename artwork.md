# Artwork

This file is a note for maintainers, so the reader library leaves it out. The tables list every drawing, chart and icon that the house style adds to the site. Each row says where the drawing is shown and where it came from.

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

### Pattern atlas (`writeups/presentation-pattern-atlas.html`)

| Drawing | Kind | Origin | Kit source | Label | Data |
| --- | --- | --- | --- | --- | --- |
| Fig. 1 · From transcript reviews to six talk shapes | Isometric scene, one rust focus | Reused | `drawkit.scene.Scene` through `pipeline_figure()` | Measured | `research/exhaustive-pattern-inventory.json`, `research/presentation-sequence-library.json` and the other files read by `build_presentation_pattern_atlas.py` |
| Six talk-shape trails: the order of steps of each shape | Vertical trail of numbered discs, the first disc in rust | Adapted | `trail_svg()` in `writeups/kit/components.py`, turned upright through `shape_trail()` in `scripts/house_style_site.py` | Illustrative (only step order, no counts) | `research/presentation-sequence-library.json` (step titles as recorded) |
| Talk-shape icons: question, stamp, pulse, nodes, shield, lines | Line icons | Reused | `writeups/kit/glyphs/icons/` through `icon()` | None (no numbers) | None |

### Reviewers' guide (`writeups/stakeholder-tutorial.html`)

| Drawing | Kind | Origin | Kit source | Label | Data |
| --- | --- | --- | --- | --- | --- |
| Fig. 1 · From reviewed transcripts to lessons | Isometric scene, one rust focus | Reused | `drawkit.scene.Scene` through `pipeline_figure()` | Measured | named in the figure's source line |

### Library (`writeups/read/index.html`)

| Drawing | Kind | Origin | Kit source | Label | Data |
| --- | --- | --- | --- | --- | --- |
| Fig. 1 · Five of the library's groups, with how many files each holds | Isometric scene, one rust focus | Reused | `drawkit.scene.Scene` through `pipeline_figure()` | Measured | the Markdown files the reader site lists |

### Practice book (`writeups/speaking-patterns-fieldbook.html`)

| Drawing | Kind | Origin | Kit source | Label | Data |
| --- | --- | --- | --- | --- | --- |
| Fig. 1 · How to use this book | Isometric scene, one rust focus (the last step) | Reused | `drawkit.scene.Scene` through `pipeline_figure()` | Illustrative (step names only, no numbers) | the steps of the book's own "How to use this book" note |
| Icons on the seven problems: nodes, question, lines, shield, badge, open-circle, check | Line icons | Reused | `writeups/kit/glyphs/icons/` through `icon()`; the same icons as the atlas's talk shapes where the job matches | None (no numbers) | None |

### Pattern browser (`writeups/amazing-presentation-patterns.html`)

| Drawing | Kind | Origin | Kit source | Label | Data |
| --- | --- | --- | --- | --- | --- |
| Fig. 1 · How many listed videos had their full transcript read | Bar chart drawn to scale, one rust bar | Reused (the home page's Fig. 2, with this page's wording) | `scale_bars()` in `scripts/house_style_site.py` | Measured | `research/corpus-overview.json` (video_count, nonempty_transcript_count) |
