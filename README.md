# Shiro for Windows

## Windows 11 x64 installer

Open **ShiroSetup.exe** once. It installs Shiro for your account, adds desktop and Start menu shortcuts, and launches the companion. Allow several GB of free space. The installer includes Python, Whisper base.en, llama.cpp and Qwen 3.5 0.8B. Inference runs locally on CPU. Windows may ask for microphone access. Use Windows Settings → Apps → Installed apps to uninstall Shiro.

## Using Shiro

Launch **Shiro** from Start, or double-click **TalkBot.cmd** when running from source. Shiro floats above your apps. Wait for **Ready** after loading, then click in a text field. Hold **Clean** or **Prompt** with the mouse, or use the global shortcuts below. Shiro follows the pointer, raises its arms when listening and smiles when typing finishes. The sound bars and mouth react to microphone volume. After 10 PM and before 6 AM, Shiro occasionally dozes while idle. Release and leave the cursor in place until **Typing complete** appears. TalkBot writes directly at the caret without using the clipboard. Use **Copy last** and paste manually if the app ignored it. Copy last intentionally replaces clipboard contents. The most recent result stays in memory until replaced or closed.

Drag the character to move the window. Click **−** to shrink it and click the small character to expand it. **×** quits. **Start at sign-in** adds or removes a shortcut for this Windows account. Use **Preview.cmd** separately to test transcription in a console.

For a prompt, try “Create a login page. Make sure it has dark mode and email validation.” The local model returns a task and requirements. TalkBot keeps spoken constraints when the model embellishes them. **Basic formatting** means the last rewrite was unavailable or failed validation. Check the text before sending it.

Hold **F8** or **Ctrl+Alt+J** for direct English transcription. F8 types Whisper’s words, including questions, without asking Ollama to respond, remove fillers or apply corrections. Hold **F9** or **Ctrl+Alt+K** for an AI prompt. Release all keys together. Shiro only lists shortcuts Windows successfully registered. Stay in the same text field until typing finishes. **Ctrl+Alt+F12** exits, or press Ctrl+C in the console.

## Testing a source checkout

1. Run **TalkBot.cmd --check** in PowerShell as shown below. A missing Ollama service leaves speech transcription available. A missing speech model requires setup.
2. Run preview, focus a blank Notepad window and hold F8 while speaking. Try “Meet at four, actually five, on Friday.” Check the console for the spoken words. Use F9 with “Help me plan a two day trip to Pune with a budget of five thousand rupees.” Check that the output asks for a plan and retains the budget. Exit preview before starting normal mode.
3. Double-click **TalkBot.cmd**, allow several minutes for first-time GPU initialization and wait for Ready, and test in Notepad. Verify the text and clipboard before using another app. Hotkeys are reserved while running.

~~~powershell
.\TalkBot.cmd --check
.\TalkBot.cmd --preview
.\TalkBot.cmd
~~~

Edit **talkbot.toml** and restart to apply changes. Use **.\TalkBot.cmd --devices** to find an input, then uncomment microphone and enter the number. Adjust vocabulary for names. Use distinct single keys. The default recording limit is 60 seconds. Longer recordings and audio overflows are discarded. Finish one utterance before starting another.

**Automatic Enter is disabled.** Only in Prompt mode with auto_enter = true, a trailing “send prompt” is stripped and Enter follows a successful rewrite and text insertion. The phrase alone does nothing. A failed or suspect rewrite uses basic formatting without Enter. When disabled the phrase is ordinary speech. Windows cannot confirm the target accepted the text. Enter may send a message or execute a command. Leave this off for terminals or consequential inputs.

## Developer setup from source

Use 64-bit Windows, Python 3.14 with the py launcher and [Ollama for Windows](https://docs.ollama.com/windows). Open Ollama and double-click **Setup.cmd** with internet access. This creates the project environment, installs wheels, downloads the configured speech model, pulls the default Qwen model and checks both engines. If switching rewrite models, pull the corresponding local tag with Ollama and edit the TOML. For a different speech model run **.\TalkBot.cmd --download** after editing the TOML. No CUDA setup is needed for the default CPU speech path.

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe smoke.py --full
.\TalkBot.cmd --file .\sample.wav --mode prompt
ollama list
ollama ps
~~~

The smoke test creates a temporary spoken sentence using Windows SAPI. With **--full** it also runs both modes and checks whether the day survives. File and preview modes print text without typing. The check runs silence through Whisper, validates the input format and sends a synthetic sentence to Ollama. If check fails, confirm Ollama is running and the model appears in ollama list. If speech works but a rewrite fails, inspect the console and close memory-heavy apps. If typing fails, check the cursor and use a normal, non-elevated editor. Use Copy last for manual recovery. Some apps reserve hotkeys or block simulated input.

## Optional sign-in launch

After testing, run **.\Startup.ps1** in PowerShell to create a shortcut for the current user. Run **.\Startup.ps1 -Remove** to remove it. This runs pythonw without a console. Exit with Ctrl+Alt+F12. For console diagnostics quit and run **.\TalkBot.cmd --check**. Keep Ollama available at sign-in if using rewrites.

## Privacy and boundaries

The input stream stays open while TalkBot runs. Audio is buffered in memory only during a hold. The normal app saves no recordings or transcript logs. Whisper uses cached files. Rewriting uses the loopback Ollama service at 127.0.0.1 port 11434. Use local weights and test with the network disconnected. Setup and independent software updates can use the internet.

Normal dictation leaves the clipboard alone. Copy last is manual. Standard Windows edit controls receive text directly. Other apps receive Unicode keystrokes. Line breaks in those apps use Unicode line separators to avoid submitting a chat. Some editors display them as spaces or ignore them. Focus checks compare window and focused control handles when pressed, released and typed. Browser fields can share a handle. Moving a caret within a control is undetectable. Avoid sensitive destinations. The project folder is under OneDrive, so keep personal audio and confidential vocabulary outside synced files.

See [Architecture and roadmap](PLAN.md) for sizing, limitations and validation.

## Building the offline installer

On Windows x64 use Python 3.14 at C:\Python314 and a clean project virtual environment populated by Setup.cmd. Install Inno Setup 6. Run ISCC.exe Shiro.iss from this folder to create dist\ShiroSetup.exe. The installer script targets the default per-user Ollama installation and local model caches. It pins the speech snapshot and Qwen GGUF digest used in this build. Check the paths in Shiro.iss when updating models. Only source builds require a running Ollama service. The installed build uses a private localhost llama.cpp process that exits with Shiro during a normal shutdown.
