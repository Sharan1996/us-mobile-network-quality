# Run steps

All commands from `D:\us-mobile-network-quality` in the VS Code terminal unless noted.

## 1. Snowflake
Paste `setup/snowflake_setup.sql` into a Snowsight worksheet, select all, Ctrl+Shift+Enter.

## 2. Python environment
```
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 3. Secrets
```
copy .env.example .env
copy dbt\profiles.yml.example dbt\profiles.yml
```
Put your Snowflake password in both. Append `.gitignore.additions` to `.gitignore`, then check:
```
git check-ignore -v .env dbt\profiles.yml
```

## 4. Load data
```
python ingestion\load_census.py
python ingestion\load_ookla.py
```
Ookla downloads two global files (a few hundred MB each) and keeps only US tiles.
If a quarter is not published yet, pass other quarters, e.g. `--quarters 2025-01-01 2026-01-01`.

## 5. dbt
```
cd dbt
dbt debug --profiles-dir .
dbt build --profiles-dir .
```

## 6. App
```
cd ..
streamlit run app\app.py
```
