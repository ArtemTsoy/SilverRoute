"""Импорт каталога продавца из CSV в кодировке UTF-8 (ТЗ, п. 4.5).

Столбцы файла:
code;seller;category;name;characteristics;price;in_stock;discount_percent;
discount_condition;discount_min_age;discount_confirmed;url;height_min;height_max;
shock_absorbing;shoe_size;non_slip;insole;light;has_button

Пустое значение признака означает «неизвестно».
"""
import csv
import io
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from core.models import Category, Product, Seller

COLUMNS = ["code", "seller", "category", "name", "characteristics", "price", "in_stock",
           "discount_percent", "discount_condition", "discount_min_age", "discount_confirmed", "url",
           "height_min", "height_max", "shock_absorbing", "shoe_size", "non_slip", "insole",
           "light", "has_button"]


class ImportError_(Exception):
    pass


def _bool(value):
    value = (value or "").strip().lower()
    if value in ("1", "да", "true", "yes"):
        return True
    if value in ("0", "нет", "false", "no"):
        return False
    return None


def _int(value, field, line, low=None, high=None):
    value = (value or "").strip()
    if not value:
        return None
    try:
        number = int(value)
    except ValueError:
        raise ImportError_(f"Строка {line}: поле {field} должно быть целым числом")
    if (low is not None and number < low) or (high is not None and number > high):
        raise ImportError_(f"Строка {line}: поле {field} вне допустимых границ")
    return number


def import_csv(data):
    """Загружает каталог. data — байты или текст в UTF-8. Возвращает число строк."""
    if isinstance(data, bytes):
        try:
            data = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ImportError_("Файл должен быть в кодировке UTF-8")
    reader = csv.DictReader(io.StringIO(data), delimiter=";")
    missing = set(COLUMNS) - set(reader.fieldnames or [])
    if missing:
        raise ImportError_("В файле нет столбцов: " + ", ".join(sorted(missing)))

    sellers = {s.code: s for s in Seller.objects.all()}
    categories = {c.code: c for c in Category.objects.all()}
    now = timezone.now()
    count = 0
    seen = set()
    with transaction.atomic():
        for line, row in enumerate(reader, start=2):
            seller = sellers.get(row["seller"].strip())
            category = categories.get(row["category"].strip())
            if seller is None:
                raise ImportError_(f"Строка {line}: неизвестный продавец {row['seller']}")
            if category is None:
                raise ImportError_(f"Строка {line}: неизвестная категория {row['category']}")
            try:
                price = Decimal(row["price"].strip().replace(",", "."))
            except InvalidOperation:
                raise ImportError_(f"Строка {line}: неверная цена")
            if price <= 0:
                raise ImportError_(f"Строка {line}: цена должна быть положительной")
            h_min = _int(row["height_min"], "height_min", line, 1, 250)
            h_max = _int(row["height_max"], "height_max", line, 1, 250)
            if h_min and h_max and h_min > h_max:
                raise ImportError_(f"Строка {line}: height_min больше height_max")
            Product.objects.update_or_create(
                code=_int(row["code"], "code", line, 1),
                defaults=dict(
                    seller=seller, category=category, name=row["name"].strip(),
                    characteristics=row["characteristics"].strip(), price=price,
                    in_stock=_bool(row["in_stock"]) is not False,
                    discount_percent=_int(row["discount_percent"], "discount_percent", line, 0, 100) or 0,
                    discount_condition=row["discount_condition"].strip(),
                    discount_min_age=_int(row["discount_min_age"], "discount_min_age", line, 1, 120),
                    discount_confirmed=bool(_bool(row["discount_confirmed"])),
                    url=row["url"].strip(), updated_at=now,
                    height_min=h_min, height_max=h_max,
                    shock_absorbing=_bool(row["shock_absorbing"]),
                    shoe_size=_int(row["shoe_size"], "shoe_size", line, 30, 50),
                    non_slip=_bool(row["non_slip"]), insole=row["insole"].strip(),
                    light=_bool(row["light"]), has_button=_bool(row["has_button"]),
                ),
            )
            count += 1
            seen.add(seller.code)
        for code in seen:
            seller = sellers[code]
            seller.available = True
            seller.last_sync = now
            seller.save(update_fields=["available", "last_sync"])
    return count
