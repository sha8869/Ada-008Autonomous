# Deploying ADA008 on Streamlit Community Cloud (Free & Fast)

1. Get a free API key at https://console.groq.com/keys.
2. Push these files (`ui.py`, `real.py`, `tool.py`, `mem.py`, `requirements.txt`, `.gitignore`) to a GitHub repository.
3. Open https://share.streamlit.io -> **Create app** -> select your repo and set **Main file path** to `ui.py`.
4. Open **Advanced settings -> Secrets** and add:
   ```toml
   GROQ_API_KEY = "gsk_your_key_here"
   ```
5. Click **Deploy** — your permanent public ADA008 URL will be live in ~2 minutes with ~1–2 second responses.
