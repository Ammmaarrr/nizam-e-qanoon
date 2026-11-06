"""Convert a PEFT LoRA adapter (safetensors) for a Qwen3 base into a GGUF LoRA that Ollama/llama.cpp can load.

    python ml/training/lora_to_gguf.py ml/models/courtroom_style/adapter ml/models/courtroom_style/courtroom_style_lora.gguf

Ollama 0.11.x cannot import Qwen3 safetensors adapters itself ("unsupported architecture"), so this writes the GGUF directly
with the `gguf` Python package (pip install gguf). Then, in a Modelfile:

    FROM qwen3:4b
    ADAPTER ./courtroom_style_lora.gguf

Tensor layout: PyTorch lora_A is (r, in) and lora_B is (out, r); GGUF stores them as lora_a / lora_b with the dims reversed,
which is exactly what writing the arrays as-is produces. Qwen3 uses NEOX rope, so (unlike Llama) q/k need no permutation.
"""
import json
import re
import sys
from pathlib import Path

import gguf
import numpy as np
from safetensors import safe_open

NAME_MAP = {
    "self_attn.q_proj": "attn_q", "self_attn.k_proj": "attn_k", "self_attn.v_proj": "attn_v", "self_attn.o_proj": "attn_output",
    "mlp.gate_proj": "ffn_gate", "mlp.up_proj": "ffn_up", "mlp.down_proj": "ffn_down",
}
PATTERN = re.compile(r"base_model\.model\.model\.layers\.(\d+)\.(.+)\.lora_([AB])\.weight")


def main(adapter_dir: Path, out_path: Path) -> None:
    config = json.loads((adapter_dir / "adapter_config.json").read_text(encoding="utf-8"))
    writer = gguf.GGUFWriter(str(out_path), "qwen3")
    writer.add_string("general.type", "adapter")
    writer.add_string("adapter.type", "lora")
    writer.add_float32("adapter.lora.alpha", float(config["lora_alpha"]))
    written = 0
    with safe_open(str(adapter_dir / "adapter_model.safetensors"), "pt") as tensors:
        for key in tensors.keys():
            match = PATTERN.fullmatch(key)
            if not match:
                raise SystemExit(f"unexpected tensor name {key}")
            layer, module, which = match.groups()
            if module not in NAME_MAP:
                raise SystemExit(f"unmapped module {module}")
            name = f"blk.{layer}.{NAME_MAP[module]}.weight.lora_{which.lower()}"
            array = tensors.get_tensor(key).to("cpu").float().numpy().astype(np.float16)
            writer.add_tensor(name, array)
            written += 1
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    print(f"wrote {written} tensors (r={config['r']}, alpha={config['lora_alpha']}) to {out_path}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
