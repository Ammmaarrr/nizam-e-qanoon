# The model server for one AMD Instinct MI300X (D-443). Built on the rented machine by nq_amd.py; not used by the NVIDIA setup.
# rocm/pytorch:rocm7.2.4_ubuntu24.04_py3.12_pytorch_release_2.7.1, by digest
FROM rocm/pytorch@sha256:71c406685a88a0b50e03dcda2ea14f53630c69b6caeaee28f90ac7dd098cb928

RUN apt-get update && apt-get install -y --no-install-recommends git cmake build-essential ca-certificates && rm -rf /var/lib/apt/lists/*

# The same llama.cpp commit as the NVIDIA setup. Its HIP backend compiles the same kernels as its CUDA one. gfx942 is the MI300X.
ARG LLAMA_CPP=8b8de44c287ae2390adbb7a6d7e251f514602c43
RUN git clone -q https://github.com/ggml-org/llama.cpp /opt/llama.cpp && git -C /opt/llama.cpp checkout -q "$LLAMA_CPP"
RUN cd /opt/llama.cpp && HIPCXX="$(hipconfig -l)/clang" HIP_PATH="$(hipconfig -R)" \
      cmake -S . -B build -DGGML_HIP=ON -DGPU_TARGETS=gfx942 -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release \
    && cmake --build build -j "$(nproc)" --target llama-server

# The image's own ROCm PyTorch is held in place: a plain install could swap it for the NVIDIA one. bitsandbytes 0.51.0 ships a
# library built for ROCm 7.2 with gfx942 in it.
RUN python -c "import torch; assert torch.version.hip; print('torch==' + torch.__version__)" > /tmp/torch.txt \
    && python -m pip install --no-cache-dir -c /tmp/torch.txt transformers==4.51.3 accelerate==1.6.0 bitsandbytes==0.51.0 \
         faster-whisper==1.2.1 ctranslate2==4.9.5 fastapi uvicorn 'pydantic>=2' 'huggingface_hub>=0.25,<1' numpy \
    && python -c "import torch; assert torch.version.hip, 'PyTorch was replaced by a build without ROCm'"

ENV HF_HOME=/models/hf PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1
COPY svc /opt/svc
WORKDIR /opt/svc
ENTRYPOINT ["python", "/opt/svc/run.py"]
