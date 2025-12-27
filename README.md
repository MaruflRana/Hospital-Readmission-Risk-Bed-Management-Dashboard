# Hospital Management Dashboard (Django)

## Run locally
```powershell
# create venv, install deps
pip install -r requirements.txt

# migrate
python manage.py migrate

# seed demo users (optional)
python manage.py seed_roles --reset
python manage.py seed_demo

# run
.\scripts\dev.ps1
