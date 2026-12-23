# NVIDIA development endpoint

This step uses one synthetic model request from the Mac. No AWS, Docker, local model, or PLE dataset is needed.

1. Sign in at [NVIDIA Build](https://build.nvidia.com/), confirm that your account has access to the [Nemotron 3.5 Super VL free endpoint](https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b), and generate an API key.
2. Add the key after `NVIDIA_API_KEY=` in `ple-lab/.env` with no quotes. From the workspace root, run `python3 ple-lab/nvidia_probe.py`; the script reads that file automatically. The file is Git-ignored. Do not send the key in chat or put it in Git.
3. A pass means the endpoint returned the expected tool call in streaming mode. It does not mean Pi, MCP, or deliverable production passed. On HTTP 401/403 check the key and model access; on 429 check the account quota before retrying.

## Later: run Pi from a Docker-capable Linux host

Keep `pi-baseline` unchanged. Use separate development copies for the baseline and candidate and apply the same NVIDIA model settings to both. The PLE kit accepts this local-development model configuration:

```yaml
model_api: openai-compatible/nvidia/nemotron-3.5-super-vl-120b-a12b
model_base_url: https://integrate.api.nvidia.com/v1
```

Set `MODEL_API_KEY` privately in the environment of the kit command. For a hosted HTTPS endpoint, the Ollama gateway and `--model-base-url` override are unnecessary. Start with `kit check` on the synthetic smoke and MCP tasks. Don't send gated development task content until the dataset and NVIDIA endpoint terms permit the intended use. For Stage 2 choose an eligible `google-cloud/*` model; do not include NVIDIA credentials in the entry.
