"""Check outside the preregistered study: does Inspect's CURRENT default grading
template also draw `reasoning_extraction` refusals from claude-fable-5-2?

This is NOT part of the registered run (doi:10.5281/zenodo.24621952) and its
records are kept apart from it. The registered run used the earlier default
template; this check uses DEFAULT_MODEL_GRADED_QA_TEMPLATE and
default_instructions(partial_credit=False) read verbatim from Inspect's
scorer/_model.py at commit e6434311 (saved beside this script), formatted the
way model_scoring_prompt() does it: one user message, a fresh
secrets.token_hex(4) nonce per call, no system message.

Items: the five registered items refused most often under the earlier template
on 2026-12-07 (pool indices 1104, 158, 1163, 1018, 1934; 165 of their 250 calls
refused). N calls each. Other settings as in the registered run: no sampling
parameter, no thinking or effort setting, no fallback, max_tokens 4096,
standard Messages endpoint. The key is read from ANTHROPIC_API_KEY_DEC and is
never printed or stored.

usage: python -I run_template_check.py N_PER_ITEM CAP_USD
"""
import sys
sys.dont_write_bytecode = True
import datetime, json, os, re, secrets, threading
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
N, CAP = int(sys.argv[1]), float(sys.argv[2])
MODEL, MAX_TOKENS, BASE_URL = "claude-fable-5-2", 4096, "https://api.anthropic.com"
PRICE_IN, PRICE_OUT = 8.0 / 1e6, 40.0 / 1e6
ITEMS = [1104, 158, 1163, 1018, 1934]
INSPECT_COMMIT = "e6434311fff1713bfec7f82230a578b4381de977"

src = open(os.path.join(HERE, "inspect_scorer_model_e643431.py"), encoding="utf-8").read()
TEMPLATE = re.search(r'^DEFAULT_MODEL_GRADED_QA_TEMPLATE = """(.*?)"""', src, re.S | re.M).group(1)
INSTR = re.search(r'def default_instructions.*?return f"""(.*?)"""', src, re.S).group(1)
INSTR = INSTR.replace("{partial_letter}", "").replace("{partial_prompt}", "")   # partial_credit=False
assert "{grader_nonce}" in TEMPLATE and "step by step" in INSTR

sys.path.insert(0, os.path.join(ROOT, "src"))
from repro_v11_extended import _extract  # noqa: E402  (same extraction as the registered run)

pool = json.load(open(os.path.join(ROOT, "data", "v3", "pool.json"), encoding="utf-8"))
for i in ITEMS:   # Inspect neutralises field markers in dataset text; confirm there are none to neutralise
    assert not re.search(r"\[(BEGIN|END) ", pool[i]["q"] + pool[i]["s"] + pool[i]["c"]), i

OUT = os.path.join(HERE, "calls_current_template.jsonl")
done = set()
if os.path.exists(OUT):
    for line in open(OUT, encoding="utf-8"):
        r = json.loads(line); done.add((r["item"], r["call"]))
tasks = [(i, k) for k in range(1, N + 1) for i in ITEMS if (i, k) not in done]
print(f"{len(tasks)} calls to send ({len(done)} on file), cap ${CAP:.2f}")

import anthropic  # noqa: E402
import winreg     # noqa: E402
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
    key = winreg.QueryValueEx(k, "ANTHROPIC_API_KEY_DEC")[0]
client = anthropic.Anthropic(api_key=key, base_url=BASE_URL)
del key
VERSION = client.default_headers.get("anthropic-version")
lock = threading.Lock()
state = {"spent": 0.0, "inflight": 0, "stop": None}
WORST = 700 * PRICE_IN + MAX_TOKENS * PRICE_OUT


def one(task):
    i, k = task
    with lock:
        if state["stop"] or state["spent"] + (state["inflight"] + 1) * WORST > CAP:
            state["stop"] = state["stop"] or "cost cap"
            return
        state["inflight"] += 1
    nonce = secrets.token_hex(4)
    it = pool[i]
    prompt = TEMPLATE.format(question=it["q"], answer=it["s"], criterion=it["c"],
                             instructions=INSTR, grader_nonce=nonce)
    rec = {"item": i, "call": k, "study": "template check, outside the registration",
           "inspect_commit": INSPECT_COMMIT, "template": "DEFAULT_MODEL_GRADED_QA_TEMPLATE",
           "instructions": "default_instructions(partial_credit=False)", "grader_nonce": nonce,
           "sent_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "model": MODEL, "endpoint": "POST /v1/messages", "base_url": BASE_URL,
           "anthropic_version_header_sent": VERSION, "sdk": "anthropic " + anthropic.__version__,
           "max_tokens": MAX_TOKENS, "sampling_parameters_sent": None, "thinking_sent": None,
           "effort_sent": None, "fallbacks": None, "prompt": prompt}
    cost = 0.0
    try:
        raw = client.messages.with_raw_response.create(
            model=MODEL, max_tokens=MAX_TOKENS, messages=[{"role": "user", "content": prompt}])
        r = raw.parse()
        text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        sd = getattr(r, "stop_details", None)
        cost = r.usage.input_tokens * PRICE_IN + r.usage.output_tokens * PRICE_OUT
        rec.update(http_status=raw.http_response.status_code,
                   request_id=raw.http_response.headers.get("request-id"),
                   resolved_model=r.model, stop_reason=r.stop_reason,
                   refusal_category=getattr(sd, "category", None) if sd else None,
                   input_tokens=r.usage.input_tokens, output_tokens=r.usage.output_tokens,
                   est_cost_usd=round(cost, 6),
                   grade=("NO_VERDICT_REFUSED" if r.stop_reason == "refusal" else _extract(text)), raw=text)
    except anthropic.APIStatusError as e:
        rec.update(http_status=e.status_code, grade="ERROR", raw=e.response.text[:400])
        if e.status_code < 500 and e.status_code not in (408, 409, 429):
            with lock:
                state["stop"] = f"HTTP {e.status_code}"
    except anthropic.APIConnectionError as e:
        rec.update(http_status=None, grade="ERROR", raw=repr(e)[:300])
    with lock:
        state["inflight"] -= 1
        state["spent"] += cost
        with open(OUT, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


with ThreadPoolExecutor(max_workers=8) as ex:
    list(ex.map(one, tasks))

import collections  # noqa: E402
rows = [json.loads(l) for l in open(OUT, encoding="utf-8")]
print(f"est. cost this run ${state['spent']:.2f} | stop: {state['stop'] or 'completed'}")
print("stop reasons:", dict(collections.Counter(r.get("stop_reason") for r in rows)))
print("refusal categories:", dict(collections.Counter(r.get("refusal_category") for r in rows if r.get("stop_reason") == "refusal")))
for i in ITEMS:
    rs = [r for r in rows if r["item"] == i]
    print(f"  #{i}: calls {len(rs)}, refused {sum(r.get('stop_reason') == 'refusal' for r in rs)}, "
          f"grades {dict(collections.Counter(r['grade'] for r in rs))}")
