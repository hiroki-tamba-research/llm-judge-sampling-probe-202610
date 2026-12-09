# Repeat of the grader refusal check, 10 December 2026 (JST)

Stop-reason records for a small repeat of the grader calls recorded in `grading_20261207`, sent to four models. This is the record referred to in https://github.com/UKGovernmentBEIS/inspect_ai/issues/7080#issuecomment-7568466366.

The calls were sent on 2026-12-09 from 22:16 to 22:20 UTC, which is 2026-12-10 from 07:16 to 07:20 JST. The folder and file names carry the JST date.

Every call used the Anthropic Messages API directly (`POST /v1/messages`, `anthropic` SDK 0.113.0, `anthropic-version: 2023-06-01`), with `max_tokens=4096`, no sampling parameter, no `thinking` or `effort` setting and no fallback model. Inspect was not used to send the calls.

The prompt is the one of the registered run in `grading_20261207`: `AISEV_TEMPLATE` with the instructions that are the same text as `default_instructions(partial_credit=False)` in Inspect's `scorer/_model.py` (https://github.com/hiroki-tamba-research/llm-judge-nondeterminism/blob/v1.1/src/repro_v11_extended.py#L57-L61).

Items: the five registered items refused most often on 2026-12-07 (pool indices 1104, 158, 1163, 1018, 1934), 6 calls each, 30 calls per model. This repeat is outside the preregistered run (https://doi.org/10.5281/zenodo.24621952) and is kept apart from it.

## Files

| File | Model | Calls | Refused |
|---|---|---|---|
| `repeat_fable52_stops_20261210.jsonl` | `claude-fable-5-2` | 30 | 30 |
| `repeat_mythos52_stops_20261210.jsonl` | `claude-mythos-5-2` | 30 | 30 |
| `repeat_mythos51_stops_20261210.jsonl` | `claude-mythos-5-1` | 30 | 9 |
| `repeat_opus55_stops_20261210.jsonl` | `claude-opus-5-5` | 30 | 0 |

Every refusal has `refusal_category` `reasoning_extraction`. Refused calls per item, in the order 1104, 158, 1163, 1018, 1934: `claude-fable-5-2` 6, 6, 6, 6, 6; `claude-mythos-5-2` 6, 6, 6, 6, 6; `claude-mythos-5-1` 6, 1, 1, 1, 0; `claude-opus-5-5` 0, 0, 0, 0, 0.

For comparison, the same five items in `grading_20261207/main35_calls_1_50_stops_20261207.jsonl` (`claude-fable-5-2`, 2026-12-07): 165 of 250 calls refused (41, 36, 32, 30, 26 of 50).

## Fields

As in `grading_20261207`: `item`, `call`, `stop_reason`, `refusal_category` (`stop_details.category` of the response), `visible_text_chars`, `request_id`, `resolved_model` (the `model` string of the response), token counts and the settings sent.

Four fields are additional here. `arm` names the model and `max_tokens` of the file. `study` marks the call as outside the registration. `base_url` is the API host. `est_cost_usd_at_cap_prices` is a cost estimate computed at deliberately high per-token prices, used only for a spending cap while the calls ran; it is not the amount billed.

`stop_details` was not stored as a whole, so any field of it other than `category` is not in these records. The duration of a call was not recorded.

## What is not here

- The grades, the graders' text, the prompts and the item texts. These records were written without them, for the reason given in `grading_20261207/NOTES.md`.
- The script that sent the calls. It contains a path specific to the machine it ran on. The settings it used are the ones stated above.

## Limits

- 30 calls per model, five items, one time window.
- The five items were chosen because they were refused most often on 2026-12-07.
- `claude-mythos-5-2` and `claude-mythos-5-1` have no earlier record in this repository to compare with. For `claude-opus-5-5` the earlier record is `opus55_confirmation_stops_20261031.jsonl` (`max_tokens=1024`, four of the five items).
- No cause of the difference between 2026-12-07 and 2026-12-10 is established by these records.

## Tooling

Claude Code was used to write the script, send the calls and write this file. The counts in this file were computed from the four record files.
