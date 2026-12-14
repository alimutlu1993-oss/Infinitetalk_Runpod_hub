#!/bin/bash
# LongCat-Video-Avatar 1.5 Modelle - werden NUR bei einem LongCat-Auftrag nachgeladen (InfiniteTalk-Start bleibt unveraendert).
set -e
fetch() { url="$1"; out="$2"; mkdir -p "$(dirname "$out")"; if [ -s "$out" ]; then echo "vorhanden: $out"; return 0; fi; wget -q --tries=3 "$url" -O "$out.part" && mv "$out.part" "$out"; }
pids=""; fail=0
fetch "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/LongCat/LongCat-Avatar-15_bf16.safetensors" "/ComfyUI/models/diffusion_models/LongCat/LongCat-Avatar-15_bf16.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/LongCat/LongCat-Avatar-15_dmd_distill_lora_rank128_bf16.safetensors" "/ComfyUI/models/loras/LongCat/LongCat-Avatar-15_dmd_distill_lora_rank128_bf16.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Comfy-Org/LongCat-Video-Avatar/resolve/main/audio_encoders/whisper_large_v3_encoder_fp16.safetensors" "/ComfyUI/models/audio_encoders/whisper_large_v3_encoder_fp16.safetensors" &
pids="$pids $!"
# umt5 (fp8) und VAE sind schon vom InfiniteTalk-Start da
fetch "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/umt5-xxl-enc-fp8_e4m3fn.safetensors" "/ComfyUI/models/text_encoders/umt5-xxl-enc-fp8_e4m3fn.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/Wan2_1_VAE_bf16.safetensors" "/ComfyUI/models/vae/Wan2_1_VAE_bf16.safetensors" &
pids="$pids $!"
for p in $pids; do wait $p || fail=1; done
[ $fail -ne 0 ] && { echo "LongCat-Download fehlgeschlagen"; exit 1; }
echo "LongCat-Modelle bereit"
