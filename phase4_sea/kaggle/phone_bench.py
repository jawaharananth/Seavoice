"""SeaVoice Phase 4 on a Kaggle CPU machine limited to 4 threads (a stand-in for a phone; real
ARM phone numbers need a device).

  A. LLM on CPU (llama.cpp, 4 threads): Qwen3-1.7B and Qwen3-0.6B at Q8_0 / Q4_K_M / Q3_K_M.
     Speed and memory depend only on size and precision, not on the LoRA weights, so base
     models are benchmarked with the real SeaVoice prompts. Time to process the prompt,
     generation speed, latency for a 160-token message, peak memory.
  B. Tamil TTS (facebook/mms-tts-tam, VITS) on 4 threads: real-time factor; which characters
     of the verified text the model CANNOT voice (digits, Latin letters).
  C. Speech round trip: TTS -> Tamil ASR (facebook/mms-1b-all, Tamil adapter). Compare raw
     verified text vs the speakable (verbalised) form: character error rate, and whether the
     NUMBERS and the ACTION survive into what a listener would hear.
Outputs /kaggle/working/phone_results.json and sample wav files.
"""
import os, sys, json, glob, time, re, subprocess, urllib.request, traceback, shutil
os.environ.update(USE_TF="0", TRANSFORMERS_NO_TF="1", USE_JAX="0", USE_TORCH="1")   # TF on this image breaks imports
from difflib import SequenceMatcher
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--force-reinstall", "--no-deps", "transformers==4.57.1"], check=False)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "huggingface_hub>=0.34,<1.0", "tokenizers>=0.22,<0.23", "safetensors"], check=False)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "accelerate", "sentencepiece",
                "gguf", "soundfile", "uroman"], check=False)
import numpy as np, torch
torch.set_num_threads(4)
W, T = "/kaggle/working", "/tmp/pb"; os.makedirs(T, exist_ok=True)
log = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)
for f in ("eval_subset.jsonl", "tamil_numbers.py"):
    sys.path.insert(0, os.path.dirname(glob.glob(f"/kaggle/input/**/{f}", recursive=True)[0]))
from tamil_numbers import speakable, number_words
EVAL = [json.loads(l) for l in open(glob.glob("/kaggle/input/**/eval_subset.jsonl", recursive=True)[0], encoding="utf-8")]
TA = [r for r in EVAL if r["lang"] == "ta"]
RES = {"note": "x86 CPU limited to 4 threads as a phone stand-in; not an ARM phone measurement"}
save = lambda: json.dump(RES, open(f"{W}/phone_results.json", "w"), indent=2, ensure_ascii=False)

# ---------------- A. LLM on CPU ----------------
try:
    from transformers import AutoTokenizer, AutoModelForCausalLM
    LC = "/tmp/llama.cpp"; t0 = time.time()
    subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/ggml-org/llama.cpp", LC], check=True)
    subprocess.run(["cmake", "-S", LC, "-B", f"{LC}/build", "-DLLAMA_CURL=OFF", "-DCMAKE_BUILD_TYPE=Release"],
                   check=True, capture_output=True)
    subprocess.run(["cmake", "--build", f"{LC}/build", "-j", "4", "--target", "llama-server", "llama-quantize"],
                   check=True, capture_output=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r",
                    f"{LC}/requirements/requirements-convert_hf_to_gguf.txt"], check=False)
    log(f"llama.cpp CPU build {time.time()-t0:.0f}s")
    RES["llm"] = {}
    for size, mid in {"1.7B": "Qwen/Qwen3-1.7B", "0.6B": "Qwen/Qwen3-0.6B"}.items():
        tok = AutoTokenizer.from_pretrained(mid)
        hf = f"{T}/hf"; shutil.rmtree(hf, ignore_errors=True)
        AutoModelForCausalLM.from_pretrained(mid, torch_dtype=torch.float16).save_pretrained(hf); tok.save_pretrained(hf)
        f16 = f"{T}/f16.gguf"
        subprocess.run([sys.executable, f"{LC}/convert_hf_to_gguf.py", hf, "--outfile", f16, "--outtype", "f16"],
                       check=True, capture_output=True)
        prompts = []
        for r in TA[:10]:
            s = r["system"] + " Write numbers, directions and the guideline ONLY as slots like {WIND}, {DIR}, {GUIDE:G05}."
            prompts.append(tok.apply_chat_template([{"role": "system", "content": s}, {"role": "user", "content": r["prompt"]}],
                                                   tokenize=False, add_generation_prompt=True, enable_thinking=False))
        for q in ("Q8_0", "Q4_K_M", "Q3_K_M"):
            g = f"{T}/{q}.gguf"
            subprocess.run([f"{LC}/build/bin/llama-quantize", f16, g, q], check=True, capture_output=True)
            p = subprocess.Popen([f"{LC}/build/bin/llama-server", "-m", g, "-ngl", "0", "-t", "4", "-c", "4096",
                                  "-np", "1", "--port", "8090"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(240):
                try:
                    if json.load(urllib.request.urlopen("http://127.0.0.1:8090/health", timeout=2)).get("status") == "ok": break
                except Exception: pass
                time.sleep(1)
            pe, pg, lat, ntok = [], [], [], []
            for pr in prompts:
                body = json.dumps({"prompt": pr, "n_predict": 160, "temperature": 0, "ignore_eos": True,
                                   "cache_prompt": False}).encode()
                t1 = time.time()
                r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090/completion", body,
                                                     {"Content-Type": "application/json"}), timeout=600))
                lat.append(time.time() - t1); tm = r.get("timings", {})
                pe.append(tm.get("prompt_per_second", 0)); pg.append(tm.get("predicted_per_second", 0)); ntok.append(tm.get("prompt_n", 0))
            peak = 0
            try:
                peak = int(re.search(r"VmHWM:\s+(\d+)", open(f"/proc/{p.pid}/status").read()).group(1)) / 1024
            except Exception: pass
            p.terminate(); p.wait()
            RES["llm"][f"{size}_{q}"] = dict(size_mb=os.path.getsize(g) / 1e6, prompt_tokens=float(np.mean(ntok)),
                                             prompt_tok_per_s=float(np.mean(pe)), gen_tok_per_s=float(np.mean(pg)),
                                             latency_s_160_tokens=float(np.mean(lat)), peak_ram_mb=peak)
            log(size, q, RES["llm"][f"{size}_{q}"]); save(); os.remove(g)
        os.remove(f16)
except Exception:
    RES["llm_error"] = traceback.format_exc()[-1500:]; save(); print(RES["llm_error"])

# ---------------- B + C. Tamil TTS and speech round trip ----------------
def norm(s):
    return re.sub(r"[\s\.,:;!?\-]", "", s)

def cer(h, r):
    h, r = norm(h), norm(r)
    if not r: return 0.0
    d = list(range(len(h) + 1))
    for i, rc in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hc in enumerate(h, 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (rc != hc)); prev, d[j] = d[j], cur
    return d[len(h)] / len(r)

def fuzzy_in(needle, hay, thr=0.75):
    n, h = norm(needle), norm(hay)
    if not n: return True
    best = 0.0
    for i in range(0, max(1, len(h) - len(n) + 1)):
        best = max(best, SequenceMatcher(None, n, h[i:i + len(n)]).ratio())
        if best >= thr: return True
    return False

ACTION_TA = ["திரும்புங்கள்", "செல்ல வேண்டாம்", "கவனமாக இருங்கள்", "இயல்பாக உள்ளது"]
try:
    from transformers import VitsModel, AutoTokenizer as AT, Wav2Vec2ForCTC, AutoProcessor
    import soundfile as sf
    tts = VitsModel.from_pretrained("facebook/mms-tts-tam").eval(); ttok = AT.from_pretrained("facebook/mms-tts-tam")
    vocab = set(ttok.get_vocab().keys())
    sr = tts.config.sampling_rate
    asr = Wav2Vec2ForCTC.from_pretrained("facebook/mms-1b-all", target_lang="tam", ignore_mismatched_sizes=True).eval()
    aproc = AutoProcessor.from_pretrained("facebook/mms-1b-all", target_lang="tam")
    out = {"raw": [], "speakable": []}; unvoiced = []; rtf = []
    for k, r in enumerate(TA):
        raw = r["target_plain"]; spk = speakable(raw)
        unvoiced.append(sum(1 for ch in raw if not ch.isspace() and ch not in vocab) / max(1, len(raw.replace(" ", ""))))
        nums = re.findall(r"\d+(?:\.\d+)?", raw)
        act = next((a for a in ACTION_TA if a in raw), None)
        for form, txt in (("raw", raw), ("speakable", spk)):
            x = ttok(txt, return_tensors="pt"); t1 = time.time()
            with torch.no_grad():
                wav = tts(**x).waveform[0].numpy()
            rtf.append((time.time() - t1) / (len(wav) / sr)) if form == "speakable" else None
            if k < 3: sf.write(f"{W}/sample_{k}_{form}.wav", wav, sr)
            a16 = wav if sr == 16000 else np.interp(np.linspace(0, len(wav), int(len(wav) * 16000 / sr)), np.arange(len(wav)), wav)
            inp = aproc(a16, sampling_rate=16000, return_tensors="pt")
            with torch.no_grad():
                hyp = aproc.decode(asr(**inp).logits[0].argmax(-1))
            out[form].append(dict(id=r["id"], cer=cer(hyp, spk), n_numbers=len(nums),
                                  numbers_heard=sum(fuzzy_in(number_words(n), hyp) for n in nums),
                                  action_heard=(fuzzy_in(act, hyp) if act else None), hyp=hyp))
        if k % 10 == 0: log("tts/asr", k, out["speakable"][-1]["cer"])
    def summ(L):
        nn = sum(x["n_numbers"] for x in L)
        acts = [x["action_heard"] for x in L if x["action_heard"] is not None]
        return dict(n=len(L), mean_cer=float(np.mean([x["cer"] for x in L])),
                    numbers_heard=sum(x["numbers_heard"] for x in L) / max(nn, 1),
                    action_heard=sum(acts) / max(len(acts), 1))
    RES["tts"] = dict(model="facebook/mms-tts-tam", sampling_rate=sr,
                      mean_share_of_chars_tts_cannot_voice_in_verified_text=float(np.mean(unvoiced)),
                      digits_in_vocab=sorted(set("0123456789") & vocab), real_time_factor_4_threads=float(np.mean(rtf)))
    RES["round_trip"] = {"asr_model": "facebook/mms-1b-all (tam)", "raw_text_to_speech": summ(out["raw"]),
                         "speakable_text_to_speech": summ(out["speakable"])}
    with open(f"{W}/round_trip.jsonl", "w", encoding="utf-8") as f:
        for form in out:
            for x in out[form]: f.write(json.dumps(dict(form=form, **x), ensure_ascii=False) + "\n")
    log("tts", RES["tts"]); log("round trip", RES["round_trip"])
except Exception:
    RES["tts_error"] = traceback.format_exc()[-1500:]; print(RES["tts_error"])
RES["finished"] = time.strftime("%Y-%m-%d %H:%M:%S"); save(); log("DONE")
