# CMR CLASSES — Local AI Instagram automation (₹0 AI API spend)

This corrected build uses **Ollama on your Windows PC** for AI text generation and Pillow for branded graphic composition. It does not call Claude, OpenAI, Gemini, or any paid AI API.

## Important reality check

- The daily task runs on your Windows PC, not on GitHub-hosted runners. Your PC must be ON, signed in (or configured for task execution), connected to the internet, and Ollama must be running at 9:00 AM India time.
- If the PC is off, the task can run when the PC becomes available because `StartWhenAvailable` is enabled, but it will be late.
- Graphics are generated locally from a professional template; this build does **not** run a diffusion image-generation model. The AI creates the educational content and copy.
- The model's self-review is not independent fact-checking. Current affairs, breaking news, exam notices, dates, statistics and unverified claims are deliberately excluded.
- Instagram's official publishing API requires an Instagram professional account, a Meta app/token with the correct publishing permission, and a publicly accessible image URL.
- The image is hosted from a public GitHub repository so Meta can fetch it. Keep credentials only in `.env`, which is git-ignored. Never commit `.env`.
- The account owner must review at least the first few generated posts before enabling unattended publishing.

## 1. Requirements

1. Windows 10/11 and Python 3.10+.
2. Ollama installed and running.
3. A local model. On your PC, try the model already used before: `ollama pull qwen3:4b`.
4. Git installed and authenticated to GitHub (`gh auth login` or Git Credential Manager).
5. A public GitHub repository dedicated to image hosting, e.g. `cmr-classes-instagram`. Public is needed for the raw image URL to be fetched by Meta. Do not store secrets there.
6. An Instagram Business or Creator account and a Meta app configured for Instagram Login, with `instagram_business_basic` and `instagram_business_content_publish` permissions and a valid long-lived token. Use the API version currently supported in your Meta app dashboard.

## 2. Prepare the public image-hosting repository

Create a **public** empty GitHub repository. Clone it to your PC, then copy all files from this project into that clone. The `.git` folder must remain. Commit and push the project files. The public repository exposes code, the bundled CMR logo, and published post images; it must never contain `.env`, access tokens, passwords, or private customer information.

If you already have this project folder, initialize/connect it to the public repository only after checking `.gitignore`:

```powershell
git init
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/cmr-classes-instagram.git
git add .
git commit -m "Initial CMR automation"
git push -u origin main
```

## 3. Install local automation

Open PowerShell in the project folder:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install_windows.ps1
```

Edit `.env` and fill in:

- `OLLAMA_MODEL=qwen3:4b` (or another model installed locally)
- `IG_TOKEN` — Instagram Login long-lived token
- `IG_USER_ID` — Instagram professional account user ID from Meta's API flow
- `IG_API_VERSION` — currently supported version, e.g. the version shown in your Meta app docs/dashboard; do not guess this value
- `GITHUB_OWNER`, `GITHUB_REPO`, `GITHUB_BRANCH`, `IMAGE_BASE_URL`
- Keep `PUBLISH_ENABLED=false` until all tests pass.

## 4. Test before publishing

```powershell
ollama list
ollama run qwen3:4b
```

Exit Ollama's interactive prompt, then run:

```powershell
.\.venv\Scripts\python.exe cmr_bot.py test-ollama
.\.venv\Scripts\python.exe cmr_bot.py preview
```

Open `posts\YYYY-MM-DD.jpg` and inspect the logo, Hindi rendering, facts and layout. The logo is composited from the original file without cropping, masking, recoloring or redrawing. Check the generated `posts\YYYY-MM-DD.json` too.

To test Meta publishing, ensure the image repository is public, configure `.env`, then set `PUBLISH_ENABLED=true` and run:

```powershell
.\.venv\Scripts\python.exe cmr_bot.py run
```

Check Instagram itself. If the result is uncertain after a timeout, **do not rerun immediately**; check Instagram first to avoid duplicate publishing. If publishing is successful, keep `PUBLISH_ENABLED=true` for the scheduled task.

## 5. Daily schedule

The installer creates a Windows Task Scheduler task for 9:00 AM local time. Check it in Task Scheduler → Task Scheduler Library → `CMR CLASSES Daily Instagram Post`. Your PC and internet must be available. The task creates one post per day and publishes only when `PUBLISH_ENABLED=true`.

Run manually any time:

```powershell
.\.venv\Scripts\python.exe cmr_bot.py preview
.\.venv\Scripts\python.exe cmr_bot.py run
.\.venv\Scripts\python.exe cmr_bot.py report
```

## 6. Security and limitations

- `.env` is excluded from Git. Do not paste tokens into chat, screenshots, source files, or GitHub issues.
- Use a dedicated public repository only for the public code/logo/post images. Do not upload student data or messages.
- Tokens expire or permissions can change; monitor Meta's token validity and renew through the official Meta flow when required.
- Ollama can produce incorrect content. The internal critique is only a consistency check, not a verified fact-check. Review posts regularly.
- The current report is a local publishing log, not full Instagram reach/engagement analytics. Insights are not yet implemented in this local build.
- This starter does not automatically reply to comments/DMs or track admissions/enquiries.
- No service can guarantee exact 9:00:00 execution; Windows may delay tasks if the PC is asleep/off.

## Branding rules

Use the exact supplied CMR CLASSES logo on every post. Do not recreate, recolor, crop, mask, or distort it. Only proportional resizing is allowed. Do not add Pariksha Bindu or old CMR Art's Class branding. Keep all content truthful and relevant to CMR CLASSES.
