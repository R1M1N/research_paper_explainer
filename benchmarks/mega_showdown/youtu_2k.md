Resolution: (1582, 2048)
Duration: 55.77s
Patches: 1536
---
graph TD
    A1[Output Probabilities] --> B2[Losses]
    A2 --> A3[Add λ Norm Fields Forward]
    A3 --> A4[Add λ Norm Multi-Head Attention]
    A4 --> A5[Add λ Norm Masked Multi-Head Attention]
    A5 --> A6[Input Embedding]
    A6 --> A7[Positional Encoding]
    A7 --> A8[Adds λ Norm fields to each sub-layer layers, mask]
    A8 --> A9[Adds λ Normal forward attention]
    A9 --> A10[Adds λ Normal backward attention]
    A10 --> A11[Output Outdged Embedding]
    A11 --> A12[Outduits(shifted right)]
    A12 --> A6
    A13[Nx] --> A4
    A13 --> A5
    A13 --> A6
    A14[Nc] --> A4
    A14 --> A5
    A14 --> A6
    A15[Transformer follows this overall architecture using stacked self-attention and point-wise, fully connected layers for both the encoder and decoder, shown in the left and right halves of Figure 1, respectively.]