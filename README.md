# Multimodal Image QA API

FastAPI service implementing `POST /answer-image`, using Claude's vision
capability to answer questions about receipts, invoices, tables, and charts.

## Files

- `app.py` — the API (FastAPI + Anthropic SDK)
- `requirements.txt` — dependencies
- `render.yaml` — Render deploy config (Blueprint)
- `test_local.py` — quick local smoke test script

## 1. Get a Gemini API key

Go to https://aistudio.google.com/apikey and create a free API key.

**Never paste a real key into a chat, commit it to git, or hardcode it in
`app.py`.** It only ever goes into an environment variable (locally in
your shell, and in Render's dashboard for deployment). If a key is ever
pasted somewhere it shouldn't be, regenerate it immediately from the same
page.

## 2. Test locally (optional but recommended)

```bash
cd multimodal-qa-api
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

export GEMINI_API_KEY=your-key-here
uvicorn app:app --reload
```

In another terminal:

```bash
python3 test_local.py /path/to/some_receipt.png "What is the grand total on the receipt?"
```

You should see something like:

```json
{"answer": "4089.35"}
```

## 3. Deploy to Render

### Option A — Blueprint (uses render.yaml)

1. Push this folder to a new GitHub repo.
2. Go to https://dashboard.render.com/blueprints → **New Blueprint Instance**.
3. Connect the repo. Render will read `render.yaml` automatically.
4. When prompted, set the environment variable:
   - `GEMINI_API_KEY` = your key from step 1.
5. Click **Apply** / **Create**. Render will build and deploy.

### Option B — Manual Web Service

1. Push this folder to a GitHub repo.
2. Go to https://dashboard.render.com → **New > Web Service**.
3. Connect your repo.
4. Settings:
   - **Environment**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app:app --host 0.0.0.0 --port $PORT`
5. Under **Environment Variables**, add `GEMINI_API_KEY`.
6. Create Web Service. Wait for the build to finish.

Render will give you a public URL like:

```
https://multimodal-qa-api-xxxx.onrender.com
```

Your endpoint will be:

```
POST https://multimodal-qa-api-xxxx.onrender.com/answer-image
```

## 4. Verify against the deployed URL

```bash
curl -X POST https://multimodal-qa-api-xxxx.onrender.com/answer-image \
  -H "Content-Type: application/json" \
  -d "{\"image_base64\": \"$(base64 -i receipt.png)\", \"question\": \"What is the grand total on the receipt?\"}"
```

Expected response:

```json
{"answer": "4089.35"}
```

## Notes on the implementation

- **CORS**: enabled for all origins via `CORSMiddleware`, so the grader's
  Cloudflare Worker can call the endpoint cross-origin.
- **Numeric answers**: the model is instructed to return bare values, and
  `clean_numeric_answer()` strips any stray currency symbols/commas/units
  as a safety net (e.g. `"$4,089.35"` → `"4089.35"`).
- **Image format detection**: `detect_media_type()` sniffs PNG/JPEG/GIF/WEBP
  magic bytes from the base64 payload, and `strip_data_url_prefix()` handles
  inputs sent as `data:image/png;base64,...` as well as raw base64.
- **Free tier note**: Render's free web services spin down after inactivity
  and take ~30-60s to cold-start on the first request. If the grader has a
  tight timeout, consider pinging your `/` health-check endpoint a minute
  before grading, or upgrading to a paid instance for the grading window.
