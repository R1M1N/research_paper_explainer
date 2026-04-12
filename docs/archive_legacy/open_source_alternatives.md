# Open Source Alternatives for ZenithOS

Strategy: Maximize "Sovereignty" (Local/Self-Hosted) while minimizing API Costs.

## 1. Browser Cloud & Scraping Scaling

**Problem**: Large scraping jobs get blocked by IP bans. Paid APIs (Browserbase, ScraperAPI) handle rotation but cost money.

### Free / Open Source Solution:

1.  **Self-Hosted "Browser Cloud"**:
    - **Tool**: [Browserless](https://github.com/browserless/browserless)
    - **How**: Run the `browserless/chrome` Docker container.
    - **Command**: `docker run -p 3000:3000 browserless/chrome`
    - **Usage**: Connect Playwright to `ws://localhost:3000`. It behaves exactly like a cloud browser API but runs on your machine (or cheap VPS).
    - **Scaling**: Spin up multiple containers on different ports or machines.

2.  **Smart IP Rotation**:
    - **Tool**: [Tor](https://www.torproject.org/)
    - **How**: Route traffic through the Tor SOCKS5 proxy (localhost:9050).
    - **Rotation**: Send `SIGNAL NEWNYM` to control port 9051 to get a fresh IP instantly.
    - **Cost**: $0.
    - **Trade-off**: Slightly slower than residential proxies, but infinitely rotating.

## 2. Voice Organ (Full Duplex)

**Problem**: ElevenLabs is expensive ($22/mo for 100k chars). OpenAI TTS is paid.

### Free / Open Source Solution:

1.  **Text-to-Speech (TTS)**:
    - **Winner**: **Kokoro-82M** (2024 Model).
    - **Why**: Beats models 100x its size. Runs in real-time on CPU/Consumer GPU. Sound quality rivals ElevenLabs.
    - **Alternative**: **Piper** (Faster, runs on Raspberry Pi, slightly robotic).

2.  **Speech-to-Text (STT)**:
    - **Winner**: **Whisper (OpenAI)** via `insanely-fast-whisper`.
    - **Why**: Industry standard. Runs locally. `large-v3` is extremely accurate. `distil-whisper` is ultra-fast.

3.  **Voice Activity Detection (VAD)**:
    - **Winner**: **Silero VAD**.
    - **Why**: Detects speech in <30ms. Essential for "interrupting" the AI (Full Duplex).

## 3. Visual & 3D

**Problem**: Midjourney is closed/paid.

### Free / Open Source Solution:

1.  **Image Generation**:
    - **Winner**: **Flux.1 (Schnell)**.
    - **Why**: State-of-the-art open weights. "Schnell" version generates high-quality images in 4 steps (fast!).
    - **Runner Up**: Stable Diffusion XL (SDXL) Turbo.

2.  **3D Reconstruction**:
    - **Tool**: **TripoSR** (by Stability AI & Tripo).
    - **Why**: Image -> 3D Object in <1 second locally.
    - **Tool**: **Trellis** (New, high quality geometry).

## 4. Google Apps Script (GAS)

**Problem**: Need cloud triggers/notifications without a server.

### Free / Open Source Capabilities:

- **Limits**:
  - **Runtime**: 6 mins/script (plenty for email/logging).
  - **Email**: 100 emails/day (Consumer Gmail).
  - **Triggers**: 20/user/day (approx).
  - **URL Fetch**: 20,000 calls/day.

- **Use Cases for Zenith**:
  1.  **Research Digests**: "Send me a summary of these 5 papers every morning." (Automated Email).
  2.  **Knowledge DB**: "Log every paper metadata to a Google Sheet." (Free hosted database).
  3.  **Calendar**: "Block out time to read 'Attention is All You Need'." (Calendar API).
  4.  **Drive**: "Save PDF to Drive folder." (Free 15GB storage).
