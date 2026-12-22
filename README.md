# Maria's Daily DI Dose — self-testing quiz for diagnostic imaging cases

A Streamlit app that quizzes you on **five random cases per day** from Maria's
lecture slide sets. Each case walks through its slides (text + zoomable
radiographs), asks for a prediction on every slide, then reveals the model
answer and shows how many key terms your prediction matched. After the five
daily cases you can unlock unlimited practice.

- **694 cases** parsed from 51 slide decks
- Progress bar advances only when the day's five cases are finished
- Everything is randomised (seeded per day so a refresh keeps the same batch)

## Run locally

```bash
cd "V1"
.venv/bin/streamlit run app.py          # v1.0 (light)
.venv/bin/streamlit run app_v1.1.py     # v1.1 (dark, Back/Next, reset)
```

Open <http://localhost:8501>. Progress is stored in `data/progress.json`.

## v1.1 (app_v1.1.py)

A separate entry point — `app.py` is untouched. It adds:

- **Dark mode** everywhere (forced in-app, so it does not depend on the theme config)
- **← Back / Next slide →** buttons on every slide, before the answer is revealed;
  predictions are kept when you move back and forth
- **↻ Reset today's 5 cases** on the completion screen (with a confirmation) to
  replay the same five; progress already earned stays earned and is not counted twice

Deploy it as a second Streamlit Cloud app from the same repo with main file
`app_v1.1.py` and the same `GIST_TOKEN` / `GIST_ID` secrets. Both apps share the
same gist, so progress carries over between them.

## Deploy on Streamlit Community Cloud

1. Push this folder to a GitHub repository (see "Git" below).
2. Go to <https://share.streamlit.io> → **New app** → pick the repo,
   branch `main`, main file `app.py`.
3. In **Advanced settings → Secrets**, paste your gist credentials (see next section):
   ```
   GIST_TOKEN = "github_pat_..."
   GIST_ID = "0123456789abcdef0123456789abcdef"
   ```
4. Deploy. Every visitor shares the same progress file.

Streamlit Cloud wipes its local disk on restart, so progress is kept in a
private GitHub gist instead. Without the two secrets the app still works and
falls back to the local `data/progress.json` file.

## Progress gist

1. Create a GitHub token with the **gist** scope
   (Settings → Developer settings → Personal access tokens → Tokens (classic),
   tick `gist`; or a fine-grained token with *Gists: read and write*).
2. Run:
   ```bash
   .venv/bin/python tools/setup_gist.py --token ghp_xxxxxxxx
   ```
   It creates a **secret** gist with a `progress.json` file and writes
   `.streamlit/secrets.toml` (git-ignored) with `GIST_TOKEN` and `GIST_ID`.
3. Reuse an existing gist with `--gist-id <id>`.

The app reads the gist at start-up, writes it after every answered case and
caches it for 15 s so normal clicks don't hammer the API. If the network
fails it keeps serving the last known copy and shows a small warning in the
top bar.

## Layout

```
app.py                 Streamlit UI v1.0 (light)
app_v1.1.py            Streamlit UI v1.1 (dark, slide Back/Next, reset today's five)
core/store.py          dataset loader + progress storage (gist or local file)
core/quiz.py           keyword scoring, answer highlighting
core/zoom.py           pan/zoom image viewer (st.iframe)
data/cases.json        694 cases (text, answer, image paths)
data/image_map.json    original image path → web-optimised image
assets/web/            web-sized images used by the app (~99 MB)
tools/build_dataset.py rebuild cases.json from extracted/*/slides.json
tools/prep_images.py   regenerate assets/web from assets/images
tools/setup_gist.py    create the progress gist + secrets.toml
tools/test_flow.py     end-to-end AppTest flow check (v1.0)
tools/test_flow_v11.py flow check for v1.1 (Back/Next, reset + replay)
tools/test_gist.py     gist backend check against a mock API
```

## Git

```bash
git init -b main
git add .
git commit -m "Maria's Daily DI Dose quiz app"
git remote add origin git@github.com:<you>/di-daily-dose.git
git push -u origin main
```

`.gitignore` keeps `.venv/`, `extracted/`, `assets/images/` and
`.streamlit/secrets.toml` out of the repo — only `assets/web/` (~99 MB) is
needed to run the app.

## Rebuilding the dataset (optional)

The source `.ppt` files are in `../DI practice cases`. Extraction used Apache
POI (`poi-5.2.5`, `poi-scratchpad-5.2.5`) to dump each deck to
`extracted/<deck>/slides.json`, then:

```bash
.venv/bin/python tools/build_dataset.py   # slides.json → data/cases.json + assets/images
.venv/bin/python tools/prep_images.py     # assets/images → assets/web
```
