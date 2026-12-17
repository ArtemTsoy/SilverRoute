#!/bin/sh
# Запуск SilverRoute на macOS/Linux двойным щелчком (или: sh start.command).
# Нужны Python 3.12 и запущенный PostgreSQL (см. README.md).
cd "$(dirname "$0")"
if [ ! -f .env ]; then
  cp .env.example .env
  python3 -c "import secrets,re;p='.env';s=open(p,encoding='utf-8').read();s=s.replace('SECRET_KEY=замените-на-случайную-строку','SECRET_KEY='+secrets.token_urlsafe(40)).replace('DEBUG=0','DEBUG=1').replace('SECURE_SSL_REDIRECT=1','SECURE_SSL_REDIRECT=0');open(p,'w',encoding='utf-8').write(s)"
  echo "Создан файл .env. Задайте STAFF_PASSWORD и DEMO_PASSWORD или пароли будут сгенерированы."
  FIRST=1
fi
# Если PostgreSQL установлен через Homebrew, но не запущен (например, после перезагрузки), запускаем его.
if command -v pg_isready >/dev/null 2>&1 && ! pg_isready -q; then
  if command -v brew >/dev/null 2>&1; then
    for d in "$(brew --prefix)"/var/postgresql@*; do
      [ -d "$d" ] && LC_ALL=en_US.UTF-8 pg_ctl -D "$d" -l "$d/server.log" start && break
    done
    sleep 2
  fi
fi
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python manage.py migrate
[ -n "$FIRST" ] && .venv/bin/python manage.py seed_demo
( sleep 2; open http://127.0.0.1:8000/ 2>/dev/null || xdg-open http://127.0.0.1:8000/ ) &
.venv/bin/python manage.py runserver 127.0.0.1:8000
