# Git & GitHub Submission Steps (Matches Tab `7 GitHub Steps`)

Use these exact PowerShell commands from `c:\Users\pande\Downloads\data_analyst_project` to publish your project cleanly to GitHub:

1. **Create an empty repository on GitHub** (do NOT add README or `.gitignore` on GitHub since both already exist here):
   - Recommended name: `credit-card-fraud-pattern-analysis`
   - Visibility: `Public` (so faculty can inspect it from the link).

2. **Initialize & commit locally** (skip `git init` if already initialized):
   ```powershell
   git init
   git branch -M main
   git status
   git add .
   git commit -m "Initial commit: Credit Card Transaction and Fraud Pattern Analysis"
   ```

3. **Connect to your GitHub repo & push:**
   ```powershell
   git remote add origin https://github.com/<your-username>/credit-card-fraud-pattern-analysis.git
   git push -u origin main
   ```

4. **Verify on GitHub:**
   - Check that `README.md` renders nicely with the key results table and folder tree.
   - Open `reports/charts/` on GitHub to confirm all 4 PNG charts display properly.
   - Confirm `data/fraud_analytics.db` is NOT pushed (excluded cleanly via `.gitignore` — anyone can regenerate it with `python src/03_load_sql.py`).

5. **Optional — Deploy Free Streamlit Live Demo Link:**
   - Go to https://share.streamlit.io → sign in with GitHub → select your repo, branch `main`, main file path `app/streamlit_app.py` → click **Deploy**.
   - Paste the live URL (and your 3-minute demo video link) into the **Demo Link** section of `README.md`, then commit and push.
