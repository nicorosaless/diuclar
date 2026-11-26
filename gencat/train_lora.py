"""LoRA SFT of Salamandra on the decision task (runs on MN5 in the vLLM container: torch + transformers + peft).

Loss only on the assistant JSON. Each model is trained in its own chat template, the same one vLLM
applies when serving, so train and inference formats match.

  python -m gencat.train_lora --model $WORK/models/salamandra-7b-instruct-2606 --out $WORK/out/ft-7b
"""
import argparse
import json
import math
import pathlib
import random
import time

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer


def encode(tok, row, max_len):
    msgs = row["messages"]
    prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    # Tokenise prompt+target together so the target's first token is the one seen at inference
    # (separately, SentencePiece would add a spurious "▁" before "{").
    ids = tok(prompt + msgs[-1]["content"] + "<|im_end|>", add_special_tokens=False)["input_ids"]
    if ids[: len(p_ids)] != p_ids or len(ids) > max_len:
        return None
    return ids, [-100] * len(p_ids) + ids[len(p_ids):]


def batches(data, tokens_per_batch, rng):
    """Length-bucketed batches under a padded-token budget."""
    order = sorted(range(len(data)), key=lambda i: len(data[i][0]))
    out, cur, longest = [], [], 0
    for i in order:
        longest_new = max(longest, len(data[i][0]))
        if cur and longest_new * (len(cur) + 1) > tokens_per_batch:
            out.append(cur)
            cur, longest_new = [], len(data[i][0])
        cur.append(i)
        longest = longest_new
    if cur:
        out.append(cur)
    rng.shuffle(out)
    return out


def collate(data, idx, pad_id, device):
    n = max(len(data[i][0]) for i in idx)
    ids = torch.full((len(idx), n), pad_id, dtype=torch.long)
    labels = torch.full((len(idx), n), -100, dtype=torch.long)
    mask = torch.zeros((len(idx), n), dtype=torch.long)
    for r, i in enumerate(idx):
        x, y = data[i]
        ids[r, : len(x)] = torch.tensor(x)
        labels[r, : len(y)] = torch.tensor(y)
        mask[r, : len(x)] = 1
    return ids.to(device), labels.to(device), mask.to(device)


@torch.no_grad()
def evaluate(model, data, pad_id, device, tokens_per_batch):
    model.eval()
    total, count = 0.0, 0
    for idx in batches(data, tokens_per_batch, random.Random(0)):
        ids, labels, mask = collate(data, idx, pad_id, device)
        out = model(input_ids=ids, attention_mask=mask, labels=labels)
        n = (labels[:, 1:] != -100).sum().item()
        total += out.loss.item() * n
        count += n
    model.train()
    return total / max(1, count)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data", default="data/build/sft")
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--rank", type=int, default=32)
    ap.add_argument("--tokens-per-batch", type=int, default=6144)
    ap.add_argument("--accum", type=int, default=5)
    ap.add_argument("--max-len", type=int, default=3072)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-minutes", type=float, default=0, help="stop early and save before the Slurm limit")
    args = ap.parse_args()
    torch.manual_seed(0)
    rng = random.Random(0)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    device = "cuda"

    tok = AutoTokenizer.from_pretrained(args.model)
    pad_id = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    rows = {s: [json.loads(l) for l in open(f"{args.data}/{s}.jsonl")] for s in ("train", "dev")}
    if args.limit:
        rows = {s: r[: args.limit] for s, r in rows.items()}
    data = {s: [e for e in (encode(tok, r, args.max_len) for r in rs) if e] for s, rs in rows.items()}
    print({s: len(d) for s, d in data.items()}, "examples; mean len",
          sum(len(x) for x, _ in data["train"]) / len(data["train"]), flush=True)

    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.bfloat16, attn_implementation="sdpa").to(device)
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(
        r=args.rank, lora_alpha=2 * args.rank, lora_dropout=0.05, task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    model.print_trainable_parameters()
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=0.0)

    per_epoch = len(batches(data["train"], args.tokens_per_batch, rng))
    total_steps = math.ceil(per_epoch * args.epochs / args.accum)
    warmup = max(1, int(0.03 * total_steps))
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / warmup) * 0.5 * (
        1 + math.cos(math.pi * min(1.0, s / total_steps))))
    print(f"dev loss before: {evaluate(model, data['dev'], pad_id, device, args.tokens_per_batch):.4f}", flush=True)

    step, micro, t0, log_loss = 0, 0, time.time(), []
    model.train()
    epoch = 0
    while step < total_steps:
        for idx in batches(data["train"], args.tokens_per_batch, rng):
            ids, labels, mask = collate(data["train"], idx, pad_id, device)
            loss = model(input_ids=ids, attention_mask=mask, labels=labels).loss / args.accum
            loss.backward()
            log_loss.append(loss.item() * args.accum)
            micro += 1
            if micro % args.accum:
                continue
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            step += 1
            if step % 20 == 0:
                print(f"step {step}/{total_steps} loss {sum(log_loss) / len(log_loss):.4f} "
                      f"lr {sched.get_last_lr()[0]:.2e} {time.time() - t0:.0f}s", flush=True)
                log_loss = []
            if args.max_minutes and time.time() - t0 > args.max_minutes * 60:
                print(f"time budget reached at step {step}/{total_steps}", flush=True)
                total_steps = step
            if step >= total_steps:
                break
        epoch += 1
        print(f"epoch {epoch} dev loss {evaluate(model, data['dev'], pad_id, device, args.tokens_per_batch):.4f}",
              flush=True)

    model.save_pretrained(out / "adapter")
    merged = model.merge_and_unload()
    merged.save_pretrained(out / "merged", safe_serialization=True)
    tok.save_pretrained(out / "merged")
    print(f"saved to {out} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
