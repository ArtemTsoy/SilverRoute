"""Испытание 8: поиск и подбор на 5 000 товарах при 10 одновременных пользователях.

Пределы (ТЗ, п. 4.1.1): поиск — до 2 с, формирование списка — до 3 с.
Команда дополняет каталог товарами до 5 000, создаёт 10 участников и выполняет
10 повторов: в каждом 10 потоков одновременно выполняют поиск и формирование списка.
"""
import random
import threading
import time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import connection
from django.test import Client
from django.utils import timezone

from core.models import Category, Enrollment, Group, Participant, Product, Restriction, Seller

LOAD_CODE_START = 100000


class Command(BaseCommand):
    help = "Проверка времени отклика (испытание 8)"

    def add_arguments(self, parser):
        parser.add_argument("--products", type=int, default=5000)
        parser.add_argument("--users", type=int, default=10)
        parser.add_argument("--repeats", type=int, default=10)
        parser.add_argument("--cleanup", action="store_true", help="удалить нагрузочные данные после проверки")

    def fill_catalog(self, total):
        need = total - Product.objects.count()
        if need <= 0:
            return
        rnd = random.Random(42)
        sellers = list(Seller.objects.all())
        cats = list(Category.objects.all())
        now = timezone.now()
        start = max(LOAD_CODE_START, (Product.objects.order_by("-code").values_list("code", flat=True).first() or 0) + 1)
        objs = []
        for i in range(need):
            cat = rnd.choice(cats)
            h = rnd.randint(140, 185)
            objs.append(Product(
                code=start + i, seller=rnd.choice(sellers), category=cat,
                name=f"{cat.name} модель {start + i}", characteristics="Нагрузочный каталог",
                price=Decimal(rnd.randint(300, 6000)), in_stock=rnd.random() > 0.1, updated_at=now,
                height_min=h, height_max=h + 15, shock_absorbing=rnd.choice([True, False, None]),
                shoe_size=rnd.randint(36, 46), non_slip=rnd.choice([True, False]),
                insole=rnd.choice(["анатомическая", "плоская"]), light=rnd.choice([True, False]),
                has_button=rnd.choice([True, False]),
            ))
        Product.objects.bulk_create(objs, batch_size=1000)

    def handle(self, *args, **o):
        self.fill_catalog(o["products"])
        group = Group.objects.get(title__startswith="Скандинавская ходьба в парке")
        User = get_user_model()
        restriction = Restriction.objects.get(code="shock_poles")
        enrollments = []
        for i in range(o["users"]):
            user, _ = User.objects.get_or_create(username=f"load_user_{i}")
            p, _ = Participant.objects.get_or_create(user=user, defaults=dict(
                age=68, height_cm=170, shoe_size=41, budget=Decimal("4000")))
            p.restrictions.set([restriction])
            e = Enrollment.objects.filter(participant=p, group=group, status="active").first()
            if e is None:
                e = Enrollment.objects.create(participant=p, group=group)
            enrollments.append(e)

        self.stdout.write(f"Товаров в каталоге: {Product.objects.count()}, пользователей: {o['users']}")
        worst_search = worst_list = 0.0
        ok = True
        for rep in range(1, o["repeats"] + 1):
            times = {"search": [], "list": []}
            barrier = threading.Barrier(o["users"])

            def worker(e):
                c = Client()
                c.force_login(e.participant.user)
                barrier.wait()
                t = time.perf_counter()
                r = c.get("/api/groups/", {"q": "ходьба", "weekday": 1, "cost": "free"})
                times["search"].append(time.perf_counter() - t)
                assert r.status_code == 200
                t = time.perf_counter()
                r = c.get(f"/api/enrollments/{e.pk}/list/")
                times["list"].append(time.perf_counter() - t)
                assert r.status_code == 200
                connection.close()

            threads = [threading.Thread(target=worker, args=(e,)) for e in enrollments]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            s, l = max(times["search"]), max(times["list"])
            worst_search, worst_list = max(worst_search, s), max(worst_list, l)
            passed = s <= 2.0 and l <= 3.0
            ok = ok and passed
            self.stdout.write(f"Повтор {rep:2}: поиск макс. {s:.3f} с, список макс. {l:.3f} с — "
                              f"{'соблюдено' if passed else 'ПРЕВЫШЕНО'}")
        self.stdout.write(f"Худшее время: поиск {worst_search:.3f} с (предел 2 с), "
                          f"список {worst_list:.3f} с (предел 3 с)")
        if o["cleanup"]:
            Product.objects.filter(code__gte=LOAD_CODE_START).delete()
            User.objects.filter(username__startswith="load_user_").delete()
        self.stdout.write(self.style.SUCCESS("Испытание 8 пройдено") if ok
                          else self.style.ERROR("Испытание 8 не пройдено"))
