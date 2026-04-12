# VLM Benchmark Report
**Test Image:** `data/papers/attention_is_all_you_need/images/page_003.png`

| Model | Status | Time (Total) | Inference | VRAM (Peak) |
| :--- | :--- | :--- | :--- | :--- |
| **qwen3-vl:8b-instruct** | Success | 22.95s | N/A | -- |
| **qwen3-vl:30b-a3b-thinking-q4_K_M** | Success | 215.54s | N/A | -- |
| **openbmb/minicpm-o4.5:8b** | Failed | N/A | N/A | -- |
| **Moondream 3** | Failed/OOM | N/A | N/A | -- |
| **Step3-VL-10B** | Failed/OOM | N/A | N/A | -- |
| **GLM-4.6V-Flash** | Failed/OOM | N/A | N/A | -- |

---
### qwen3-vl:8b-instruct
> **Time:** 22.95s

```text
This diagram illustrates the architecture of the Transformer model, a foundational neural network architecture for sequence-to-sequence tasks like machine translation. The diagram is divided into two main parts: the Encoder (left side) and the Decoder (right side), both of which are composed of stacked identical layers.

---

### **Overall Architecture**

The Transformer model processes input sequences and generates output sequences. The input is first transformed into embeddings, and the output is ultimately converted into probabilities via a softmax layer.

---

### **Encoder Stack (Left Side)**

The encoder is composed of **N = 6 identical layers**. Each layer contains two sub-layers:

1.  **Multi-Head Self-Attention Mechanism** (orange box)
    - This sub-layer allows each position in the input sequence to attend to all positions in the sequence, including itself. It captures dependencies between words regardless of their distance.
    - It is followed by a **LayerNorm** (Add & Norm) operation.

2.  **Position-wise Fully Connected Feed-Forward Network** (blue box)
    - This sub-layer applies a non-linear transformation to each position independently.
    - It is also followed by a **LayerNorm** (Add & Norm) operation.

**Connections within the Encoder:**
- The output of the first sub-layer (Multi-Head Self-Attention) is added to the input (residual connection) and then normalized.
- The output of the second sub-layer (Feed-Forward) is added to the input from the first sub-layer (residual connection) and then normalized.
- The output of each layer is passed to the next layer in the stack.
- The encoder stack receives **Input Embedding** (pink box) and **Positional Encoding** (circular icon with plus sign) as input. The positional encoding is added to the input embeddings before they enter the first encoder layer.

---

### **Decoder Stack (Right Side)**

The decoder is also composed of **N = 6 identical layers**. Each layer contains three sub-layers:

1.  **Masked Multi-Head Attention** (orange box)
    - This sub-layer is similar to the encoder's self-attention but includes a **masking** mechanism. The mask prevents positions from attending to subsequent positions. This ensures that the prediction for position `i` can only depend on known outputs at positions less than `i`.
    - It is followed by a **LayerNorm** (Add & Norm) operation.

2.  **Multi-Head Attention** (orange box)
    - This sub-layer allows the decoder to attend to the output of the encoder stack. It uses the encoder's output as the "key" and "value" pairs, and the decoder's own output as the "query".
    - It is followed by a **LayerNorm** (Add & Norm) operation.

3.  **Position-wise Fully Connected Feed-Forward Network** (blue box)
    - This sub-layer applies a non-linear transformation to each position independently.
    - It is followed by a **LayerNorm** (Add & Norm) operation.

**Connections within the Decoder:**
- The output of the first sub-layer (Masked Multi-Head Attention) is added to the input (residual connection) and then normalized.
- The output of the second sub-layer (Multi-Head Attention) is added to the input from the first sub-layer (residual connection) and then normalized.
- The output of the third sub-layer (Feed-Forward) is added to the input from the second sub-layer (residual connection) and then normalized.
- The decoder stack receives **Output Embedding** (pink box) and **Positional Encoding** (circular icon with plus sign) as input. The positional encoding is added to the output embeddings before they enter the first decoder layer.

---

### **Final Output Layer**

- The output of the final decoder layer is passed through a **Linear** layer (light blue box) to project the output to the desired dimension.
- The output is then passed through a **Softmax** layer (green box) to convert the output into probabilities for each possible token in the vocabulary.

---

### **Key Architectural Features**

- **Residual Connections**: Each sub-layer's output is added to its input before normalization. This helps mitigate the vanishing gradient problem and allows the model to train deeper networks.
- **Layer Normalization**: Applied after each sub-layer to stabilize the training process by normalizing the inputs to each layer.
- **Positional Encoding**: Since the Transformer does not have recurrence or convolution, it needs to incorporate information about the position of each token in the sequence. Positional encoding is added to the input embeddings to provide this information.
- **Masking**: Used in the decoder's first attention layer to prevent the model from attending to future positions, ensuring that the model generates outputs in a left-to-right manner.

---

### **Summary**

The Transformer model is a powerful architecture that uses self-attention mechanisms to capture long-range dependencies in sequences. The encoder processes the input sequence, while the decoder generates the output sequence. Both components are composed of stacked identical layers with residual connections and layer normalization. The model's ability to parallelize the computation of all positions in a sequence makes it highly efficient for large-scale sequence modeling tasks.
```

### qwen3-vl:30b-a3b-thinking-q4_K_M
> **Time:** 215.54s

```text
To analyze the Transformer model architecture.

Let's break down each component:

**Encoder Components**:
- **Input Embedding**: Converts input tokens to vectors (dimension d_model = 512).
- **Positional Encoding**: Adds positional information to the embeddings (since the model has no recurrence, it needs to know token order).
- **Encoder Layers (N=6)**: Each layer has:
  - **Multi-Head Self-Attention**: Computes attention over the input sequence. The query, key, and value are all from the same sequence (self-attention). This allows the model to capture dependencies between different positions in the input.
  - **Add & Norm (Residual + LayerNorm)**: After self-attention, the input is added to the self-attention output (residual connection), then layer normalization is applied. This helps with gradient flow and training stability.
  - **Feed Forward Network**: A two-layer MLP (position-wise, so each position is processed independently). This is a non-linear transformation.
  - **Add & Norm (Residual + LayerNorm)**: After the feed-forward, residual connection and layer norm.

**Decoder Components**:
- **Output Embedding**: Converts output tokens to vectors (dimension d_model = 512).
- **Positional Encoding**: Adds positional information to the output embeddings (since the decoder is autoregressive, it needs to know the order of generated tokens).
- **Decoder Layers (N=6)**: Each layer has:
  - **Masked Multi-Head Self-Attention**: Self-attention over the decoder's own output (shifted right), with masking to prevent attending to future positions. This ensures that when generating the i-th token, the model only uses tokens 1 to i-1.
  - **Add & Norm (Residual + LayerNorm)**: Residual connection and layer norm after masked self-attention.
  - **Multi-Head Attention (Encoder-Decoder)**: This is the attention between the decoder's output (query) and the encoder's output (key, value). So the decoder can attend to the encoder's representation of the input, which is crucial for tasks like translation where the decoder needs to know what the encoder has processed.
  - **Add & Norm (Residual + LayerNorm)**: Residual connection and layer norm after encoder-decoder attention.
  - **Feed Forward Network**: Same as in the encoder.
  - **Add & Norm (Residual + LayerNorm)**: Residual connection and layer norm after feed-forward.
- **Linear Layer**: After the decoder layers, a linear transformation maps the decoder's output (d_model = 512) to the vocabulary size (so each position has a vector of size |V|).
- **Softmax**: Converts the linear layer's output into probabilities over the vocabulary.

**Connections**:
- **Encoder to Decoder**: The output of the encoder stack (all Nx layers) is passed as the key and value for the encoder-decoder attention in the decoder layers. So the decoder's second sub-layer in each layer uses the encoder's output.
- **Residual Connections**: In both encoder and decoder layers, each sub-layer has a residual connection (input + sub-layer output) followed by layer normalization. This is a key part of the architecture to enable training deeper networks.
- **Positional Encoding**: Added to both input and output embeddings before the first layer of encoder and decoder, respectively.
- **Masked Self-Attention in Decoder**: The first sub-layer of each decoder layer uses masked self-attention, which is different from the encoder's self-attention (no masking), to ensure causality (no future information).
- **Output Probabilities**: The final linear layer and softmax produce the probability distribution over the vocabulary for each output token.

Let's check the text description to confirm:

- Encoder: N=6 layers, each with two sub-layers: multi-head self-attention and feed-forward, with residual connections and layer norm.
- Decoder: N=6 layers, each with three sub-layers: masked multi-head self-attention, encoder-decoder attention, feed-forward, with residual connections and layer norm.
- The decoder's masked self-attention prevents attending to future positions (masking), and the encoder-decoder attention allows the decoder to use the encoder's output.

Also, the text says: "all sub-layers in the model, as well as the embedding layers, produce outputs of dimension d_model = 512." So all these layers have the same dimension, which is important for the residual connections (since they add vectors of the same size).

The diagram shows "N×" next to the encoder and decoder stacks, indicating N layers (N=6). The encoder stack has Nx layers, each with the two sub-layers, and the decoder stack has Nx layers, each with three sub-layers.

Let's map the diagram elements:

- Left side (Encoder):
  - Inputs → Input Embedding → + (Positional Encoding) → Nx layers (each: Multi-Head Attention → Add & Norm → Feed Forward → Add & Norm)
- Right side (Decoder):
  - Outputs (shifted right) → Output Embedding → + (Positional Encoding) → Nx layers (each: Masked Multi-Head Attention → Add & Norm → Multi-Head Attention → Add & Norm → Feed Forward → Add & Norm)
  - Then Linear → Softmax → Output Probabilities

The "Add & Norm" boxes are the residual connections (adding the input of the sub-layer to its output) followed by layer normalization.

The Multi-Head Attention in the encoder is self-attention (query, key, value from the same sequence), while in the decoder, the first is masked self-attention (query, key, value from decoder's output, masked), and the second is attention over encoder's output (query from decoder, key/value from encoder).

This architecture is designed to handle long-range dependencies better than RNNs (since attention can directly connect any two positions) and is parallelizable (unlike RNNs which process sequentially), making it efficient for training.
```

### openbmb/minicpm-o4.5:8b
> **Time:** 0.00s

```text
Error: {"error":"llama runner process has terminated: GGML_ASSERT(false \u0026\u0026 \"unsupported minicpmv version\") failed"}
```

### Moondream 3
> **Time:** 0.00s

```text
Unrecognized configuration class <class 'transformers_modules.moondream.moondream3_hyphen_preview.09de6b034ca906a50d614976b0ae234f83d118c7.hf_moondream.HfConfig'> to build an AutoTokenizer.
Model type should be one of Aimv2Config, AlbertConfig, AlignConfig, ArceeConfig, AriaConfig, AyaVisionConfig, BarkConfig, BartConfig, BertConfig, BertGenerationConfig, BigBirdConfig, BigBirdPegasusConfig, BioGptConfig, BitNetConfig, BlenderbotConfig, BlenderbotSmallConfig, BlipConfig, Blip2Config, BloomConfig, BltConfig, BridgeTowerConfig, BrosConfig, CamembertConfig, CanineConfig, ChameleonConfig, ChineseCLIPConfig, ClapConfig, CLIPConfig, CLIPSegConfig, ClvpConfig, LlamaConfig, CodeGenConfig, CohereConfig, Cohere2Config, ColPaliConfig, ColQwen2Config, ConvBertConfig, CpmAntConfig, CsmConfig, CTRLConfig, Data2VecAudioConfig, Data2VecTextConfig, DbrxConfig, DebertaConfig, DebertaV2Config, DeepseekV2Config, DeepseekV3Config, DeepseekVLConfig, DeepseekVLHybridConfig, DiaConfig, DiffLlamaConfig, DistilBertConfig, DPRConfig, ElectraConfig, Emu3Config, ErnieConfig, Ernie4_5Config, Ernie4_5_MoeConfig, ErnieMConfig, EsmConfig, Exaone4Config, FalconConfig, FalconMambaConfig, FastSpeech2ConformerConfig, FlaubertConfig, FlexOlmoConfig, FNetConfig, FSMTConfig, FunnelConfig, GemmaConfig, Gemma2Config, Gemma3Config, Gemma3TextConfig, Gemma3nConfig, Gemma3nTextConfig, GitConfig, GlmConfig, Glm4Config, Glm4MoeConfig, Glm4vConfig, Glm4vMoeConfig, GPT2Config, GPT2Config, GPTBigCodeConfig, GPTNeoConfig, GPTNeoXConfig, GPTNeoXJapaneseConfig, GptOssConfig, GPTJConfig, GPTSanJapaneseConfig, GraniteConfig, GraniteMoeConfig, GraniteMoeHybridConfig, GraniteMoeSharedConfig, GroundingDinoConfig, GroupViTConfig, HeliumConfig, HubertConfig, IBertConfig, IdeficsConfig, Idefics2Config, Idefics3Config, InstructBlipConfig, InstructBlipVideoConfig, InternVLConfig, JambaConfig, JanusConfig, JetMoeConfig, JukeboxConfig, Kosmos2Config, Kosmos2_5Config, LayoutLMConfig, LayoutLMv2Config, LayoutLMv3Config, LEDConfig, LiltConfig, LlamaConfig, Llama4Config, Llama4TextConfig, LlavaConfig, LlavaNextConfig, LlavaNextVideoConfig, LlavaOnevisionConfig, LongformerConfig, LongT5Config, LukeConfig, LxmertConfig, M2M100Config, MambaConfig, Mamba2Config, MarianConfig, MBartConfig, MegaConfig, MegatronBertConfig, MetaClip2Config, MgpstrConfig, MiniMaxConfig, MistralConfig, MixtralConfig, MllamaConfig, MMGroundingDinoConfig, MobileBertConfig, ModernBertConfig, MoonshineConfig, MoshiConfig, MPNetConfig, MptConfig, MraConfig, MT5Config, MusicgenConfig, MusicgenMelodyConfig, MvpConfig, NemotronConfig, NezhaConfig, NllbMoeConfig, NystromformerConfig, OlmoConfig, Olmo2Config, Olmo3Config, OlmoeConfig, OmDetTurboConfig, OneFormerConfig, OpenAIGPTConfig, OPTConfig, Owlv2Config, OwlViTConfig, PaliGemmaConfig, PegasusConfig, PegasusXConfig, PerceiverConfig, PersimmonConfig, PhiConfig, Phi3Config, PhimoeConfig, Pix2StructConfig, PixtralVisionConfig, PLBartConfig, ProphetNetConfig, QDQBertConfig, Qwen2Config, Qwen2_5OmniConfig, Qwen2_5_VLConfig, Qwen2AudioConfig, Qwen2MoeConfig, Qwen2VLConfig, Qwen3Config, Qwen3MoeConfig, Qwen3NextConfig, Qwen3OmniMoeConfig, Qwen3VLConfig, Qwen3VLMoeConfig, RagConfig, RealmConfig, RecurrentGemmaConfig, ReformerConfig, RemBertConfig, RetriBertConfig, RobertaConfig, RobertaPreLayerNormConfig, RoCBertConfig, RoFormerConfig, RwkvConfig, SeamlessM4TConfig, SeamlessM4Tv2Config, ShieldGemma2Config, SiglipConfig, Siglip2Config, SmolLM3Config, Speech2TextConfig, Speech2Text2Config, SpeechT5Config, SplinterConfig, SqueezeBertConfig, StableLmConfig, Starcoder2Config, SwitchTransformersConfig, T5Config, T5GemmaConfig, TapasConfig, TransfoXLConfig, TvpConfig, UdopConfig, UMT5Config, VideoLlavaConfig, ViltConfig, VipLlavaConfig, VisualBertConfig, VitsConfig, VoxtralConfig, Wav2Vec2Config, Wav2Vec2BertConfig, Wav2Vec2ConformerConfig, WhisperConfig, XCLIPConfig, XGLMConfig, XLMConfig, XLMProphetNetConfig, XLMRobertaConfig, XLMRobertaXLConfig, XLNetConfig, xLSTMConfig, XmodConfig, YosoConfig, ZambaConfig, Zamba2Config.
```

### Step3-VL-10B
> **Time:** 0.00s

```text
This modeling file requires the following packages that were not found in your environment: configuration_step_vl. Run `pip install configuration_step_vl`
```

### GLM-4.6V-Flash
> **Time:** 0.00s

```text
Unrecognized configuration class <class 'transformers.models.glm4v.configuration_glm4v.Glm4vConfig'> for this kind of AutoModel: AutoModelForCausalLM.
Model type should be one of ApertusConfig, ArceeConfig, AriaTextConfig, BambaConfig, BartConfig, BertConfig, BertGenerationConfig, BigBirdConfig, BigBirdPegasusConfig, BioGptConfig, BitNetConfig, BlenderbotConfig, BlenderbotSmallConfig, BloomConfig, BltConfig, CamembertConfig, LlamaConfig, CodeGenConfig, CohereConfig, Cohere2Config, CpmAntConfig, CTRLConfig, Data2VecTextConfig, DbrxConfig, DeepseekV2Config, DeepseekV3Config, DiffLlamaConfig, DogeConfig, Dots1Config, ElectraConfig, Emu3Config, ErnieConfig, Ernie4_5Config, Ernie4_5_MoeConfig, Exaone4Config, FalconConfig, FalconH1Config, FalconMambaConfig, FlexOlmoConfig, FuyuConfig, GemmaConfig, Gemma2Config, Gemma3Config, Gemma3TextConfig, Gemma3nConfig, Gemma3nTextConfig, GitConfig, GlmConfig, Glm4Config, Glm4MoeConfig, GotOcr2Config, GPT2Config, GPT2Config, GPTBigCodeConfig, GPTNeoConfig, GPTNeoXConfig, GPTNeoXJapaneseConfig, GptOssConfig, GPTJConfig, GraniteConfig, GraniteMoeConfig, GraniteMoeHybridConfig, GraniteMoeSharedConfig, HeliumConfig, HunYuanDenseV1Config, HunYuanMoEV1Config, JambaConfig, JetMoeConfig, Lfm2Config, LlamaConfig, Llama4Config, Llama4TextConfig, LongcatFlashConfig, MambaConfig, Mamba2Config, MarianConfig, MBartConfig, MegaConfig, MegatronBertConfig, MiniMaxConfig, MinistralConfig, MistralConfig, MixtralConfig, MllamaConfig, ModernBertDecoderConfig, MoshiConfig, MptConfig, MusicgenConfig, MusicgenMelodyConfig, MvpConfig, NemotronConfig, OlmoConfig, Olmo2Config, Olmo3Config, OlmoeConfig, OpenLlamaConfig, OpenAIGPTConfig, OPTConfig, PegasusConfig, PersimmonConfig, PhiConfig, Phi3Config, Phi4MultimodalConfig, PhimoeConfig, PLBartConfig, ProphetNetConfig, QDQBertConfig, Qwen2Config, Qwen2MoeConfig, Qwen3Config, Qwen3MoeConfig, Qwen3NextConfig, RecurrentGemmaConfig, ReformerConfig, RemBertConfig, RobertaConfig, RobertaPreLayerNormConfig, RoCBertConfig, RoFormerConfig, RwkvConfig, SeedOssConfig, SmolLM3Config, Speech2Text2Config, StableLmConfig, Starcoder2Config, TransfoXLConfig, TrOCRConfig, VaultGemmaConfig, WhisperConfig, XGLMConfig, XLMConfig, XLMProphetNetConfig, XLMRobertaConfig, XLMRobertaXLConfig, XLNetConfig, xLSTMConfig, XmodConfig, ZambaConfig, Zamba2Config, HfConfig.
```

