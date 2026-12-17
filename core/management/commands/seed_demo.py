"""Заполняет учебный стенд: справочники, правила приложения А, группы и пример А.2.

Пароли учётных записей берутся из переменных DEMO_PASSWORD и STAFF_PASSWORD
(файл .env). В исходный код и архив пароли не входят.
"""
import os
import secrets
from datetime import date, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import (Category, Enrollment, Group, GroupItem, ItemMark, Participant, Restriction,
                         Rule, Seller)
from core.services.importer import import_csv
from django.conf import settings

CATEGORIES = [
    ("poles", "Палки для скандинавской ходьбы"),
    ("shoes", "Обувь"),
    ("gloves", "Перчатки"),
    ("thermos", "Термос"),
    ("swim_cap", "Шапочка для бассейна"),
    ("pool_slippers", "Тапочки для бассейна"),
]

RULES = [
    dict(order=1, condition="age_out_of_range", action="suggest_other_group",
         explanation="Возрастное условие группы: {age_min}–{age_max} лет. Выберите другую группу."),
    dict(order=2, condition="activity_at_venue",
         condition_params={"activity": "Скандинавская ходьба", "venue": "park"},
         action="add_items",
         action_params={"required": ["poles", "shoes"], "optional": ["thermos"],
                        "filters": {"thermos": {"light": True, "has_button": True}}},
         explanation="Скандинавская ходьба в парке: палки и обувь обязательны, "
                     "лёгкий термос с кнопкой — дополнительно."),
    dict(order=3, condition="outdoor_months", condition_params={"months": [12, 1, 2]},
         action="add_items", action_params={"required": ["gloves"]},
         explanation="Занятие на улице с декабря по февраль: нужны перчатки."),
    dict(order=4, condition="height_given", action="filter_height",
         action_params={"category": "poles"},
         explanation="Палки подобраны по росту {height} см по таблице производителя, включая границы."),
    dict(order=5, condition="restriction", condition_params={"code": "shock_poles"},
         action="exclude_without_feature",
         action_params={"category": "poles", "feature": "shock_absorbing"},
         explanation="Ограничение «Только палки с амортизацией»: модели без амортизации "
                     "и с неизвестным значением исключены."),
    dict(order=6, condition="shoe_size_known", action="filter_shoes",
         action_params={"category": "shoes"},
         explanation="Обувь размера {size} с нескользящей подошвой, стелька: {insole}."),
]


def _password(var, stdout):
    value = os.environ.get(var)
    if not value:
        value = secrets.token_urlsafe(9)
        stdout.write(f"{var} не задан, сгенерирован пароль: {value}")
    return value


class Command(BaseCommand):
    help = "Заполнить учебный стенд тестовыми данными"

    @transaction.atomic
    def handle(self, *args, **options):
        for code, name in CATEGORIES:
            Category.objects.update_or_create(code=code, defaults={"name": name})
        Restriction.objects.update_or_create(code="shock_poles",
                                             defaults={"name": "Только палки с амортизацией"})
        Rule.objects.all().delete()
        for r in RULES:
            Rule.objects.create(**r)

        Seller.objects.update_or_create(code="test-sbp", defaults=dict(
            name="Тестовый продавец (СБП)", site_url="https://test-sbp.example",
            sbp_supported=True, checkout_url="/test-seller/{order}/"))
        Seller.objects.update_or_create(code="shop-b", defaults=dict(
            name="Магазин «Спорт-Б»", site_url="https://shop-b.example", sbp_supported=False))
        with open(settings.BASE_DIR / "data" / "test_catalog.csv", "rb") as f:
            n = import_csv(f.read())

        groups = [
            dict(title="Скандинавская ходьба в парке «Сокольники»", activity="Скандинавская ходьба",
                 venue="park", outdoor=True, district="Сокольники",
                 address="Москва, парк «Сокольники», центральный вход", date=date(2026, 12, 15),
                 time=time(11, 0), cost=0, age_min=55, age_max=90,
                 benefits="Бесплатно для пенсионеров", seats_total=12),
            dict(title="Скандинавская ходьба в Измайловском парке", activity="Скандинавская ходьба",
                 venue="park", outdoor=True, district="Измайлово",
                 address="Москва, Измайловский парк, Главная аллея", date=date(2026, 12, 17),
                 time=time(10, 0), cost=0, age_min=60, age_max=95,
                 benefits="Бесплатно для пенсионеров", seats_total=10),
            dict(title="Скандинавская ходьба, группа 70+", activity="Скандинавская ходьба",
                 venue="park", outdoor=True, district="Сокольники",
                 address="Москва, парк «Сокольники», центральный вход", date=date(2026, 12, 22),
                 time=time(12, 0), cost=0, age_min=70, age_max=95,
                 benefits="Бесплатно для пенсионеров", seats_total=8),
            dict(title="Аквааэробика", activity="Аквааэробика", venue="pool", outdoor=False,
                 district="Сокольники", address="Москва, ул. Русаковская, бассейн центра досуга",
                 date=date(2026, 12, 16), time=time(9, 30), cost=Decimal("150"), age_min=55,
                 age_max=85, benefits="Скидка 50% по социальной карте", seats_total=15),
        ]
        created = []
        for g in groups:
            obj, _ = Group.objects.update_or_create(
                title=g["title"], defaults={**g, "seats_free": g["seats_total"]})
            created.append(obj)
        walk, aqua = created[0], created[3]
        cats = {c.code: c for c in Category.objects.all()}
        for g in created[:3]:
            GroupItem.objects.update_or_create(group=g, category=cats["shoes"], defaults=dict(
                required=True, insole="анатомическая", note="Удобная обувь для ходьбы"))
        GroupItem.objects.update_or_create(group=aqua, category=cats["swim_cap"],
                                           defaults=dict(required=True, note="Нужна для бассейна"))
        GroupItem.objects.update_or_create(group=aqua, category=cats["pool_slippers"],
                                           defaults=dict(required=True, note="Нужны для бассейна"))

        User = get_user_model()
        staff, _ = User.objects.get_or_create(username="sotrudnik", defaults={"is_staff": True,
                                                                              "is_superuser": True})
        staff.set_password(_password("STAFF_PASSWORD", self.stdout))
        staff.save()

        # Пример А.2: участнику 68 лет, рост 170 см, размер обуви 41, бюджет 4 000 руб.
        user, _ = User.objects.get_or_create(username="uchastnik")
        user.set_password(_password("DEMO_PASSWORD", self.stdout))
        user.save()
        participant, _ = Participant.objects.update_or_create(user=user, defaults=dict(
            age=68, height_cm=170, shoe_size=41, budget=Decimal("4000")))
        participant.restrictions.set(Restriction.objects.filter(code="shock_poles"))
        Enrollment.objects.filter(participant=participant).delete()
        enrollment = Enrollment.objects.create(participant=participant, group=walk)
        walk.seats_free = walk.seats_total - 1
        walk.save()
        ItemMark.objects.create(enrollment=enrollment, category=cats["gloves"], owned=True)

        self.stdout.write(self.style.SUCCESS(
            f"Готово: товаров {n}, групп {len(created)}, правил {len(RULES)}."))
