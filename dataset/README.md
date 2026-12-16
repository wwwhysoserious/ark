# `ark` v0.2 Compiler-Verified JSONL Dataset

Deterministic chat/instruction dataset for fine-tuning and evaluating LLM agents on `ark` v0.2. Every target program is mechanically compiled with `compiler/ark build --werror` (zero warnings, exit 0), and every `error_repair` diagnostic is captured directly from `compiler/ark check`.

## Files

| File | Records | Share | Description |
|---|---:|---:|---|
| `ark_all.jsonl` | 119 | 100.0% | Full verified dataset |
| `ark_train.jsonl` | 102 | 85.7% | Stratified training split (grouped by `source_case`) |
| `ark_eval.jsonl` | 17 | 14.3% | Stratified evaluation split (0 `source_case` leakage) |
| `build_dataset.py` | — | — | Deterministic generator (`SEED = 20261216`) |
| `validate_dataset.py` | — | — | Independent mechanical validator (recompiles 100% of records) |

## Record Schema

Each JSONL line is a self-contained chat/instruction object:

```json
{
  "id": "task_to_ark__rosetta_01_sieve",
  "kind": "task_to_ark",
  "source_case": "rosetta/01_sieve",
  "messages": [
    {"role": "system", "content": "...(includes AGENT_SPEC.md)..."},
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "```ark\n...\n```"}
  ],
  "meta": {
    "tokens_o200k": 1689,
    "tokens_cl100k": 1687,
    "assistant_tokens_o200k": 182,
    "assistant_tokens_cl100k": 181,
    "multi_file": false,
    "verified": true
  }
}
```

- **System message**: embeds `AGENT_SPEC.md` (**1,439** tokens `o200k_base` / **1,438** tokens `cl100k_base`, strictly `< 1500`).
- **Multi-file format** (9 records: `rosetta/19_mod_math`, `rosetta/20_mod_pipeline`, and module error repairs `U1`–`U3`): each module is delimited with a `File: `<relpath>`` header followed by an unmodified ` ```ark ` fenced code block, with `main.ak` last.

## Composition & Split Statistics

Splits are stratified across task kinds, single- vs multi-file cases, and error families, and grouped strictly by `source_case` so no underlying program appears in both `ark_train.jsonl` and `ark_eval.jsonl` (`0` leakage).

| `kind` | Total | Train | Eval | Avg Tokens (`o200k` / `cl100k`) | Avg Assistant (`o200k`) | Source |
|---|---:|---:|---:|---:|---:|---|
| `task_to_ark` | 30 | 26 | 4 | 1,820.1 / 1,815.9 | 254.2 | 20 `/rosetta/` + 10 `/benchmarks/cases/` |
| `c_to_ark` | 30 | 26 | 4 | 2,311.2 / 2,305.5 | 254.2 | C99 -> `ark` from the same 30 cases |
| `rust_to_ark` | 30 | 26 | 4 | 2,157.1 / 2,151.4 | 254.2 | Rust -> `ark` from the same 30 cases |
| `error_repair` | 29 | 24 | 5 | 1,575.6 / 1,572.6 | 25.9 | Live `ark check` diagnostics -> fixed code |
| **Total** | **119** | **102** | **17** | **1,969.3 / 1,964.6** | **198.5** | **234,343 `o200k` / 233,790 `cl100k` total** |

### Error Code Coverage (`error_repair`, 29/29)

Every compiler diagnostic family is represented with live `ark check` output:
- **Lexical & syntax**: `S1`, `S2`, `S3`, `S4`, `S5`, `S6`
- **Semantic & type checking**: `E1`, `E2`, `E3`, `E4`, `E5`, `E6`, `E7`, `E8`, `E9`, `E10`, `E11`, `E12`, `E13`, `E14`, `E15`, `E16`
- **Static bounds**: `B1`, `B2`
- **Memory / arena escape**: `M1`
- **FFI**: `X1`
- **Modules**: `U1`, `U2`, `U3`

## Rebuild & Validate

```bash
# Regenerate dataset/ark_{all,train,eval}.jsonl deterministically
.venv/bin/python dataset/build_dataset.py

# Independently verify schema, split disjointness, AGENT_SPEC.md token budget,
# 119/119 `ark build --werror` compilations, and 29/29 exact `ark check` diagnostics
.venv/bin/python dataset/validate_dataset.py
```
