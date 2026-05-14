# Models

Model files are not committed to Git because they are large.

Expected files:

```text
Meta-Llama-3.1-8B-Instruct-Q2_K.gguf
Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf
Meta-Llama-3.1-8B-Instruct-Q5_K_M.gguf
Meta-Llama-3.1-8B-Instruct-Q8_0.gguf
tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf
SmolLM2-360M-Instruct-Q4_K_M.gguf
```

Download them with:

```bash
bash scripts/download_models.sh
```

If downloading on a local machine with the newer Hugging Face CLI, use `hf
download` and then copy the `.gguf` files into this directory on Deucalion.
