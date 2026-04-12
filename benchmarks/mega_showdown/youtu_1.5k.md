Resolution: (1186, 1536)
Duration: 36.12s
Patches: 1024
---
|Method|Description|
|:---:|:---:|
|Encoder-Decoder|Creates an encoder and decoder pair from the input image, with attention mechanism trained on posterior encoding probabilities.|
|Multi-head Local Pooling Head|Distributes weights from multiple hidden layers to different branches of the model, allowing for better localization of extracted features.|
|Attention Mechanism|Introduces a specialized mechanism to selectively attention across the network, which can be tuned through training or post-processing.|
|Bidirectional LSTM|Utilizes both forward and backward information, making it suitable for tasks requiring bidirectional transformations.|
|No attention heads|Uses only one attention function per layer, without any other internal state mechanisms.|
|Output Processing Only|Only outputs the final vector after processing, without any external inputs.|
|Decoder: The decoder is also composed of a stack of N = t identical layers. In addition to two encoders, we use the attention mechanism introduced in Section 5.1, and perform multi head sub-blocks within each stacked encoder.
Attention Mechanism: Introduces a special mechanism to select attention distribution based on region-specific loss functions while preserving latent unnormalized outputs, as shown in Figure 4.2b where k denotes the number of hidden units, and n denotes the number of hidden activation vectors that are connected between the decoder and its enrolling layers. This modification alters the structure of the proposed architecture by adding local pooling, reordering positions according to their importance, and removing unnecessary elements from the embedding space, thus reducing the need for dense attention layers.|