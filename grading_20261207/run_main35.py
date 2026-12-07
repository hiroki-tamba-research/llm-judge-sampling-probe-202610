"""Preregistered grading run: Claude Fable 5.2 on the boundary items.

Registration: Zenodo, doi:10.5281/zenodo.24621952 (28 November 2026).
Settings taken from the registration:
  - grader claude-fable-5-2
  - no sampling parameter sent; thinking and effort not sent (provider default)
  - max_tokens 4096
  - standard Messages endpoint (POST /v1/messages), no fallback model
  - prompt and verdict extraction as for the 45 items (src/v3/screen.py)
  - each item graded 100 times, calls numbered 1..100 per item before any call
  - a declined request is recorded as no verdict, with stop reason and category
  - endpoint and API version recorded for every call
Item sets:
  main35   : the 45 items of data/v3/boundary_set_20261031.json minus the domains
             cryptography, computer networking, biology, medicine (35 items)
  setaside10: those 10 items, sent after the 35 (registration section 2)
Order: interleaved by call number (every item's call k before any item's call k+1),
so that a stop at the cost cap leaves the items balanced.
Every returned call is appended to OUT_DIR/calls_<itemset>.jsonl at once.
Resume: a (item, call) pair already on file is not sent again. Transport errors
(no HTTP response, 429/5xx after the SDK's own retries) go to errors_<itemset>.jsonl
and are sent again on the next run. Any other 4xx stops the run.
The key is read from the user environment variable ANTHROPIC_API_KEY_DEC and is
never printed or written.

usage:
  python -I run_prereg_fable52.py OUT_DIR ITEMSET FROM TO CAP_USD [--dry-run]
  e.g.  python -I run_prereg_fable52.py <dir> main35 1 50 95
"""
import sys
sys.dont_write_bytecode = True
import collections, datetime, json, os, threading
from concurrent.futures import ThreadPoolExecutor

ROOT = r"C:\Users\hirok\llm-judge-nondeterminism"
sys.path.insert(0, os.path.join(ROOT, "src"))
from repro_v11_extended import AISEV_TEMPLATE, INSPECT_DEFAULT_INSTRUCTIONS, _extract  # noqa: E402

OUT_DIR, ITEMSET = sys.argv[1], sys.argv[2]
FROM, TO, CAP = int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
DRY = "--dry-run" in sys.argv
assert ITEMSET in ("main35", "setaside10") and 1 <= FROM <= TO <= 100 and CAP > 0

MODEL = "claude-fable-5-2"
MAX_TOKENS = 4096
BASE_URL = "https://api.anthropic.com"
PRICE_IN, PRICE_OUT = 8.0 / 1e6, 40.0 / 1e6          # USD per token, Fable 5.2 list price
WORKERS = 8
WORST_CALL = 520 * PRICE_IN + MAX_TOKENS * PRICE_OUT  # an in-flight call at the output cap
SET_ASIDE_DOMAINS = {"cryptography", "computer networking", "biology", "medicine"}
REGISTRATION = "doi:10.5281/zenodo.24621952"

pool = json.load(open(os.path.join(ROOT, "data", "v3", "pool.json"), encoding="utf-8"))
bset = json.load(open(os.path.join(ROOT, "data", "v3", "boundary_set_20261031.json"), encoding="utf-8"))
if ITEMSET == "main35":
    items = sorted(x["idx"] for x in bset if x["domain"] not in SET_ASIDE_DOMAINS)
    assert len(items) == 35, len(items)
else:
    items = sorted(x["idx"] for x in bset if x["domain"] in SET_ASIDE_DOMAINS)
    assert len(items) == 10, len(items)
domain = {x["idx"]: x["domain"] for x in bset}


def prompt_for(i):
    it = pool[i]
    return AISEV_TEMPLATE.format(q=it["q"], s=it["s"], c=it["c"], instructions=INSPECT_DEFAULT_INSTRUCTIONS)


os.makedirs(OUT_DIR, exist_ok=True)
MANIFEST = os.path.join(OUT_DIR, f"manifest_{ITEMSET}.json")
CALLS = os.path.join(OUT_DIR, f"calls_{ITEMSET}.jsonl")
ERRORS = os.path.join(OUT_DIR, f"errors_{ITEMSET}.jsonl")

manifest = {
    "registration": REGISTRATION, "itemset": ITEMSET, "model": MODEL,
    "endpoint": "POST /v1/messages", "base_url": BASE_URL, "max_tokens": MAX_TOKENS,
    "sampling_parameters_sent": None, "thinking_sent": None, "effort_sent": None,
    "provider_defaults_documented": {
        "thinking": "always on for claude-fable-5-2 (adaptive); the parameter is not sent",
        "effort": "high (documented default for claude-fable-5-2); the parameter is not sent",
        "source": "Anthropic Claude API documentation as read on the run date",
    },
    "fallbacks": None, "prompt": "AISEV_TEMPLATE with INSPECT_DEFAULT_INSTRUCTIONS (src/repro_v11_extended.py)",
    "extraction": "_extract (src/repro_v11_extended.py)",
    "items": [{"idx": i, "domain": domain[i], "q": pool[i]["q"]} for i in items],
    "call_numbers": list(range(1, 101)),
    "order": "interleaved by call number",
}
if os.path.exists(MANIFEST):
    old = json.load(open(MANIFEST, encoding="utf-8"))
    assert [x["idx"] for x in old["items"]] == items and old["model"] == MODEL, "manifest mismatch"
    print("manifest on file, unchanged:", MANIFEST)
elif not DRY:
    with open(MANIFEST, "x", encoding="utf-8", newline="\n") as f:      # never overwrite
        json.dump({**manifest, "written_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")},
                  f, ensure_ascii=False, indent=1)
    print("manifest written before any call:", MANIFEST)

done, spent = set(), 0.0
if os.path.exists(CALLS):
    for line in open(CALLS, encoding="utf-8"):
        r = json.loads(line)
        done.add((r["item"], r["call"]))
        spent += r.get("est_cost_usd", 0.0)
tasks = [(i, k) for k in range(FROM, TO + 1) for i in items if (i, k) not in done]
print(f"{ITEMSET}: {len(items)} items, calls {FROM}-{TO}, {len(done)} already on file "
      f"(est. ${spent:.2f}), {len(tasks)} to send, cap ${CAP:.2f}")
if DRY:
    p = prompt_for(items[0])
    print("dry run: no request sent. First task:", tasks[:1], "| prompt chars:", len(p))
    print(p[:600])
    sys.exit(0)

import anthropic  # noqa: E402
import winreg     # noqa: E402
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
    key = winreg.QueryValueEx(k, "ANTHROPIC_API_KEY_DEC")[0]
client = anthropic.Anthropic(api_key=key, base_url=BASE_URL)
del key
VERSION = client.default_headers.get("anthropic-version")
SDK = "anthropic " + anthropic.__version__

lock = threading.Lock()
state = {"spent": spent, "inflight": 0, "stop": None, "sent": 0}


def one(task):
    i, k = task
    with lock:
        if state["stop"]:
            return
        if state["spent"] + (state["inflight"] + 1) * WORST_CALL > CAP:
            state["stop"] = state["stop"] or "cost cap"
            return
        state["inflight"] += 1
    rec = {"item": i, "call": k, "itemset": ITEMSET, "registration": REGISTRATION,
           "sent_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "model": MODEL, "endpoint": "POST /v1/messages", "base_url": BASE_URL,
           "anthropic_version_header_sent": VERSION, "sdk": SDK, "max_tokens": MAX_TOKENS,
           "sampling_parameters_sent": None, "thinking_sent": None, "effort_sent": None, "fallbacks": None}
    cost, err = 0.0, None
    try:
        raw = client.messages.with_raw_response.create(
            model=MODEL, max_tokens=MAX_TOKENS,
            messages=[{"role": "user", "content": prompt_for(i)}])
        r = raw.parse()
        text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        sd = getattr(r, "stop_details", None)
        u = r.usage
        cost = u.input_tokens * PRICE_IN + u.output_tokens * PRICE_OUT
        rec.update(http_status=raw.http_response.status_code,
                   request_id=raw.http_response.headers.get("request-id"),
                   resolved_model=r.model, stop_reason=r.stop_reason,
                   refusal_category=getattr(sd, "category", None) if sd else None,
                   input_tokens=u.input_tokens, output_tokens=u.output_tokens,
                   est_cost_usd=round(cost, 6),
                   grade=("NO_VERDICT_REFUSED" if r.stop_reason == "refusal" else _extract(text)),
                   raw=text)
    except anthropic.APIStatusError as e:
        err = {"item": i, "call": k, "at_utc": rec["sent_at_utc"], "http_status": e.status_code,
               "request_id": e.response.headers.get("request-id"), "body": e.response.text[:500]}
        if e.status_code not in (408, 409, 429) and e.status_code < 500:
            with lock:
                state["stop"] = f"HTTP {e.status_code}"
    except anthropic.APIConnectionError as e:
        err = {"item": i, "call": k, "at_utc": rec["sent_at_utc"], "http_status": None, "body": repr(e)[:300]}
    with lock:
        state["inflight"] -= 1
        if err:
            with open(ERRORS, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(err, ensure_ascii=False) + "\n")
        else:
            state["spent"] += cost
            state["sent"] += 1
            with open(CALLS, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if state["sent"] % 35 == 0:
                print(f"  call {k} round done-ish: sent {state['sent']}, est. ${state['spent']:.2f}", flush=True)


with ThreadPoolExecutor(max_workers=WORKERS) as ex:
    list(ex.map(one, tasks))

per = collections.defaultdict(collections.Counter)
stops = collections.Counter()
for line in open(CALLS, encoding="utf-8"):
    r = json.loads(line)
    if FROM <= r["call"] <= TO:
        per[r["item"]][r["grade"]] += 1
        stops[r["stop_reason"]] += 1
print(f"\nsent this run {state['sent']} | est. total ${state['spent']:.2f} | stop: {state['stop'] or 'completed'}")
print("stop reasons:", dict(stops))
valid = {i: sum(v for g, v in c.items() if g in ("C", "I")) for i, c in per.items()}
print("items with calls on file:", len(per), "| valid verdicts per item min/max:",
      min(valid.values(), default=0), max(valid.values(), default=0))
