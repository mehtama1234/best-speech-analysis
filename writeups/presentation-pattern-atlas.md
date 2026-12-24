# Presentation pattern atlas

This page is a map of every speaking pattern the project found and every tool for practising them.
It is for anyone who is getting ready to give a talk.
You will learn which talk shape to start from, and where to practise each step.

## Words used on this page

- **Transcript**: the written words of a video.
- **Caption**: one short, timed line of those words.
- **Full-context review**: the project read the whole transcript of one video, not only short parts of it.
- **Pattern**: a way of speaking that turns up again and again, such as giving the answer first and the reason second.
- **Move**: one step inside a pattern, such as "name the earlier view".

## What the patterns come from

Every number here is counted from the project's saved records (label: Measured).

- **480** videos are in the project's list of sources.
- **395** of them have a transcript with words in it.
- **395** full-context reviews were written by the project, one pass each.
- **102816** captions were read.
- **50380** passages were marked as one move each. The project calls these episode records.
- **33330** notes link one passage to another. The project calls these relation records.

## What the project found

Each line counts one kind of finding (label: Measured).

- **22** broad themes: kinds of move that recur across many talks.
- **18** common orders in which two linked moves appear.
- **15** groups of notes that fit none of the themes.
- **33** practice cards, each for one move, each linked to its sources.
- **136** pairs of moves that appear together in at least three different reviews. The top **24** are set up for practice.
- **160** groups of three moves that recur. The top **24** are kept as practice candidates.
- **6** talk shapes: full orders of moves for a whole talk.
- **2** cards picked first by a language model running on the project's own computer.

## Limits of this evidence

These are candidate patterns found in transcripts.
They do not show what a speaker meant to do.
They do not show that a pattern works for every audience.
No learner or listener has been tested with them.
They do not show cause and effect.
No independent person has checked them.

## Start a presentation

1. Choose a talk shape in the [sequence library](presentation-sequence-library.md). There are six: explain, propose, report, lead, answer, or tell a story. A shape gives you the order of your points.
2. Open the [presentation builder](presentation-builder.html). Enter your topic, your audience and the result you want. Then add up to three moves to the shape.
3. Use the [practice cards](expanded-pattern-candidate-cards.html) to write each sentence of a move.
4. Use the [two-move practice page](compound-pattern-bundles.html) when two moves must be rehearsed together.
5. Give the talk to a listener. Write down what they say back, what is still unclear, where the move did not fit, and what you will change. Then save the practice record.

For every theme with its examples and uses, read the [amazing presentation patterns guide](amazing-presentation-patterns.md).

## The six talk shapes

- Explain an unfamiliar idea (`explain_an_unfamiliar_idea`)
- Make a proposal (`make_a_proposal`)
- Report an incident (`report_an_incident`)
- Lead a room (`lead_a_room`)
- Answer a hard question (`answer_a_hard_question`)
- Tell a story with a point (`tell_a_story_with_a_point`)

## Practice tools and their checks

- [Practice cards for single moves](expanded-pattern-candidate-cards.html): Pick one move and draft each of its sentences. Check result: `expanded_pattern_browser_smoke_passed`.
- [Two-move practice](compound-pattern-bundles.html): Rehearse two moves that often appear together. Check result: `compound_pattern_browser_smoke_passed`.
- [Three-move practice](compound-pattern-triads.html): Rehearse three moves that often appear together. Check result: `compound_triad_browser_smoke_passed`.
- [Talk shapes](presentation-sequence-library.md): Read the six full talk shapes, with sentence starters. Check result: `source_linked_library_generated`.
- [Draft worksheet program](../scripts/build_speech_draft.py): A small program that prints a draft worksheet for one talk shape. Check result: `sequence_stems_and_boundaries_tested`.
- [Draft screen by a local language model](local-llm-draft-judge.md): A model on the project's own computer checks a draft's layout. It does not judge if the talk works. Check result: `local_model_draft_screen_recorded_not_effectiveness_evidence`.

The language model screen only helps decide what to look at first.
It does not turn a pattern into a proven one.
It does not replace a check by an independent person.
