FROM curlimages/curl:8.17.0 AS weights
WORKDIR /tmp
RUN curl --fail --location --retry 3 --output model.gguf https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf \
    && echo '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e  model.gguf' | sha256sum -c -

FROM ghcr.io/ggml-org/llama.cpp:server@sha256:e8da32ac2b1806db0afa27c50874d474cd8576437e452da17173991540b4dd41
COPY --from=weights /tmp/model.gguf /models/qwen.gguf
CMD ["--model","/models/qwen.gguf","--alias","qwen2.5-1.5b-instruct-q4_k_m","--host","0.0.0.0","--port","8080","--ctx-size","8192","--parallel","1","--threads","4","--sleep-idle-seconds","120","--no-webui"]
