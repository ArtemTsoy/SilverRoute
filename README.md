# Веб-сервис «Серебряный Маршрут» (SilverRoute) 1.0

Организация досуга и подбор вещей к занятию для старшего поколения.
Разработано по техническому заданию ЛР09.08.001 ТЗ 01.

Авторы: Цой А. В., Руль М. А. (группа 261-321, Московский Политех).
Репозиторий: https://github.com/ArtemTsoy/SilverRoute

## Состав поставки

| Путь | Содержимое |
|---|---|
| `silverroute/` | настройки проекта Django |
| `core/` | приложение: модели, правила подбора, запись, корзина, импорт каталога |
| `core/migrations/` | миграции базы данных |
| `templates/`, `static/` | интерфейс (HTML, CSS, JavaScript) |
| `data/test_catalog.csv` | тестовый каталог (CSV, UTF-8) |
| `scripts/` | резервное копирование и проверка восстановления |
| `.env.example` | шаблон настроек (пароли не включены) |
| `start.command`, `start.bat` | запуск проекта двойным щелчком |
| `docs/` | блок-схемы, скриншоты, результаты испытаний |
| `MANIFEST.txt` | перечень файлов, номер версии и дата сборки |

## Требования

Python 3.12, PostgreSQL 14+, браузер Chrome, Firefox или Safari.
Сервер: 2 ядра от 2 ГГц, 4 ГБ ОЗУ, 10 ГБ на диске.

## Быстрый запуск

1. Установите Python 3.12 и PostgreSQL, создайте пользователя и базу:
   `createuser silverroute && createdb -O silverroute silverroute`.
2. Запустите `start.command` (macOS/Linux) или `start.bat` (Windows).
   Скрипт создаст `.env`, окружение, таблицы и тестовые данные и откроет http://127.0.0.1:8000/.
3. Войдите как участник `uchastnik` или сотрудник `sotrudnik`. Пароли — в `.env`
   (STAFF_PASSWORD, DEMO_PASSWORD) или выводятся при первом запуске.

## Установка вручную

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env            # заполнить SECRET_KEY, параметры БД и пароли стенда
createuser silverroute && createdb -O silverroute silverroute
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo      # тестовые данные и пример приложения А
.venv/bin/python manage.py runserver
```

В рабочем режиме (`DEBUG=0`) сервис работает за обратным прокси с TLS (HTTPS):
перенаправление на HTTPS и защищённые куки включены.

## Роли

* **Участник** — регистрация на `/register/`, каталог занятий, запись, профиль, список вещей, корзина.
* **Сотрудник** — раздел `/admin/`: расписание (группы), шаблоны списков вещей, правила подбора,
  каталог; импорт каталога продавца из CSV — `/staff/import/`.
* **Родственник** — открывает корзину по ссылке `/share/<код>/` (24 часа, без данных профиля).

## Импорт каталога

CSV в UTF-8, разделитель `;`. Столбцы — см. `data/test_catalog.csv` и `core/services/importer.py`.
Пустое значение признака означает «неизвестно». Из командной строки:
`python manage.py shell -c "from core.services.importer import import_csv; print(import_csv(open('file.csv','rb').read()))"`.

## Резервное копирование и восстановление

* Ежедневная копия: `scripts/backup.sh` (cron: `0 3 * * * /путь/scripts/backup.sh`).
* Проверка копий — еженедельно: `scripts/restore_check.sh backups/<файл>.dump` восстанавливает
  копию в отдельную базу, проверяет SHA-256 и сверяет записи.

## Испытания (ТЗ, раздел 7)

* Испытания 1–7: `python manage.py test core`
* Испытание 8: `python manage.py perf_check --cleanup`
* Испытание 9: `scripts/backup.sh`, затем `scripts/restore_check.sh <файл>`

## Сборка архива

`python scripts/build_archive.py` создаёт `dist/SilverRoute_1.0.zip` и файл контрольной суммы
`dist/SilverRoute_1.0.zip.sha256`. Проверка после передачи: `shasum -a 256 -c SilverRoute_1.0.zip.sha256`.
