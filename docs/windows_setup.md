# Windows setup guide (Windows 10 / 11, MySQL 8.0, Python 3.10+)

Run the commands in **PowerShell** from the project folder (the folder containing `app.py`).
Replace `YourPasswordHere` with your own MySQL password - never share or commit it.

## 1. Check what is installed

```powershell
python --version          # needs 3.10 or newer
pip --version
mysql --version           # MySQL 8.0.x
```
If `mysql` is "not recognized", MySQL is either not installed or not on PATH. Add
`C:\Program Files\MySQL\MySQL Server 8.0\bin` to PATH (or call the full path), or install it from
https://dev.mysql.com/downloads/installer/ . Python: https://www.python.org/downloads/ (tick *Add python.exe to PATH*).

Check that the server is running:
```powershell
Get-Service MySQL80       # Status should be Running   (Start-Service MySQL80 as Administrator)
```

## 2. Virtual environment and dependencies

```powershell
cd path\to\E-SCIM
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
If activation is blocked: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` and activate again.

## 3. Configure `.env`

```powershell
copy .env.example .env
notepad .env
```
Set at least `DB_USER`, `DB_PASSWORD` (and `DB_HOST/DB_PORT` if different). Keep `DB_NAME=retail_system`.

## 4. Create the database and load the data

Option A - the project tool (no mysql.exe needed, safe to repeat):
```powershell
python -m database.setup_db
```
Option B - the SQL files with the mysql client (the `source` form works in PowerShell; the `<` redirect does not):
```powershell
mysql -u root -p -e "source database/schema.sql"
mysql -u root -p -e "source database/views.sql"
mysql -u root -p -e "source database/seed.sql"
```
**Already have the Review-2 tables?** Do *not* use the commands above first. Run, in this order:
```powershell
mysql -u root -p -e "source database/migrate_existing.sql"    # ONCE only
mysql -u root -p -e "source database/schema.sql"
mysql -u root -p -e "source database/views.sql"
mysql -u root -p -e "source database/seed.sql"
```
Return the demo to its pristine state at any time (**deletes all rows** of the demo database):
```powershell
python -m database.setup_db --reset
```
(you must type the database name to confirm).

## 5. Test the connection, then launch

```powershell
python -c "from database.connection import check_connection; print(check_connection())"
streamlit run app.py
```
The app opens at http://localhost:8501 . The same connection check runs at start-up; if it fails the page shows
what to fix instead of crashing.

## 6. Run the tests

The tests use a **separate** database `retail_system_test` (created, wiped and refilled automatically - it must
end in `_test`). The MySQL user therefore needs permission to create databases (the `root` user has it).
```powershell
python -m pytest                 # everything (about 3 minutes)
python -m pytest tests\test_orders.py -v
python -m pytest -k "not ui_flows"   # skip the slower browser-less UI tests
```

## 7. Troubleshooting

| Message / symptom | Meaning and fix |
|---|---|
| `MySQL rejected the user name or password` | Wrong `DB_USER` / `DB_PASSWORD` in `.env`. Test with `mysql -u root -p`. |
| `Cannot reach MySQL at 127.0.0.1:3306` | Server not running (`Start-Service MySQL80`) or wrong `DB_PORT`. |
| `Database 'retail_system' does not exist` | Run `python -m database.setup_db`. |
| `Authentication plugin 'caching_sha2_password' ...` | Use a current `mysql-connector-python` (`pip install -U mysql-connector-python`). |
| `Access denied ... to database` while running tests | The MySQL user cannot create `retail_system_test`; use `root` or `GRANT ALL ON retail\_system%.* TO 'user'@'localhost';` |
| `'streamlit' is not recognized` | The virtual environment is not active - run `.\.venv\Scripts\Activate.ps1`. |
| Port 8501 busy | `streamlit run app.py --server.port 8502` |
| `ModuleNotFoundError: config` | Run commands from the project folder (where `app.py` is), not from a sub-folder. |
| Table or column error after an old import | You have the Review-2 tables: use the migration path in section 4. |
