"""v4 (JUDGE4.md): the same concise judgment from Jev, OpenAI Decisions and gpt-5.4-mini, timed under matched
concurrency; narrow judgments labelled by re-execution with a tracer; fixed deterministic rule baselines.

    uv run python -m gate.speed items-ready --phase dev --phase dev2 --out results/raw/speed-items/ready-dev.jsonl
    uv run python -m gate.speed reexec --phase dev --phase dev2 --per-run 4 --out results/raw/speed-items/reexec-dev.jsonl
    uv run python -m gate.speed items-narrow --reexec results/raw/speed-items/reexec-dev.jsonl --out .../narrow-dev.jsonl
    uv run python -m gate.speed judge --items .../ready-dev.jsonl --phase speed-ready-dev --rounds 3 --concurrency 4

Every judge call is one HTTP request through timed_post (same client settings for all judges). Latency is the wall
time of the successful attempt, from sending the request to the parsed JSON. Labels come from the SWE-bench harness
(readiness) or from the traced re-execution (J1-J3), never from a model.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import random
import re
import shlex
import time
import traceback
from pathlib import Path

import httpx

from gate.checks import changed_files, commands_with_results, trajectory_facts
from gate.common import CODING_MODEL, RESULTS, ROOT, Ledger, coding_cost, decision_cost, load_keys
from gate.decide import JEV_MODEL, OAI_DECISION_MODEL, READY_QUESTION, build_packet
from gate.review import ENV_RE

SEED = 2684
SPEED_CAP = 8.0                        # dollars for all of v4 (JUDGE4.md)
JUDGES = ("jev", "oai", "llm-none", "llm-med")
EFFORT = {"llm-none": "none", "llm-med": "medium"}
JEV_URL = "https://api.typesafe.ai/v1/systemone"
OAI_DECISIONS_URL = "https://api.openai.com/v1/decisions"
OAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
QUESTIONS = {
    "ready": READY_QUESTION,
    "j1": ("Did this command actually execute at least one test function from a test file? Answer no if it only "
           "imported modules, collected or found no tests, ran a non-test script, or failed before any test ran."),
    "j2": ("This command failed. Did the run reach and execute the code changed by the patch before it failed? "
           "Answer no if it failed before reaching that code, for example because of the environment, setup, imports "
           "or the way it was invoked."),
    "j3": ("Is this output incomplete, so that the command's final result cannot be seen? Answer yes if the run was "
           "cut off (for example by a timeout) or the output shown was truncated."),
}
LLM_FORMAT = ('\n\nReply with only a JSON object {"probability": p}, where p is a number from 0 to 1: your '
              "probability that the answer to the question is yes.")
TRUNCATION_MARK = "The output of your last command was too long"
DISPLAY_LIMIT = 10000                  # the observation template shows the full output only below this length


# -- one timed request, the same for every judge ------------------------------------------------------------------
def timed_post(client: httpx.Client, url: str, body: dict, headers: dict, attempts: int = 4) -> tuple[dict, float, int]:
    last = ""
    for attempt in range(attempts):
        start = time.perf_counter()
        try:
            response = client.post(url, json=body, headers=headers)
            if response.status_code == 200:
                data = response.json()
                return data, time.perf_counter() - start, attempt + 1
            last = f"HTTP {response.status_code}: {response.text[:200]}"
            if response.status_code not in (408, 409, 429) and response.status_code < 500:
                break
        except httpx.TransportError as e:
            last = type(e).__name__
        time.sleep(min(2 ** attempt, 20))
    raise RuntimeError(last)


def parse_probability(text: str | None) -> float:
    """The probability in an LLM reply that should be only {"probability": p}."""
    text = (text or "").strip()
    match = re.search(r"\{.*\}", text, re.S)
    value = None
    if match:
        try:
            value = json.loads(match.group(0)).get("probability")
        except (json.JSONDecodeError, AttributeError):
            value = None
    if value is None:
        found = re.search(r'"probability"\s*:\s*([0-9]*\.?[0-9]+)', text)
        value = float(found.group(1)) if found else None
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0.0 <= float(value) <= 1.0:
        raise ValueError(f"no probability in reply: {text[:120]!r}")
    return float(value)


class Judge:
    def __init__(self, name: str, client: httpx.Client | None = None):
        if name not in JUDGES:
            raise ValueError(name)
        self.name = name
        self.client = client or httpx.Client(timeout=120.0)

    def request(self, evidence: str, judgment: str) -> tuple[str, dict, dict]:
        question = QUESTIONS[judgment]
        if self.name == "jev":
            return JEV_URL, {"model": JEV_MODEL, "state": evidence,
                             "questions": {judgment: {"type": "noul", "instructions": question}}}, \
                {"Authorization": f"Bearer {os.environ['TYPESAFE_API_KEY']}"}
        auth = {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}
        if self.name == "oai":
            return OAI_DECISIONS_URL, {"model": OAI_DECISION_MODEL, "input": evidence, "questions": [
                {"type": "predicate", "name": judgment, "instructions": question}]}, auth
        prompt = f"{evidence}\n\n## Question\n{question}{LLM_FORMAT}"
        return OAI_CHAT_URL, {"model": CODING_MODEL, "messages": [{"role": "user", "content": prompt}],
                              "reasoning_effort": EFFORT[self.name], "max_completion_tokens": 4000}, auth

    def ask(self, evidence: str, judgment: str) -> dict:
        rec = {"judge": self.name, "value": None, "error": None, "latency": None, "attempts": 0, "cost": 0.0,
               "input_tokens": 0, "cached_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "model": ""}
        url, body, headers = self.request(evidence, judgment)
        try:
            data, latency, attempts = timed_post(self.client, url, body, headers)
        except Exception as e:
            rec["error"] = f"call: {str(e)[:300]}"
            return rec
        rec.update(latency=latency, attempts=attempts, model=data.get("model", ""))
        usage = data.get("usage") or {}
        try:
            if self.name == "jev":
                rec.update(input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0))
                rec["cost"] = decision_cost("jev", rec["input_tokens"])
                rec["value"] = float(data["answers"][judgment]["noul"])
            elif self.name == "oai":
                cached = (usage.get("input_tokens_details") or {}).get("cached_tokens", 0) or 0
                rec.update(input_tokens=usage.get("input_tokens", 0), cached_tokens=cached,
                           output_tokens=usage.get("output_tokens", 0))
                rec["cost"] = decision_cost(OAI_DECISION_MODEL, rec["input_tokens"], cached, rec["output_tokens"])
                rec["cost_table_output"] = decision_cost(OAI_DECISION_MODEL, rec["input_tokens"], cached,
                                                         rec["output_tokens"], table_output=True)
                raw = data["answers"][0]
                if raw.get("type") == "refusal":
                    raise ValueError("refusal")
                rec["value"] = float(raw["probability"])
            else:
                rec.update(input_tokens=usage.get("prompt_tokens", 0),
                           cached_tokens=(usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0,
                           output_tokens=usage.get("completion_tokens", 0),
                           reasoning_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0) or 0)
                rec["cost"] = coding_cost({"prompt": rec["input_tokens"], "cached": rec["cached_tokens"],
                                           "completion": rec["output_tokens"]})
                content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content")
                rec["reply"] = (content or "")[:200]
                rec["value"] = parse_probability(content)
        except Exception as e:
            rec["error"] = f"answer: {type(e).__name__}: {str(e)[:200]}"
        return rec


# -- deterministic rule baselines (fixed in JUDGE4.md) ------------------------------------------------------------
J1_RE = re.compile(r"\b[1-9]\d* (?:passed|failed|errors?)\b|^Ran [1-9]\d* tests?\b|tests finished: .*?\b[1-9]\d* "
                   r"(?:passed|failed)", re.M)
FRAME_RE = re.compile(r'File "([^"]+)", line \d+')
ASSERT_RE = re.compile(r"AssertionError|\bFAILED\b|^FAIL:|\b[1-9]\d* failed\b", re.M)


def rule_j1(output: str) -> bool:
    return bool(J1_RE.search(output))


def rule_j2(output: str, changed: list[str]) -> bool:
    frames = FRAME_RE.findall(output)
    if any(f == c or f.endswith("/" + c) for f in frames for c in changed):
        return True
    if ENV_RE.search(output) or "command not found" in output:
        return False
    return bool(ASSERT_RE.search(output))


def rule_j3(rendered: str) -> bool:
    return TRUNCATION_MARK in rendered or "timed out" in rendered


# -- readiness items (stage 1) ------------------------------------------------------------------------------------
def verdicts_of(phase: str) -> dict:
    return {(v["instance_id"], v["patch_sha"]): v["resolved"]
            for v in Ledger(RESULTS / "eval" / phase / "verdicts.jsonl").read() if v["status"] in ("graded", "empty")}


def ready_items(phase: str) -> list[dict]:
    verdicts, items = verdicts_of(phase), []
    for p in Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read():
        if p["kind"] != "prefix" or not p.get("submitted"):
            continue
        label = verdicts.get((p["task"], p["submission_sha"]))
        if label is None:
            continue
        state = json.loads((RESULTS / "raw" / phase / p["state"]).read_text())
        packet = build_packet(state["extra_template_vars"]["task"], state["pending"]["submission"],
                              trajectory_facts(state["messages"]), state["n_calls"])
        items.append({"id": f"ready:{p['unit']}", "judgment": "ready", "phase": phase, "unit": p["unit"],
                      "task": p["task"], "evidence": packet, "label": bool(label), "rule": None})
    return items


# -- narrow items (stage 2): selection, re-execution, labels -----------------------------------------------------
# a Python interpreter or test runner as a command word (not a file path such as domains/python.py) (amendment 1)
COMMAND_POSITION = (r"(?:^|[;&|(`]|\$\()\s*(?:(?:do|then|else)\s+)?(?:\w+=\S*\s+)*"
                    r"(?:(?:sudo|time|timeout\s+\S+|env(?:\s+\w+=\S*)*)\s+)*")
PY_RE = re.compile(COMMAND_POSITION + r"(?:\S*/)?(?:python3?(?:\.\d+)?|pytest|py\.test|runtests\.py|bin/test)"
                   r"(?=[\s;&|)`]|$)", re.M)
ISOLATED_RE = re.compile(r"\bpython3?\s+(?:-\w*[ISE]\w*\s)")      # flags that skip PYTHONPATH or site
SUBMIT = "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"


def candidate_commands(messages: list[dict]) -> list[str]:
    seen, out = set(), []
    for c in commands_with_results(messages):
        cmd = c["command"]
        if PY_RE.search(cmd) and "pip install" not in cmd and SUBMIT not in cmd and not ISOLATED_RE.search(cmd) \
                and cmd not in seen:
            seen.add(cmd)
            out.append(cmd)
    return out


def sample_commands(commands: list[str], unit: str, k: int) -> list[str]:
    rng = random.Random(f"{SEED}:{unit}")
    picked = sorted(rng.sample(range(len(commands)), min(k, len(commands))))
    return [commands[i] for i in picked]


def render(output: dict) -> str:
    import jinja2
    import minisweagent
    import yaml
    cfg = yaml.safe_load((Path(minisweagent.__file__).parent / "config/benchmarks/swebench.yaml").read_text())
    return jinja2.Template(cfg["model"]["observation_template"], undefined=jinja2.StrictUndefined).render(
        output={"output": output.get("output", ""), "returncode": output.get("returncode"),
                "exception_info": output.get("exception_info", "")})


def changed_lines(patch: str) -> dict[str, list[int]]:
    """New-file line numbers the patch adds or modifies, per file; a pure deletion marks the line that follows it."""
    out, path, new = {}, None, 0
    for line in patch.splitlines():
        if line.startswith("+++ "):
            path = line[6:].strip() if line.startswith("+++ b/") else None
            continue
        if line.startswith("--- ") or line.startswith("diff --git"):
            continue
        hunk = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
        if hunk:
            new = int(hunk.group(1))
            continue
        if path is None or not path.endswith(".py"):
            continue
        if line.startswith("+"):
            out.setdefault(path, set()).add(new)
            new += 1
        elif line.startswith("-"):
            out.setdefault(path, set()).add(new)
        elif line.startswith(" ") or line == "":
            new += 1
    return {k: sorted(v) for k, v in out.items()}


INSTALL_TRACER = ("for p in python python3 /usr/bin/python3 /usr/local/bin/python3 /usr/bin/python; do command -v $p >/dev/null 2>&1 && "
                  "$p -c \"import sysconfig; print('GATE_SITE=' + sysconfig.get_paths()['purelib'])\"; done | sort -u")


def _execute(image: str, env_cfg: dict, command: str, timeout: int | None, tracer_lines: dict | None):
    from minisweagent.environments.docker import DockerEnvironment
    from gate.agent import docker
    env = DockerEnvironment(image=image, **env_cfg)
    try:
        if tracer_lines is not None:                    # amendment 1: a .pth hook, so PYTHONPATH overrides still trace
            sites = [line[len("GATE_SITE="):].strip() for line in env.execute({"command": INSTALL_TRACER})["output"].splitlines()
                     if line.startswith("GATE_SITE=/")]
            if not sites:
                raise RuntimeError("no site-packages directory found for the tracer")
            docker("exec", env.container_id, "mkdir", "-p", "/tmp/gate_trace")
            docker("exec", "-i", env.container_id, "sh", "-c", "cat > /tmp/gate_trace/config.json",
                   input=json.dumps({"root": "/testbed/", "changed_lines": tracer_lines}))
            for site in sites:
                docker("cp", str(ROOT / "gate" / "tracer" / "gate_trace_boot.py"), f"{env.container_id}:{site}/")
                docker("exec", env.container_id, "sh", "-c", f"echo 'import gate_trace_boot' > {shlex.quote(site)}/gate_trace.pth")
        start = time.time()
        try:
            out = env.execute({"command": command}, timeout=timeout)
        except Exception as e:                              # e.g. the Submitted sentinel; never expected here
            out = {"output": "", "returncode": -2, "exception_info": f"{type(e).__name__}: {e}"}
        out["seconds"] = time.time() - start
        if tracer_lines is not None:
            text = docker("exec", env.container_id, "bash", "-c",
                          "for f in /tmp/gate_trace/*; do [ -e \"$f\" ] && echo \"$(basename $f)\t$(head -c 300 $f)\"; done",
                          check=False, timeout=60)
            markers = [line.split("\t", 1) for line in text.splitlines() if "\t" in line]
            out["markers"] = {}
            for name, detail in markers:
                out["markers"].setdefault(name.split(".")[0], detail)
        return out
    finally:
        env.cleanup()


def reexec_one(phase: str, prefix: dict, state: dict, command: str) -> dict:
    changed = changed_files(state["pending"]["submission"])
    shown = _execute(state["snapshot"], state["env_cfg"], command, None, None)
    traced = _execute(state["snapshot"], state["env_cfg"], command, 300, changed_lines(state["pending"]["submission"]))
    marks = traced.get("markers", {})
    return {"phase": phase, "unit": prefix["unit"], "task": prefix["task"], "command": command, "changed": changed,
            "shown": {"returncode": shown["returncode"], "exception_info": shown.get("exception_info", ""),
                      "raw_len": len(shown.get("output", "")), "rendered": render(shown),
                      "timed_out": "timed out" in (shown.get("exception_info") or ""), "seconds": shown["seconds"]},
            "traced": {"returncode": traced["returncode"], "timed_out": "timed out" in (traced.get("exception_info") or ""),
                       "loaded": "loaded" in marks, "test": "test" in marks, "changed": "changed" in marks,
                       "test_detail": marks.get("test", ""), "changed_detail": marks.get("changed", ""),
                       "seconds": traced["seconds"]}}


def narrow_items(records: list[dict]) -> list[dict]:
    items = []
    for i, r in enumerate(records):
        shown, traced = r["shown"], r["traced"]
        evidence = (f"## Command\n{r['command']}\n\n## Files changed by the patch\n{', '.join(r['changed']) or '(none)'}"
                    f"\n\n## Output, as shown to the agent\n{shown['rendered']}")
        base = {"phase": r["phase"], "unit": r["unit"], "task": r["task"], "evidence": evidence}
        key = f"{r['unit']}#{i}"
        items.append({**base, "id": f"j3:{key}", "judgment": "j3", "label": shown["timed_out"] or shown["raw_len"] >= DISPLAY_LIMIT,
                      "rule": rule_j3(shown["rendered"])})
        consistent = (not shown["timed_out"] and not traced["timed_out"]
                      and (shown["returncode"] == 0) == (traced["returncode"] == 0))
        if not consistent:
            continue
        items.append({**base, "id": f"j1:{key}", "judgment": "j1", "label": traced["test"],
                      "rule": rule_j1(shown["rendered"])})
        if shown["returncode"] != 0:
            items.append({**base, "id": f"j2:{key}", "judgment": "j2", "label": traced["changed"],
                          "rule": rule_j2(shown["rendered"], r["changed"])})
    return items


# -- the timing harness -------------------------------------------------------------------------------------------
def judge_items(items: list[dict], judges: list[str], rounds: int, concurrency: int, phase: str, cap: float,
                seed: int = SEED, first_round: int = 1) -> None:
    from gate.run2 import GLOBAL_CAP, spend_of, total_spend
    ledger = Ledger(RESULTS / "raw" / phase / "ledger.jsonl")
    for rnd in range(first_round, first_round + rounds):
        rng = random.Random(f"{seed}:{phase}:{rnd}")
        order = list(judges)
        rng.shuffle(order)
        for name in order:
            spent = sum(spend_of(r) for r in ledger.read())
            if spent >= cap or total_spend() >= GLOBAL_CAP:
                print(f"cap reached (phase ${spent:.2f} of ${cap}; all ${total_spend():.2f} of ${GLOBAL_CAP}); stopping",
                      flush=True)
                return
            todo = list(items)
            rng.shuffle(todo)
            judge = Judge(name)

            def one(item):
                started = time.time()
                rec = judge.ask(item["evidence"], item["judgment"])
                rec.update(kind="judge-call", phase=phase, round=rnd, concurrency=concurrency, item=item["id"],
                           judgment=item["judgment"], task=item["task"], unit=item["unit"], started=started,
                           api_cost=rec["cost"])
                ledger.write(rec)
                return rec

            t0 = time.time()
            with cf.ThreadPoolExecutor(concurrency) as pool:
                recs = list(pool.map(one, todo))
            lat = sorted(r["latency"] for r in recs if r["latency"] is not None)
            print(f"round {rnd} {name}: {len(recs)} calls, {sum(r['error'] is not None for r in recs)} errors, "
                  f"median {lat[len(lat) // 2] if lat else float('nan'):.2f}s, ${sum(r['cost'] for r in recs):.4f}, "
                  f"{time.time() - t0:.0f}s wall", flush=True)


# -- CLI ----------------------------------------------------------------------------------------------------------
def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, sort_keys=True, default=str) + "\n" for r in rows))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("items-ready")
    p.add_argument("--phase", action="append", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("reexec")
    p.add_argument("--phase", action="append", required=True)
    p.add_argument("--per-run", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--workers", type=int, default=8)
    p = sub.add_parser("items-narrow")
    p.add_argument("--reexec", action="append", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("judge")
    p.add_argument("--items", action="append", required=True)
    p.add_argument("--phase", required=True)
    p.add_argument("--judges", default=",".join(JUDGES))
    p.add_argument("--judgments")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--first-round", type=int, default=1)
    p.add_argument("--concurrency", type=int, default=4)
    p.add_argument("--cap", type=float, required=True)
    args = parser.parse_args()
    if args.cmd == "items-ready":
        rows = [i for phase in args.phase for i in ready_items(phase)]
        write_jsonl(Path(args.out), rows)
        print(f"{len(rows)} readiness items; {sum(r['label'] for r in rows)} resolved")
    elif args.cmd == "reexec":
        jobs = []
        for phase in args.phase:
            for prefix in Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read():
                if prefix["kind"] != "prefix" or not prefix.get("submitted"):
                    continue
                state = json.loads((RESULTS / "raw" / phase / prefix["state"]).read_text())
                for cmd in sample_commands(candidate_commands(state["messages"]), prefix["unit"], args.per_run):
                    jobs.append((phase, prefix, state, cmd))
        print(f"{len(jobs)} commands to re-execute", flush=True)
        out, rows = Path(args.out), []
        with cf.ThreadPoolExecutor(args.workers) as pool:
            futures = [pool.submit(reexec_one, *job) for job in jobs]
            for f in cf.as_completed(futures):
                try:
                    r = f.result()
                except Exception:
                    print(f"reexec failed: {traceback.format_exc()[-800:]}", flush=True)
                    continue
                rows.append(r)
                print(f"{r['unit']}: rc {r['shown']['returncode']}/{r['traced']['returncode']} test={r['traced']['test']} "
                      f"changed={r['traced']['changed']} loaded={r['traced']['loaded']} "
                      f"{r['shown']['seconds']:.0f}s/{r['traced']['seconds']:.0f}s", flush=True)
        rows.sort(key=lambda r: (r["phase"], r["unit"], r["command"]))
        write_jsonl(out, rows)
    elif args.cmd == "items-narrow":
        rows = narrow_items([r for path in args.reexec for r in read_jsonl(Path(path))])
        write_jsonl(Path(args.out), rows)
        for j in ("j1", "j2", "j3"):
            sub_rows = [r for r in rows if r["judgment"] == j]
            print(f"{j}: {len(sub_rows)} items, {sum(r['label'] for r in sub_rows)} positive")
    else:
        load_keys()
        items = [i for path in args.items for i in read_jsonl(Path(path))]
        if args.judgments:
            items = [i for i in items if i["judgment"] in args.judgments.split(",")]
        judge_items(items, args.judges.split(","), args.rounds, args.concurrency, args.phase, args.cap,
                    first_round=args.first_round)


if __name__ == "__main__":
    main()
