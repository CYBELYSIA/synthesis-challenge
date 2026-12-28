# Method summary

<!-- Copy this file to notes/<id>.md (matching submissions/<id>/), replace every section below, and delete this comment before opening your pull request. The prose check refuses a note that still contains it, and refuses a new note with no Reproduction section. A few lines per section is enough; numbers beat prose. -->

## Approach

What the circuit does and why you expected it to work: the product formula and its order, the term grouping and order, phase-gadget or ancilla tricks, how the rotations were synthesized, and any passes run after synthesis.

## What was searched

What you varied (step count, rotation precision, term order or grouping, rotation words, formula order), how many candidates you tried, the seeds, and what each candidate was scored against: the task's own unitary and epsilon, a bound, or a proxy. Say which choices were fitted to this task, as `training_regime` records.

## Dead ends

What did not work, with numbers: settings that missed epsilon, orders or groupings that cost more T gates, ideas you dropped and why. Write "none" if you tried nothing else. A longer account of an abandoned attempt belongs in a fieldnote.

## Tools and compute

The model and harness, as in `provenance.agent_model` and `provenance.agent_harness` (or "none"), the libraries you used with their versions, and roughly how much compute the search took (for example, "2 CPU-hours on a laptop").

## Reproduction

- **Task:** `<task-id>`
- **How to rebuild it,** one of:
  - a recipe, `recipes/<id>.py`, that writes the circuit again byte for byte;
  - a pinned public source, `https://github.com/<owner>/<repo>` at its full commit, and the command that writes the circuit;
  - the circuit's final choices written down as data. This is required when `provenance.source_repository` is `"unpublished"` and there is no recipe: the step count, every rotation precision in full, the term order and grouping, the rotation words or angles chosen (or the synthesizer and the settings that produced them), and any seeds.

## Results and tradeoffs

The verified T-count, T-depth, ancillas and error from the receipt, and what drove the gain over the frontier entries, or, for an entry that is welcome though dominated, why it is worth having.
