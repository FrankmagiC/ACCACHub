# ACC Chatbot - Railway Deployment

This folder contains a separate copy of the chatbot server configured for Railway deployment.

## Folder Structure

```
railway-deploy/
  ACCChatbot/
    server.py              # Modified for Railway (uses PORT env var)
    website_knowledge.json # ACC knowledge base (copy from ACCACH/ACCChatbot/)
    chat_intents.json      # Chat intents (copy from ACCACH/ACCChatbot/)
    knowledge_policy.json  # Policy data (copy from ACCACH/ACCChatbot/)
    knowledge_bundle.js    # Browser knowledge bundle (copy from ACCACH/ACCChatbot/)
    offline_search.js      # Local fallback search (copy from ACCACH/ACCChatbot/)
    index.html             # ACCChatbot UI (copy from ACCACH/ACCChatbot/)
  index.html               # Main ACC site (copy from ACCACH/index.html)
  script.js                # Main site JS (copy from ACCACH/script.js)
  styles.css               # Main site CSS (copy from ACCACH/styles.css)
  Procfile                 # Railway start command
  railway.toml             # Railway configuration
  requirements.txt         # Python dependencies (stdlib only)
  .gitignore               # Git ignore rules
```

## Files to Copy from Original Project

Copy these files from your original project into `railway-deploy/`:

**From `ACCACH/ACCChatbot/` → `railway-deploy/ACCChatbot/`:**
- `website_knowledge.json`
- `chat_intents.json`
- `knowledge_policy.json`
- `knowledge_bundle.js`
- `offline_search.js`
- `index.html`

**From `ACCACH/` → `railway-deploy/`:**
- `index.html` (main site)
- `script.js`
- `styles.css`

## Deploy to Railway

1. **Initialize git** (if not already):
   ```powershell
   git init
   git add .
   git commit -m "Initial Railway deploy"
   ```

2. **Push to GitHub** and connect Railway to your repo.

3. **Set environment variables** in Railway dashboard:
   - `LLM_API_KEY` = your iProg API key
   - `LLM_PROVIDER` = `iprog` (optional, default)

4. **Deploy** — Railway will detect the Procfile and start the server.

5. **Access your chatbot** at the Railway URL (e.g., `https://your-app.railway.app/ACCChatbot/index.html`)

## Key Change for Railway

The server now uses `PORT` environment variable instead of hardcoded 8000:
```python
port = int(os.environ.get("PORT", 8000))
ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
```

## Security

- Set `LLM_API_KEY` in Railway dashboard (not in code)
- The key is never embedded in the source
- Railway injects it at runtime as an environment variable
