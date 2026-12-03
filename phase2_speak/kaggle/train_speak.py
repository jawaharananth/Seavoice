"""SeaVoice Phase 2 on a Kaggle T4: three ways for a small LM to write the safety message.

  base   Qwen3-1.7B, prompted only (no fine-tuning)
  plain  LoRA fine-tune that writes the real numbers and guideline text itself
  slot   LoRA fine-tune that writes slot pointers ({WIND}, {GUIDE:G05}); values are filled
         in afterwards by code, so the model cannot invent or swap them

Outputs /kaggle/working/generations.jsonl (eval rows + gen_base / gen_plain / gen_slot)
and the two LoRA adapters. Verification and metrics run locally (evaluate.py).
"""
import os, sys, json, time, glob, random, subprocess, traceback
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers==4.51.3", "peft==0.15.2", "accelerate"], check=False)
import torch, torch.nn.functional as F
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import LoraConfig, get_peft_model

W = "/kaggle/working"; DEV = "cuda"; MID = "Qwen/Qwen3-1.7B"
random.seed(0); torch.manual_seed(0)
log = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)
src = glob.glob("/kaggle/input/**/train.jsonl", recursive=True)[0]
D = os.path.dirname(src)
train = [json.loads(l) for l in open(f"{D}/train.jsonl", encoding="utf-8")]
ev = [json.loads(l) for l in open(f"{D}/eval.jsonl", encoding="utf-8")]
log("train", len(train), "eval", len(ev))

tok = AutoTokenizer.from_pretrained(MID); tok.padding_side = "left"
if tok.pad_token is None: tok.pad_token = tok.eos_token
model = AutoModelForCausalLM.from_pretrained(MID, torch_dtype=torch.float16).to(DEV)
model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
model.enable_input_require_grads()

def prompt_text(r, mode):
    sys_msg = r["system"] + (" Write numbers, directions and the guideline ONLY as slots like {WIND}, {DIR}, "
                             "{GUIDE:G05}." if mode == "slot" else "")
    msgs = [{"role": "system", "content": sys_msg}, {"role": "user", "content": r["prompt"]}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)

@torch.no_grad()
def generate(m, mode, bs=16, max_new=320):
    m.eval(); out = []
    order = sorted(range(len(ev)), key=lambda i: len(ev[i]["prompt"]))
    res = [None] * len(ev)
    for i in range(0, len(order), bs):
        idx = order[i:i + bs]
        x = tok([prompt_text(ev[j], mode) for j in idx], return_tensors="pt", padding=True).to(DEV)
        with torch.autocast("cuda", dtype=torch.float16):
            y = m.generate(**x, max_new_tokens=max_new, do_sample=False, pad_token_id=tok.pad_token_id)
        for j, seq in zip(idx, y):
            res[j] = tok.decode(seq[x["input_ids"].shape[1]:], skip_special_tokens=True).strip()
    return res

def train_lora(mode, epochs=1, bs=4, acc=4, lr=2e-4):
    peft = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                          target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    for p in peft.parameters():
        if p.requires_grad: p.data = p.data.float()
    params = [p for p in peft.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=0.0)
    scaler = torch.amp.GradScaler("cuda")
    tgt = "target_slot" if mode == "slot" else "target_plain"
    ex = []
    for r in train:
        p = tok(prompt_text(r, mode), add_special_tokens=False)["input_ids"]
        t = tok(r[tgt] + "<|im_end|>", add_special_tokens=False)["input_ids"]
        ex.append((p + t)[:1024]); ex[-1] = (ex[-1], min(len(p), len(ex[-1])))
    total = epochs * len(ex) // (bs * acc); step = 0
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=total + 5, pct_start=0.05)
    peft.train(); t0 = time.time()
    for ep in range(epochs):
        random.shuffle(ex); run = []
        for i in range(0, len(ex) - bs + 1, bs):
            b = ex[i:i + bs]; L = max(len(s) for s, _ in b)
            ids = torch.full((len(b), L), tok.pad_token_id); lab = torch.full((len(b), L), -100); att = torch.zeros((len(b), L), dtype=torch.long)
            for k, (s, pl) in enumerate(b):
                ids[k, :len(s)] = torch.tensor(s); att[k, :len(s)] = 1; lab[k, pl:len(s)] = torch.tensor(s[pl:])
            ids, lab, att = ids.to(DEV), lab.to(DEV), att.to(DEV)
            with torch.autocast("cuda", dtype=torch.float16):
                logits = peft(input_ids=ids, attention_mask=att).logits
            loss = F.cross_entropy(logits[:, :-1].float().reshape(-1, logits.size(-1)), lab[:, 1:].reshape(-1), ignore_index=-100) / acc
            scaler.scale(loss).backward(); run.append(loss.item() * acc)
            if (i // bs + 1) % acc == 0:
                scaler.unscale_(opt); torch.nn.utils.clip_grad_norm_(params, 1.0)
                scaler.step(opt); scaler.update(); opt.zero_grad(set_to_none=True)
                if step < total + 4: sched.step()
                step += 1
            if (i // bs) % 100 == 0:
                log(f"{mode} it {i//bs} loss {sum(run[-50:])/len(run[-50:]):.3f} {time.time()-t0:.0f}s")
    return peft, time.time() - t0

meta = {}
try:
    log("base generation"); gens_base = generate(model, "plain")
except Exception:
    gens_base = [""] * len(ev); meta["base_error"] = traceback.format_exc()
for r, g in zip(ev, gens_base): r["gen_base"] = g
for mode in ("plain", "slot"):
    try:
        peft, secs = train_lora(mode); meta[f"{mode}_train_seconds"] = secs
        log(mode, "generation"); gens = generate(peft, mode)
        for r, g in zip(ev, gens): r[f"gen_{mode}"] = g
        peft.save_pretrained(f"{W}/lora_{mode}")
        model = peft.unload()                                    # back to the clean base for the next run
    except Exception:
        meta[f"{mode}_error"] = traceback.format_exc(); print(meta[f"{mode}_error"])
        for r in ev: r.setdefault(f"gen_{mode}", "")
    with open(f"{W}/generations.jsonl", "w", encoding="utf-8") as f:
        for r in ev: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    json.dump(meta, open(f"{W}/meta.json", "w"), indent=2)
log("DONE")
