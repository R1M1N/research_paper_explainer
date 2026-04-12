# ZenithOS Feature Ingestion: The Surgical Break Report (Batch 1: Terminal Domain)

## Goal
To surgically extract high-value features from the user's "Terminal Domain" projects and integrate them directly into ZenithOS agents, creating a unified, intelligent system interface rather than just installing standalone apps.

## User Review Required
> [!IMPORTANT]
> **Strategy Shift**: We are officially discarding the "Satellite Drive" model for core tools. We are now using the **"Internal Integration"** model.
> **Methodology**: We will analyze project source code to understand *how* they implement features, then re-implement or wrap that logic into ZenithOS components (S.I.Y.A, ZenithShell).

## Feature Extraction Analysis

### 1. Project: `btop` & `Edex-UI` (The Skin/Monitor)
**Source**: 
*   `btop`: C++ (Efficient Data Collection)
*   `edex-ui`: Electron/JS (Sci-Fi Visuals, Sound FX, System Classes)

**Core Logic**: 
*   `btop` provides the *raw numbers* (optimized C++ parsing of `/proc`).
*   `edex-ui` provides the *aesthetic soul* (Sound effects on keypress, hex grids, futuristic graphs).

**Target Integration**: **Zenith Monitor (The "Skin")**
*   **Feature A (Visuals)**: We will port `edex-ui`'s "Glassmorphism" and "Grid" layouts to a **Native Rust/COSMIC Applet**, powered by `btop`'s efficient backend data.
*   **Feature B (The "Alive" Factor)**: Extract `edex-ui/src/assets/audio/` sounds (keyboard clicks, scan noises).
    *   *Zenith Upgrade*: S.I.Y.A will use these sounds to give "Physicality" to the OS (e.g., a subtle "scan" sound when AI analyzes a file).

### 2. Project: `waveterm` & `Hyper` (The Nervous System/Shell)
**Source**: 
*   `waveterm`: TypeScript/Go (Block UI, AI Panels)
*   `hyper`: TypeScript/Electron (Plugin Architecture)

**Core Logic**: Block-based rendering and extensible web-tech UI.

**Target Integration**: **Zenith Workstation (The "Interface")**
*   **Feature A (Blocks)**: Adopt `waveterm`'s "Block" paradigm. Outputs are objects, not text.
*   **Feature B (Extensibility)**: Study `hyper`'s `plugins/` architecture to allow ZenithOS agents to inject their own UI elements into the shell.

### 3. Project: `thefuck` & `navi` (The Reflex & Guide)
**Source**: 
*   `thefuck`: Python (Correction Logic)
*   `navi`: Rust (Interactive Cheatsheets)

**Target Integration**: **Zenith Autopilot**
*   **Feature A (Reflex)**: `thefuck` auto-corrects typos.
*   **Feature B (Guide)**: `navi` provides context-aware "Did you mean to run this?" menus.
    *   *Zenith Upgrade*: When you are stuck, S.I.Y.A doesn't just wait. She pops up a `navi`-style menu: "Sir, based on your directory, do you want to run `cargo build`?"

### 4. Project: `gum` & `glow` (The Interaction Layer)
**Source**: Go (Charm.sh libraries)
**Core Logic**: Beautiful, scriptable TUI elements (Spinners, Confirmations, Markdown rendering).

**Target Integration**: **Zenith Installer & S.I.Y.A CLI**
*   **Feature A**: Use `gum` to build the **ZenithOS Post-Install Wizard**. No naked bash scripts. It needs to be a cinematic experience.
*   **Feature B**: Use `glow` to render S.I.Y.A's "Thoughts" in the terminal with rich markdown formatting.

## Implementation Roadmap (Internal Integration)

### Step 1: The "Zenith-Monitor" Prototype
1.  Python script (`zenith_monitor.py`) using `psutil`.
2.  **NEW**: Integrate `edex-ui` sound triggers (play `.wav` on high CPU loads).
3.  **NEW**: Use `gum` to display a beautiful TUI dashboard for the prototype.

### Step 2: The "Zenith-Shell" Wrapper
1.  Configure `zsh` with `gum` and `navi` integrations.
2.  Wrap `thefuck` into a "Smart Enter" key binding.

### Step 3: Deployment
1.  All logic resides in `~/.zenith/modules/`.

2.  No dependence on external drives for these core tools.

## Verification
*   **Intervention Test**: Artificially stress CPU -> Verify Voice Trigger + Power Mode switch.
*   **Correction Test**: Type typos -> Verify auto-suggestion appearance.
