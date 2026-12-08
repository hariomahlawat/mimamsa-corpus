# Model storage relocation, E: to C: (8 December 2026)

Reason: E: was below the approved 10 GiB free-space floor (8.8 GiB free). Owner direction, relayed by the engineering session: use C: for development scratch space and model storage; copy, verify, switch references, confirm function, and only then remove the E: copies.

## State

| Step | Result |
| --- | --- |
| Copy `E:\Mimamsa-Data\v3-fable\models` to `C:\Mimamsa-Data\v3-fable\models` | done; 30 files, about 20.6 GiB; originals untouched |
| SHA-256 of every file, C: copy against E: original | 30 of 30 identical |
| SHA-256 of the six GGUF files against the hashes recorded at download (`MODEL_RECORD.json`) | 6 of 6 identical |
| Path references | `MODEL_RECORD.json`: six `path` values changed from `E:/Mimamsa-Data/…` to `C:/Mimamsa-Data/…`. No other committed file holds a model path; the run scripts take the model path as an argument |
| Function | each of the six GGUF models loaded from C: and completed a two-question stage and answer run through `run_local_tasks.py` |
| Removal of the E: copies | done after owner approval; see Completion |

## GGUF hashes (C: copy = E: original = recorded download hash)

| Model key | File | SHA-256 |
| --- | --- | --- |
| llama32-3b | `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | `6c1a2b41161032677be168d354123594c0e6e67d2b9227c84f296ad037c728ff` |
| qwen25-3b | `qwen2.5-3b-instruct-q4_k_m.gguf` | `626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d` |
| phi4-mini | `microsoft_Phi-4-mini-instruct-Q4_K_M.gguf` | `01999f17c39cc3074afae5e9c539bc82d45f2dd7faa3917c66cbef76fce8c0c2` |
| gemma3-4b | `google_gemma-3-4b-it-Q4_K_M.gguf` | `4996030242583a40aa151ff93f49ed787ac8c25e4120c3ae4588b2e2a7d1ae94` |
| qwen25-7b | `Qwen2.5-7B-Instruct-Q4_K_M.gguf` | `65b8fcd92af6b4fefa935c625d1ac27ea29dcb6ee14589c55a8f115ceaaa1423` |
| llama31-8b | `Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf` | `7b064f5842bf9532c91456deda288a1b672397a54fa729aa665952863033557c` |

The other 24 files are the earlier 1.5B model folder (`Qwen2.5-1.5B-Instruct`, about 2.9 GiB) and a pin file. Their hashes match between drives; that model was not re-run in the smoke test.

## Not moved

- The runtime (`runtime\llamacpp-b13041`, including 0.7 GiB of download zips) and the Python environment (2.2 GiB) remain on E:. `run_local_tasks.py` still defaults to the E: runtime path.
- Removing the E: model folder frees about 20.6 GiB, which takes E: to about 29 GiB free, above the floor. Moving the runtime or environment is therefore not needed for the floor.

## Completion (8 December 2026)

The owner approved the removal in the research session.

| Check | Result |
| --- | --- |
| Processes using the E: model files before removal | none (no runtime or Python process running) |
| C: copies re-hashed immediately before removal | 30 of 30 identical to the hashes taken after the copy |
| `E:\Mimamsa-Data\v3-fable\models` | removed |
| E: free space | 29 GiB (was 8.4 GiB immediately before); above the 10 GiB floor |
| C: free space | 185 GiB |
| Retained on E: | runtime, Python environment, research outputs, acquisition files and all provenance records; nothing else was removed |
