"""Контрольные испытания по ТЗ, раздел 7.1 (испытания 1–7).

Испытание 8 (нагрузка) — команда perf_check, испытание 9 (восстановление копии) —
скрипты scripts/backup.sh и scripts/restore_check.sh.
"""
import threading
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase
from django.utils import timezone

from core.models import Category, Enrollment, Group, ItemMark, Order, Participant, ShareLink
from core.services.enrollment import NoSeats, cancel, enroll
from core.services.selection import build_list


def seed():
    call_command("seed_demo", stdout=open("/dev/null", "w"))


def make_participant(username, age=68):
    user = get_user_model().objects.create_user(username=username, password="test-pass-123")
    return Participant.objects.create(user=user, age=age)


class Test1Enrollment(TestCase):
    """1. Выбрать бесплатную группу по вторникам и подтвердить запись дважды."""

    def setUp(self):
        seed()
        self.p = make_participant("tester1")
        self.c = Client()
        self.c.force_login(self.p.user)

    def test_double_confirm_creates_one(self):
        resp = self.c.get("/api/groups/", {"weekday": 1, "cost": "free"})
        groups = resp.json()["groups"]
        self.assertTrue(groups)
        self.assertTrue(all(g["weekday"] == "Вторник" and Decimal(g["cost"]) == 0 for g in groups))
        group = Group.objects.get(pk=groups[0]["id"])
        before = group.seats_free
        self.c.post(f"/groups/{group.pk}/enroll/")
        resp = self.c.post(f"/groups/{group.pk}/enroll/", follow=True)
        self.assertContains(resp, "Вы уже записаны")
        self.assertEqual(Enrollment.objects.filter(participant=self.p, group=group,
                                                   status="active").count(), 1)
        group.refresh_from_db()
        self.assertEqual(group.seats_free, before - 1)


class Test2LastSeat(TransactionTestCase):
    """2. Двум участникам одновременно занять последнее место, затем отменить запись."""

    def setUp(self):
        seed()
        self.group = Group.objects.get(title__startswith="Скандинавская ходьба, группа 70+")
        self.group.seats_free = 1
        self.group.save()
        self.a = make_participant("tester_a", 75)
        self.b = make_participant("tester_b", 76)

    def test_concurrent(self):
        results = {}
        barrier = threading.Barrier(2)

        def worker(p):
            barrier.wait()
            try:
                results[p.pk] = enroll(p, self.group.pk)
            except NoSeats as exc:
                results[p.pk] = exc
            finally:
                connection.close()

        threads = [threading.Thread(target=worker, args=(p,)) for p in (self.a, self.b)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        winners = [r for r in results.values() if isinstance(r, Enrollment)]
        losers = [r for r in results.values() if isinstance(r, NoSeats)]
        self.assertEqual(len(winners), 1)
        self.assertEqual(len(losers), 1)
        self.assertEqual(str(losers[0]), "Свободных мест в группе нет.")
        self.group.refresh_from_db()
        self.assertEqual(self.group.seats_free, 0)
        cancel(winners[0].pk, winners[0].participant)
        self.group.refresh_from_db()
        self.assertEqual(self.group.seats_free, 1)


class SelectionBase(TestCase):
    def setUp(self):
        seed()
        self.enrollment = Enrollment.objects.get(participant__user__username="uchastnik")
        self.p = self.enrollment.participant
        self.c = Client()
        self.c.force_login(self.p.user)


class Test3AppendixA(SelectionBase):
    """3. Пример из приложения А: те же товары и сумма 3 600 руб., повтор даёт тот же результат."""

    def test_example(self):
        def snapshot():
            r = build_list(self.enrollment)
            return [(ln.category.code, ln.product and ln.product.code, ln.price, ln.owned)
                    for ln in r.lines], r.required_total, r.budget_diff, r.total_with_optional

        first = snapshot()
        lines, total, diff, with_opt = first
        chosen = {code: prod for code, prod, _, _ in lines}
        self.assertEqual(chosen["poles"], 2)        # П2
        self.assertEqual(chosen["shoes"], 10)       # обувь 2 400 руб.
        self.assertEqual(total, Decimal("3600"))
        self.assertEqual(diff, Decimal("400"))
        self.assertEqual(with_opt, Decimal("4200"))
        self.assertEqual(snapshot(), first)


class Test4Height(SelectionBase):
    """4. Убрать рост, затем ввести отрицательное значение."""

    def test_height(self):
        data = {"age": 68, "height_cm": "", "shoe_size": 41, "budget": "4000",
                "restrictions": [r.pk for r in self.p.restrictions.all()]}
        self.c.post("/profile/", data)
        self.p.refresh_from_db()
        self.assertIsNone(self.p.height_cm)
        resp = self.c.get(f"/enrollments/{self.enrollment.pk}/")
        self.assertContains(resp, "подбор палок отложен")
        data["height_cm"] = "-170"
        resp = self.c.post("/profile/", data)
        self.assertEqual(resp.status_code, 200)  # форма возвращена с ошибкой
        self.p.refresh_from_db()
        self.assertIsNone(self.p.height_cm)


class Test5Budget(SelectionBase):
    """5. Добавить термос, отметить «Уже есть» и снизить бюджет до 2 000 руб."""

    def test_budget(self):
        url = f"/enrollments/{self.enrollment.pk}/"
        self.c.post(url, {"category": "thermos", "action": "add"})
        self.c.post(url, {"category": "thermos", "action": "owned"})
        self.p.budget = Decimal("2000")
        self.p.save()
        r = build_list(self.enrollment)
        thermos = next(ln for ln in r.lines if ln.category.code == "thermos")
        self.assertFalse(thermos.in_cart)
        self.assertIn(thermos, r.lines)  # вещь осталась в списке
        self.assertEqual(r.budget_over, Decimal("1600"))
        self.assertContains(self.c.get(url), "Превышение бюджета на 1\u00a0600")


class Test6Share(SelectionBase):
    """6. Открыть ссылку в другом браузере, затем отозвать и открыть повторно."""

    def test_share(self):
        self.c.post(f"/enrollments/{self.enrollment.pk}/share/")
        link = ShareLink.objects.get(enrollment=self.enrollment)
        other = Client()
        resp = other.get(f"/share/{link.token}/")
        self.assertContains(resp, "3\u00a0600")
        self.assertContains(resp, "Палки для скандинавской ходьбы П2")
        self.assertNotContains(resp, "uchastnik")
        self.assertNotContains(resp, "SR-")
        self.assertNotContains(resp, "170")
        self.c.post(f"/enrollments/{self.enrollment.pk}/share/revoke/")
        self.assertEqual(other.get(f"/share/{link.token}/").status_code, 410)
        # Срок действия 24 часа
        self.c.post(f"/enrollments/{self.enrollment.pk}/share/")
        link2 = ShareLink.objects.filter(revoked_at__isnull=True).get()
        self.assertEqual(link2.expires_at - link2.created_at, timedelta(hours=24))
        link2.expires_at = timezone.now() - timedelta(seconds=1)
        link2.save()
        self.assertEqual(other.get(f"/share/{link2.token}/").status_code, 410)


class Test7Sbp(SelectionBase):
    """7. Открыть тестовую оплату через СБП и отменить её."""

    def test_sbp(self):
        url = f"/enrollments/{self.enrollment.pk}/"
        self.c.post(url, {"category": "thermos", "action": "add"})
        r = build_list(self.enrollment)
        cart = sorted((ln.product.code, ln.price) for ln in r.cart_lines)
        self.c.post(f"/enrollments/{self.enrollment.pk}/buy/")
        orders = Order.objects.filter(enrollment=self.enrollment)
        self.assertEqual(orders.count(), 2)  # два продавца — два заказа
        ordered = sorted((ln.product.code, ln.price) for o in orders for ln in o.lines.all())
        self.assertEqual(ordered, cart)
        sbp = orders.get(seller__sbp_supported=True)
        page = Client().get(sbp.checkout_link())
        for line in sbp.lines.all():
            self.assertContains(page, line.product.name)
        Client().post(sbp.checkout_link(), {"action": "cancel"})
        sbp.refresh_from_db()
        self.assertEqual(sbp.status, Order.CANCELLED)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.status, Enrollment.ACTIVE)


class ValidationTests(TestCase):
    """Проверки сервера: положительная цена, границы размеров (ТЗ, п. 4.2)."""

    def setUp(self):
        seed()

    def test_import_rejects_bad_price(self):
        from core.services.importer import ImportError_, import_csv
        header = open("data/test_catalog.csv", encoding="utf-8").readline()
        bad = header + "99;test-sbp;poles;Плохие палки;;-5;1;0;;;0;;150;160;1;;;;;\n"
        with self.assertRaises(ImportError_):
            import_csv(bad)

    def test_shoe_size_bounds(self):
        p = make_participant("tester_v")
        c = Client()
        c.force_login(p.user)
        c.post("/profile/", {"age": 68, "shoe_size": 99})
        p.refresh_from_db()
        self.assertIsNone(p.shoe_size)
