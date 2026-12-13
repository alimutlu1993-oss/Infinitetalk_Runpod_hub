#!/bin/bash
# Laedt die Modelle beim Start des Workers (nicht beim Bau), damit der Bau unter dem 30-Minuten-Limit bleibt.
set -e
fail=0
fetch() { url="$1"; out="$2"; mkdir -p "$(dirname "$out")"; if [ -s "$out" ]; then echo "vorhanden: $out"; return 0; fi; wget -q --tries=3 "$url" -O "$out.part" && mv "$out.part" "$out"; }
pids=""
fetch "https://huggingface.co/Kijai/WanVideo_comfy_fp8_scaled/resolve/main/InfiniteTalk/Wan2_1-InfiniteTalk-Multi_fp8_e4m3fn_scaled_KJ.safetensors" "/ComfyUI/models/diffusion_models/Wan2_1-InfiniteTalk-Multi_fp8_e4m3fn_scaled_KJ.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/Wan2_1-I2V-14B-480P_fp8_e4m3fn.safetensors" "/ComfyUI/models/diffusion_models/Wan2_1-I2V-14B-480P_fp8_e4m3fn.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors" "/ComfyUI/models/loras/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/Wan2_1_VAE_bf16.safetensors" "/ComfyUI/models/vae/Wan2_1_VAE_bf16.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/umt5-xxl-enc-fp8_e4m3fn.safetensors" "/ComfyUI/models/text_encoders/umt5-xxl-enc-fp8_e4m3fn.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/clip_vision/clip_vision_h.safetensors" "/ComfyUI/models/clip_vision/clip_vision_h.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Kijai/MelBandRoFormer_comfy/resolve/main/MelBandRoformer_fp16.safetensors" "/ComfyUI/models/diffusion_models/MelBandRoformer_fp16.safetensors" &
pids="$pids $!"
fetch "https://huggingface.co/Kijai/wav2vec2_safetensors/resolve/main/wav2vec2-chinese-base_fp16.safetensors" "/ComfyUI/models/wav2vec2/wav2vec2-chinese-base_fp16.safetensors" &
pids="$pids $!"
for p in $pids; do wait $p || fail=1; done
if [ $fail -ne 0 ]; then echo "Modell-Download fehlgeschlagen"; exit 1; fi
echo "Alle Modelle bereit"
