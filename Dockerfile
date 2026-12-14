# Use specific version of nvidia cuda image
FROM wlsdml1114/engui_genai-base_blackwell:1.1 as runtime

# wget 설치 (URL 다운로드를 위해)
RUN apt-get update && apt-get install -y wget && rm -rf /var/lib/apt/lists/*

RUN pip install -U "huggingface_hub[hf_transfer]"
RUN pip install runpod websocket-client librosa

WORKDIR /

RUN git clone https://github.com/comfyanonymous/ComfyUI.git && \
    cd /ComfyUI && \
    pip install -r requirements.txt

RUN cd /ComfyUI/custom_nodes && \
    git clone https://github.com/Comfy-Org/ComfyUI-Manager.git && \
    cd ComfyUI-Manager && \
    pip install -r requirements.txt

RUN cd /ComfyUI/custom_nodes && \
    git clone https://github.com/city96/ComfyUI-GGUF && \
    cd ComfyUI-GGUF && \
    pip install -r requirements.txt

RUN cd /ComfyUI/custom_nodes && \
    git clone https://github.com/kijai/ComfyUI-KJNodes && \
    cd ComfyUI-KJNodes && \
    pip install -r requirements.txt

RUN cd /ComfyUI/custom_nodes && \
    git clone https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite && \
    cd ComfyUI-VideoHelperSuite && \
    pip install -r requirements.txt
    
RUN cd /ComfyUI/custom_nodes && \
    git clone https://github.com/orssorbit/ComfyUI-wanBlockswap

RUN cd /ComfyUI/custom_nodes && \
    git clone https://github.com/kijai/ComfyUI-MelBandRoFormer && \
    cd ComfyUI-MelBandRoFormer && \
    pip install -r requirements.txt

RUN cd /ComfyUI/custom_nodes && \
    git clone https://github.com/kijai/ComfyUI-WanVideoWrapper && \
    cd ComfyUI-WanVideoWrapper && \
    pip install -r requirements.txt

# transformers 5.x liefert keine hidden_states fuer das MultiTalk-Audiomodell -> aeltere, getestete Versionen festhalten
RUN pip install "transformers==4.57.1" "diffusers==0.35.2" "huggingface_hub<1.0" "tokenizers<0.23"

# Fehler im WanVideoWrapper (Zwei-Sprecher): Standardmasken landen nur in der Schleife, der Sampler liest sie nicht -> Masken aus multitalk_embeds lesen
RUN F=/ComfyUI/custom_nodes/ComfyUI-WanVideoWrapper/nodes_sampler.py && \
    sed -i 's|"ref_target_masks": ref_target_masks if multitalk_audio_embeds is not None else None,|"ref_target_masks": (multitalk_embeds.get("ref_target_masks") if multitalk_embeds is not None else None) if multitalk_audio_embeds is not None else None,|' $F && \
    grep -q 'multitalk_embeds.get("ref_target_masks") if multitalk_embeds' $F && python -m py_compile $F

COPY . .
RUN chmod +x /entrypoint.sh /download_models.sh

CMD ["/entrypoint.sh"]
