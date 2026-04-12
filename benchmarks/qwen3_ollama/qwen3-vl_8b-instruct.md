# Benchmark: qwen3-vl:8b-instruct

- **Time:** 29.25s
- **TPS:** 47.12

## Output
This diagram illustrates the architecture of the Transformer model, a foundational neural network architecture for sequence-to-sequence tasks like machine translation. The diagram is divided into two main parts: the **Encoder** (left side) and the **Decoder** (right side), each composed of stacked identical layers.

---

### **Overall Architecture**

The Transformer model processes input sequences and generates output sequences. The input is first transformed into embeddings, and the output is ultimately converted into probabilities via a softmax layer.

- **Inputs** → **Input Embedding** → **Positional Encoding** → **Encoder Stack** → **Decoder Stack** → **Output Embedding** → **Positional Encoding** → **Output Probabilities**

---

### **Encoder Stack (Left Side)**

The encoder is composed of `N = 6` identical layers. Each layer contains two sub-layers:

1. **Multi-Head Self-Attention** (orange box)
   - This sub-layer computes attention scores between all positions in the input sequence, allowing each position to attend to all others (including itself).
   - It is followed by a residual connection and layer normalization.

2. **Position-wise Feed-Forward Network** (blue box)
   - This is a simple, fully connected network applied independently to each position in the sequence.
   - It is also followed by a residual connection and layer normalization.

**Residual Connections & Layer Normalization:**
- Each sub-layer's output is computed as: `LayerNorm(x + Sublayer(x))`, where `x` is the input to the sub-layer and `Sublayer(x)` is the output of the sub-layer.
- This allows the model to learn to add the input to the output of the sub-layer, preserving information and enabling deeper networks.

**Positional Encoding:**
- Added to the input embeddings to provide the model with information about the order of tokens in the sequence.
- It is added before the first encoder layer.

---

### **Decoder Stack (Right Side)**

The decoder is also composed of `N = 6` identical layers. Each layer contains three sub-layers:

1. **Masked Multi-Head Attention** (orange box)
   - This sub-layer computes attention scores between the decoder's input and the encoder's output.
   - The masking prevents positions from attending to subsequent positions, ensuring that the prediction for position `i` can only depend on known outputs at positions less than `i`.
   - It is followed by a residual connection and layer normalization.

2. **Multi-Head Attention** (orange box)
   - This sub-layer computes attention scores between the decoder's input and the encoder's output.
   - It is followed by a residual connection and layer normalization.

3. **Position-wise Feed-Forward Network** (blue box)
   - This is a simple, fully connected network applied independently to each position in the sequence.
   - It is followed by a residual connection and layer normalization.

**Residual Connections & Layer Normalization:**
- Each sub-layer's output is computed as: `LayerNorm(x + Sublayer(x))`, where `x` is the input to the sub-layer and `Sublayer(x)` is the output of the sub-layer.
- This allows the model to learn to add the input to the output of the sub-layer, preserving information and enabling deeper networks.

**Positional Encoding:**
- Added to the output embeddings to provide the model with information about the order of tokens in the sequence.
- It is added before the first decoder layer.

---

### **Output Layer**

- **Output Embedding** → **Positional Encoding** → **Decoder Stack** → **Linear** → **Softmax** → **Output Probabilities**

The output layer consists of a linear layer followed by a softmax layer, which converts the final output into probabilities over the vocabulary.

---

### **Connections**

- **Inputs** → **Input Embedding** → **Positional Encoding** → **Encoder Stack** → **Decoder Stack** → **Output Embedding** → **Positional Encoding** → **Output Probabilities**
- **Encoder Stack** → **Decoder Stack** (the output of the encoder stack is fed into the decoder stack)
- **Decoder Stack** → **Output Probabilities**

---

### **Summary**

The Transformer model is composed of an encoder stack and a decoder stack, each containing multiple identical layers. Each layer contains one or more sub-layers, which are connected via residual connections and layer normalization. The encoder stack processes the input sequence, and the decoder stack generates the output sequence. The output is ultimately converted into probabilities via a softmax layer.

This architecture allows the model to learn to attend to different parts of the input and output sequences, making it highly effective for sequence-to-sequence tasks.