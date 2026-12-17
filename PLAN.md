# Architecture review and implementation roadmap

## Feasibility on this PC

The Ryzen 5 5600H, GTX 1650 with 4,096 MiB VRAM, 7.35 GiB usable RAM and about 38.6 GiB initial free disk space support a compact local pipeline. One reading showed 3,906 MiB free VRAM but just 0.71 GiB available RAM. These figures change with application load. Close memory-heavy apps before benchmarking.

| Component | Starting choice | Reason and upgrade test |
| --- | --- | --- |
| Speech | faster-whisper base.en, CPU int8 | Leaves the GPU available to Ollama. Compare small.en on technical names if memory permits. |
| Rewriting | [Qwen 3.5 0.8B](https://ollama.com/library/qwen3.5:0.8b) | Ollama reported a 1.3 GB local download. Runtime buffers and context need additional space. Compare 2B only if the smaller model misses constraints. |
| Runtime | Ollama automatic placement, 2,048 tokens, 30-minute keep-alive | Check placement with ollama ps. Warmup reduces first-use delay. Eviction trades occasional reloads for available memory. |
| Capture | Windows default input, mono 16 kHz float32 | A one-minute buffer is about 3.7 MiB before concatenation. The model and other applications dominate memory use. |

The proposed 8 GB GPU tier exceeds the installed VRAM. Avoid assuming the plan's latency or simultaneous residency. For GPU speech, check the [faster-whisper prerequisites](https://github.com/SYSTRAN/faster-whisper#gpu) and test compatible CUDA libraries and compute types before changing the configuration. More system RAM would give other apps and model loading greater headroom. Measure paging before buying hardware.

## Design decisions

1. One key owns a bounded recording. The sound callback copies frames under a short lock. A single consumer serializes recognition, optional prompt rewriting and direct typing. Repeated key-downs and overlapping jobs cannot reorder text. The tradeoff is that busy presses are ignored.
2. Voice activity detection and independent utterances reduce silence hallucinations. Vocabulary is a hint. Short utterances may still be missed. Only English is configured.
3. Clean returns the Whisper transcript directly. In Prompt mode the original speech determines whether Enter is eligible. The local model never controls that decision. Only Prompt uses Ollama for speech processing. A timeout, empty response or truncated generation falls back to basic formatting. The same fallback covers changed number sets, common code output and excessive expansion. These checks can reject valid edits. F9 requests a structured task and requirements using a JSON schema. A local parser preserves explicit spoken clauses when the model adds unsupported details. A fluent but incorrect rewrite can still pass. Review names, negations, numbers and dates.
4. The standard HTTP client talks directly to [Ollama chat](https://docs.ollama.com/api/chat) without proxy discovery or redirects. The timeout bounds socket waits. A service failure may delay an utterance. Cached speech weights support offline use. Verify the entire workflow disconnected.
5. A Windows mutex prevents two active instances. Foreground and focused control checks reduce accidental typing into a different app. Normal insertion uses native editing or Unicode input without clipboard access. See README for operational risks.

## Roadmap and acceptance criteria

| Stage | Deliverable | Acceptance check |
| --- | --- | --- |
| 1. Provision | Python environment, cached weights, local runtime | Run Setup.cmd, check models, then run --check offline. |
| 2. Exercise the engine | Hotkeys, English transcription, two rewrite modes and fallback | Run unit tests and smoke.py. In preview, compare a correction and a multi-part prompt against the original intent. |
| 3. Verify on the desktop | Microphone, hotkeys and clipboard | Try both keys in Notepad. Change windows during inference and confirm cancellation. Copy different text during processing and confirm it survives. Test with Ollama stopped. |
| 4. Tune | A repeatable local benchmark | Use ten short and ten long clips per mode. Record cold start separately. Track median and slowest speech and rewrite times, meaning errors and RAM pressure. Change only one model at a time. |
| 5. Roll out | Optional background launch | Toggle Start at sign-in in Mochi after validation. Verify quit and removal. Keep Enter off until the intended app has passed a harmless test. |
| 6. Improve | Future enhancements | Prioritize a cancel key, then a review window for high-impact prompts. |
