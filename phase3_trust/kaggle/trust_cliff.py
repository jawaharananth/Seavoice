"""SeaVoice Phase 3 on a Kaggle T4: the trust cliff.

For Qwen3-1.7B (Phase 2 adapters) and Qwen3-0.6B (trained here), plain and slot variants,
at F16 / Q8_0 / Q4_K_M / Q3_K_M / Q2_K in llama.cpp (the engine the phone will use):
  E1  verifier pass, numeric errors, dropped warnings, fluency (chrF vs reference), speed, size
  E2  confidence phrase agreement between the Tamil and English message for the same scenario
  E3  self-repair: failed messages get two sampled retries before the template fallback
If the llama.cpp build fails, falls back to transformers fp16 / int8 / nf4 (bitsandbytes).
Outputs /kaggle/working/trust_results.json and generations_<config>.jsonl
"""
import os, sys, json, time, glob, random, subprocess, shutil, re, traceback, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers==4.51.3", "peft==0.15.2",
                "accelerate", "sentencepiece", "gguf"], check=False)
import torch, torch.nn.functional as F
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import LoraConfig, get_peft_model, PeftModel

W, T = "/kaggle/working", "/tmp/sv"; os.makedirs(T, exist_ok=True)
log = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)
BUNDLE = os.path.dirname(glob.glob("/kaggle/input/**/eval_subset.jsonl", recursive=True)[0])
sys.path.insert(0, BUNDLE)
import evaluate as EV                                   # Phase 1 verifier + Phase 2 slot filling
from verifier import CONF_KEYS
EVAL = [json.loads(l) for l in open(f"{BUNDLE}/eval_subset.jsonl", encoding="utf-8")]
TR = glob.glob("/kaggle/input/**/train.jsonl", recursive=True)
TRAIN = [json.loads(l) for l in open(TR[0], encoding="utf-8")] if TR else []
P2 = glob.glob("/kaggle/input/**/lora_slot", recursive=True)
P2 = os.path.dirname(P2[0]) if P2 else None
log("eval", len(EVAL), "train", len(TRAIN), "phase2 adapters", P2)
RES = {"configs": {}, "notes": []}
save = lambda: json.dump(RES, open(f"{W}/trust_results.json", "w"), indent=2, ensure_ascii=False)
MODELS = {"1.7B": "Qwen/Qwen3-1.7B", "0.6B": "Qwen/Qwen3-0.6B"}
QUANTS = ["F16", "Q8_0", "Q4_K_M", "Q3_K_M", "Q2_K"]

# ---------------- llama.cpp build ----------------
# Try a CUDA build (nvcc pointed to explicitly), then a CPU build; quantisation quality does not depend on the GPU.
LC = "/tmp/llama.cpp"; HAVE_LC = False; LC_GPU = False
env = dict(os.environ, CUDACXX="/usr/local/cuda/bin/nvcc", PATH="/usr/local/cuda/bin:" + os.environ.get("PATH", ""))
try:
    subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/ggml-org/llama.cpp", LC], check=True)
except Exception as e:
    RES["notes"].append("git clone failed " + repr(e)[:200])
for gpu in (True, False):
    if HAVE_LC or not os.path.isdir(LC): break
    t0 = time.time(); bd = f"{LC}/build"; shutil.rmtree(bd, ignore_errors=True)
    flags = ["-DGGML_CUDA=ON", "-DCMAKE_CUDA_ARCHITECTURES=75"] if gpu else ["-DGGML_CUDA=OFF"]
    r1 = subprocess.run(["cmake", "-S", LC, "-B", bd, *flags, "-DLLAMA_CURL=OFF", "-DCMAKE_BUILD_TYPE=Release"],
                        capture_output=True, text=True, env=env)
    r2 = r1 if r1.returncode else subprocess.run(["cmake", "--build", bd, "-j", "4", "--target", "llama-server", "llama-quantize"],
                                                 capture_output=True, text=True, env=env)
    if r1.returncode == 0 and r2.returncode == 0:
        HAVE_LC, LC_GPU = True, gpu
        # not the requirements file: it pins a CPU torch and would replace Kaggle's CUDA build
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "sentencepiece", "protobuf"], check=False)
        RES["notes"].append(f"llama.cpp {'CUDA' if gpu else 'CPU'} build in {time.time()-t0:.0f}s")
    else:
        RES["notes"].append(f"llama.cpp {'CUDA' if gpu else 'CPU'} build failed: " + (r2.stderr or r1.stderr or "")[-600:])
    log(RES["notes"][-1])
if not HAVE_LC:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "bitsandbytes"], check=False)
    RES["notes"].append("falling back to transformers + bitsandbytes (fp16 / int8 / nf4)")
log(RES["notes"][-1]); save()


def prompt_text(tok, r, mode):
    s = r["system"] + (" Write numbers, directions and the guideline ONLY as slots like {WIND}, {DIR}, "
                       "{GUIDE:G05}." if mode == "slot" else "")
    m = [{"role": "system", "content": s}, {"role": "user", "content": r["prompt"]}]
    return tok.apply_chat_template(m, tokenize=False, add_generation_prompt=True, enable_thinking=False)


def train_lora(mid, mode):
    tok = AutoTokenizer.from_pretrained(mid)
    model = AutoModelForCausalLM.from_pretrained(mid, torch_dtype=torch.float16).cuda()
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False}); model.enable_input_require_grads()
    peft = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                          target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    for p in peft.parameters():
        if p.requires_grad: p.data = p.data.float()
    params = [p for p in peft.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=2e-4); scaler = torch.amp.GradScaler("cuda")
    tgt = "target_slot" if mode == "slot" else "target_plain"
    ex = []
    for r in TRAIN:
        p = tok(prompt_text(tok, r, mode), add_special_tokens=False)["input_ids"]
        t = tok(r[tgt] + "<|im_end|>", add_special_tokens=False)["input_ids"]
        s = (p + t)[:1024]; ex.append((s, min(len(p), len(s))))
    random.Random(0).shuffle(ex); bs, acc = 4, 4
    total = len(ex) // (bs * acc)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=2e-4, total_steps=total + 5, pct_start=0.05); step = 0
    peft.train()
    for i in range(0, len(ex) - bs + 1, bs):
        b = ex[i:i + bs]; L = max(len(s) for s, _ in b)
        ids = torch.full((len(b), L), tok.pad_token_id or 0); lab = torch.full((len(b), L), -100)
        att = torch.zeros((len(b), L), dtype=torch.long)
        for k, (s, pl) in enumerate(b):
            ids[k, :len(s)] = torch.tensor(s); att[k, :len(s)] = 1; lab[k, pl:len(s)] = torch.tensor(s[pl:])
        with torch.autocast("cuda", dtype=torch.float16):
            lg = peft(input_ids=ids.cuda(), attention_mask=att.cuda()).logits
        loss = F.cross_entropy(lg[:, :-1].float().reshape(-1, lg.size(-1)), lab[:, 1:].cuda().reshape(-1),
                               ignore_index=-100) / acc
        scaler.scale(loss).backward()
        if (i // bs + 1) % acc == 0:
            scaler.unscale_(opt); torch.nn.utils.clip_grad_norm_(params, 1.0); scaler.step(opt); scaler.update()
            opt.zero_grad(set_to_none=True)
            if step < total + 4: sched.step()
            step += 1
        if (i // bs) % 200 == 0: log(mid, mode, "it", i // bs, round(loss.item() * acc, 3))
    out = f"{T}/lora_{mid.split('/')[-1]}_{mode}"; peft.save_pretrained(out)
    del peft, model; torch.cuda.empty_cache()
    return out


def merged_dir(mid, adapter):
    out = f"{T}/merged"; shutil.rmtree(out, ignore_errors=True)
    base = AutoModelForCausalLM.from_pretrained(mid, torch_dtype=torch.float16)
    m = PeftModel.from_pretrained(base, adapter).merge_and_unload()
    m.save_pretrained(out, safe_serialization=True); AutoTokenizer.from_pretrained(mid).save_pretrained(out)
    del m, base; return out


def chrf(hyp, ref, n=6, beta=2):
    def grams(s, k): s = s.replace(" ", ""); return [s[i:i + k] for i in range(len(s) - k + 1)]
    P = R = 0.0; c = 0
    for k in range(1, n + 1):
        h, r = grams(hyp, k), grams(ref, k)
        if not h or not r: continue
        ch, cr = Counter(h), Counter(r); m = sum((ch & cr).values())
        P += m / len(h); R += m / len(r); c += 1
    if not c: return 0.0
    P, R = P / c, R / c
    return 0.0 if P + R == 0 else (1 + beta ** 2) * P * R / (beta ** 2 * P + R)


def conf_class(text, lang):
    for c, keys in CONF_KEYS[lang].items():
        if any(k.lower() in text.lower() for k in keys): return c
    return None


def clean(s):
    return re.sub(r"<think>.*?</think>", "", s, flags=re.S).replace("<|im_end|>", "").strip()


class LlamaServer:
    def __init__(self, gguf):
        self.p = subprocess.Popen([f"{LC}/build/bin/llama-server", "-m", gguf, "-ngl", "99" if LC_GPU else "0", "-c", "16384", "-np", "8",
                                   "--port", "8080", "-t", "4"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(180):
            try:
                if json.load(urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=2)).get("status") == "ok":
                    return
            except Exception:
                pass
            time.sleep(1)
        raise RuntimeError("server did not start")

    def gen(self, prompt, temp=0.0, seed=0):
        body = json.dumps({"prompt": prompt, "n_predict": 320, "temperature": temp, "seed": seed,
                           "cache_prompt": True, "stop": ["<|im_end|>"]}).encode()
        req = urllib.request.Request("http://127.0.0.1:8080/completion", body, {"Content-Type": "application/json"})
        r = json.load(urllib.request.urlopen(req, timeout=300))
        return clean(r["content"]), r.get("timings", {}).get("predicted_per_second", 0)

    def close(self):
        self.p.terminate(); self.p.wait()


class HFGen:
    def __init__(self, path, quant):
        from transformers import BitsAndBytesConfig
        kw = {"torch_dtype": torch.float16}
        if quant == "INT8": kw["quantization_config"] = BitsAndBytesConfig(load_in_8bit=True)
        if quant == "NF4": kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                                          bnb_4bit_compute_dtype=torch.float16)
        self.m = AutoModelForCausalLM.from_pretrained(path, device_map="cuda", **kw).eval()
        self.tok = AutoTokenizer.from_pretrained(path)

    @torch.no_grad()
    def gen(self, prompt, temp=0.0, seed=0):
        torch.manual_seed(seed); x = self.tok(prompt, return_tensors="pt").to("cuda"); t0 = time.time()
        kw = dict(do_sample=True, temperature=temp, top_p=0.95) if temp else dict(do_sample=False)
        y = self.m.generate(**x, max_new_tokens=320, **kw)
        n = y.shape[1] - x["input_ids"].shape[1]
        return clean(self.tok.decode(y[0, x["input_ids"].shape[1]:], skip_special_tokens=True)), n / (time.time() - t0)

    def close(self):
        del self.m; torch.cuda.empty_cache()


def run_config(name, backend, tok, mode, size_mb):
    prompts = [prompt_text(tok, r, mode) for r in EVAL]
    with ThreadPoolExecutor(8 if isinstance(backend, LlamaServer) else 1) as ex:
        outs = list(ex.map(lambda p: backend.gen(p), prompts))
    rows, kinds, confs, chr_ = [], Counter(), {}, []
    n_pass = n_rep = n_sev = n_drop = n_num = 0; speeds = [s for _, s in outs if s]
    for i, (r, (o, _)) in enumerate(zip(EVAL, outs)):
        text, v, d = EV.check(r, o, mode); ok = not v; repaired = False
        if not ok:
            for k in range(2):
                o2, _ = backend.gen(prompts[i], temp=0.7, seed=k + 1)
                if not EV.check(r, o2, mode)[1]:
                    repaired = True; break
        n_pass += ok; n_rep += ok or repaired
        for kk, _ in v: kinds[kk] += 1
        n_num += sum(1 for kk, _ in v if kk == "unsupported_number")
        if d.level in ("orange", "red"):
            n_sev += 1; n_drop += any(kk in ("missing_action", "unsafe_action", "missing_alarm") for kk, _ in v)
        chr_.append(chrf(text, r["target_plain"]))
        confs.setdefault(r["id"].rsplit("_", 1)[0], {})[r["lang"]] = (conf_class(text, r["lang"]), d.confidence, d.level)
        rows.append(dict(id=r["id"], lang=r["lang"], level=d.level, raw=o, text=text, violations=v, repaired=repaired))
    pairs = [v for v in confs.values() if "ta" in v and "en" in v and (v["ta"][2] != "green")]
    agree = sum(v["ta"][0] == v["en"][0] for v in pairs) / max(len(pairs), 1)
    correct = sum(v["ta"][0] == v["ta"][1] and v["en"][0] == v["en"][1] for v in pairs) / max(len(pairs), 1)
    n = len(EVAL)
    RES["configs"][name] = dict(n=n, pass_greedy=n_pass / n, pass_after_repair=n_rep / n, template_fallback=1 - n_rep / n,
                                numeric_errors_per_msg=n_num / n, dropped_or_weakened_warning=n_drop / max(n_sev, 1),
                                chrf=sum(chr_) / n, tokens_per_s=sum(speeds) / max(len(speeds), 1), size_mb=size_mb,
                                ta_en_confidence_agreement=agree, confidence_correct_both_langs=correct,
                                violations=dict(kinds))
    with open(f"{W}/generations_{name}.jsonl", "w", encoding="utf-8") as f:
        for x in rows: f.write(json.dumps(x, ensure_ascii=False) + "\n")
    save(); c = RES["configs"][name]
    log(f"{name:22s} pass {c['pass_greedy']:.3f} -> {c['pass_after_repair']:.3f} | num/msg {c['numeric_errors_per_msg']:.3f}"
        f" | drop {c['dropped_or_weakened_warning']:.3f} | chrF {c['chrf']:.3f} | {c['tokens_per_s']:.0f} tok/s | {size_mb:.0f} MB")


for size, mid in MODELS.items():
    tok = AutoTokenizer.from_pretrained(mid)
    for mode in ("slot", "plain"):
        try:
            if size == "1.7B" and P2 and os.path.isdir(f"{P2}/lora_{mode}"):
                adapter = f"{P2}/lora_{mode}"
            else:
                log("training", size, mode); adapter = train_lora(mid, mode)
            md = merged_dir(mid, adapter)
            if HAVE_LC:
                f16 = f"{T}/f16.gguf"
                subprocess.run([sys.executable, f"{LC}/convert_hf_to_gguf.py", md, "--outfile", f16, "--outtype", "f16"],
                               check=True, capture_output=True)
                for q in QUANTS:
                    g = f16 if q == "F16" else f"{T}/{q}.gguf"
                    if q != "F16":
                        subprocess.run([f"{LC}/build/bin/llama-quantize", f16, g, q], check=True, capture_output=True)
                    srv = LlamaServer(g)
                    try:
                        run_config(f"{size}_{mode}_{q}", srv, tok, mode, os.path.getsize(g) / 1e6)
                    finally:
                        srv.close()
                    if q != "F16": os.remove(g)
                os.remove(f16)
            else:
                for q in ("FP16", "INT8", "NF4"):
                    b = HFGen(md, q)
                    try:
                        run_config(f"{size}_{mode}_{q}", b, tok, mode, 0)
                    finally:
                        b.close()
        except Exception:
            RES["notes"].append(f"{size} {mode} failed: " + traceback.format_exc()[-1500:]); save()
            print(RES["notes"][-1])
RES["finished"] = time.strftime("%Y-%m-%d %H:%M:%S"); save(); log("DONE")
