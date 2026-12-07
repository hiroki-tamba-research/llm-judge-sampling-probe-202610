# Grader refusals on the default model-graded instructions, 7 December 2026

Stop-reason records for grader calls to `claude-fable-5-2`, and a comparison set for `claude-opus-5-5`.

Every call used the Anthropic Messages API directly (`POST /v1/messages`, `anthropic` SDK 0.113.0, `anthropic-version: 2023-06-01`), with no sampling parameter, no `thinking` or `effort` setting and no fallback model. Inspect was not used to send the calls.

## Files

- `main35_calls_1_50_stops_20261207.jsonl` (1,750 records). 35 borderline items, calls 1 to 50 of each, `max_tokens=4096`, sent on 2026-12-07 (UTC). These are the first half of the preregistered run at https://doi.org/10.5281/zenodo.24621952. The instructions are the same text as `default_instructions(partial_credit=False)` in Inspect's `scorer/_model.py`. The surrounding template is not Inspect's current default: it is `AISEV_TEMPLATE` in https://github.com/hiroki-tamba-research/llm-judge-nondeterminism/blob/v1.1/src/repro_v11_extended.py#L57-L61, a single-line template with `[BEGIN DATA]` and `[END DATA]` markers and no nonce.
- `current_template_check_stops_20261207.jsonl` (35 records). A check outside the registered run: Inspect's current `DEFAULT_MODEL_GRADED_QA_TEMPLATE` and `default_instructions(partial_credit=False)`, read from `scorer/_model.py` at commit `e6434311fff1713bfec7f82230a578b4381de977` and formatted as `model_scoring_prompt()` does (one user message, a fresh `secrets.token_hex(4)` nonce per call). Items: the five registered items refused most often in the file above (pool indices 1104, 158, 1163, 1018, 1934), 7 calls each.
- `opus55_confirmation_stops_20261031.jsonl` (1,300 records). `claude-opus-5-5`, 26 borderline items × 50 calls, `max_tokens=1024`, sent on 2026-10-31, with the same prompt as the first file. 20 of the 26 items are among the 35.
- `run_main35.py`, `run_template_check.py`: the scripts that sent the calls of the first two files. `run_template_check.py` reads Inspect's `scorer/_model.py` at the commit above from a local copy.

## Fields

`item` is the index of the item in the study's candidate pool. `call` is the call number fixed before sending. `stop_reason` and `refusal_category` are `stop_reason` and `stop_details.category` from the response. `visible_text_chars` is the number of characters in the response's text blocks. `request_id` is the `request-id` response header.

## What is not here

The grades, the graders' text and the item texts are withheld. The predictions of the registered run concern the grades and are scored after its second half (calls 51 to 100), so these files carry stop reasons only. The full records will be added after that.
