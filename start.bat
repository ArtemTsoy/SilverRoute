@echo off
rem Запуск SilverRoute в Windows двойным щелчком.
rem Нужны Python 3.12 и запущенный PostgreSQL (см. README.md).
chcp 65001 >nul
cd /d "%~dp0"
set FIRST=
if not exist .env (
  copy .env.example .env >nul
  python -c "import secrets;p='.env';s=open(p,encoding='utf-8').read();s=s.replace('SECRET_KEY=замените-на-случайную-строку','SECRET_KEY='+secrets.token_urlsafe(40)).replace('DEBUG=0','DEBUG=1').replace('SECURE_SSL_REDIRECT=1','SECURE_SSL_REDIRECT=0');open(p,'w',encoding='utf-8').write(s)"
  set FIRST=1
)
if not exist .venv python -m venv .venv
.venv\Scripts\pip install -q -r requirements.txt
.venv\Scripts\python manage.py migrate
if defined FIRST .venv\Scripts\python manage.py seed_demo
start "" http://127.0.0.1:8000/
.venv\Scripts\python manage.py runserver 127.0.0.1:8000
