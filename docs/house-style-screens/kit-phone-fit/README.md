# Kit and phone fit: check results

`node scripts/check_phone_fit.js` opens every page under `writeups/` in headless Chromium at 390 px and lists pages wider than the screen. No page here is a fixed 1440 px design board, so none is exempt.

| | Pages checked | Overflow at 390 px |
|---|---|---|
| Before (master a64d498) | 646 | 16 |
| After (this branch) | 646 | 0 |

Pages that overflowed before:

- `writeups/amazing-presentation-patterns.html`: 500 px wide
- `writeups/communication-job-cards.html`: 406 px wide
- `writeups/communication-job-cross-comparison.html`: 761 px wide
- `writeups/compound-pattern-bundles.html`: 458 px wide
- `writeups/compound-pattern-triads.html`: 458 px wide
- `writeups/corpus-evidence-bank.html`: 522 px wide
- `writeups/corpus-learner-card-inventory.html`: 700 px wide
- `writeups/corpus-lesson-index.html`: 445 px wide
- `writeups/corpus-video-learning-itinerary.html`: 491 px wide
- `writeups/external-review-gate-index.html`: 1934 px wide
- `writeups/presentation-pattern-playbook.html`: 497 px wide
- `writeups/read/compound-pattern-bundles.html`: 495 px wide
- `writeups/read/compound-pattern-triads.html`: 495 px wide
- `writeups/read/project-speech-analysis-end-to-end-goal.html`: 446 px wide
- `writeups/read/recovered-audio-pattern-candidates.html`: 480 px wide
- `writeups/recovered-pattern-priority-review.html`: 405 px wide

Screenshots in this folder: home, start here, one long reader page and one wide table page, at 390 px and 1440 px.
