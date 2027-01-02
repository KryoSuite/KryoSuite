# Form of a test result

`src/home/results.json` holds what was really measured, one row for each tested combination. A row has: `id`, `date` (year-month-day), `source` ("measured here" or "reported by others"), `model` with its `files`, and `engine` with its `name`; then the numbers. No prompts, no answers and no paths. `src/home/measured.py` checks each row and leaves out what isn't right.
