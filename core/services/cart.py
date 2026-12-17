"""Корзина: отметки, заказы у продавцов, ссылка «Поделиться корзиной»."""
from collections import OrderedDict
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.models import ItemMark, Order, OrderLine, ShareLink
from core.services.selection import build_list


def set_mark(enrollment, category, owned=None, wanted=None):
    mark, _ = ItemMark.objects.get_or_create(enrollment=enrollment, category=category)
    if owned is not None:
        mark.owned = owned
    if wanted is not None:
        mark.wanted = wanted
    mark.save()
    return mark


def create_orders(enrollment):
    """«Купить через СБП»: для разных продавцов формируются отдельные заказы.

    Запись на занятие от оплаты не зависит: заказы её не меняют.
    """
    result = build_list(enrollment)
    by_seller = OrderedDict()
    for line in result.cart_lines:
        by_seller.setdefault(line.product.seller, []).append(line)
    orders = []
    with transaction.atomic():
        for seller, lines in by_seller.items():
            order = Order.objects.create(enrollment=enrollment, seller=seller,
                                         total=sum(ln.price for ln in lines))
            for ln in lines:
                OrderLine.objects.create(order=order, product=ln.product, price=ln.price)
            orders.append(order)
    return orders


def create_share_link(enrollment):
    now = timezone.now()
    return ShareLink.objects.create(enrollment=enrollment, created_at=now,
                                    expires_at=now + timedelta(hours=settings.SHARE_LINK_HOURS))


def revoke_share_links(enrollment):
    return ShareLink.objects.filter(enrollment=enrollment, revoked_at__isnull=True).update(
        revoked_at=timezone.now())


def shared_cart(token):
    """Состав корзины по ссылке: только товары и сумма. None — доступ закрыт."""
    link = ShareLink.objects.select_related("enrollment").filter(token=token).first()
    if link is None or not link.is_valid(timezone.now()):
        return None
    result = build_list(link.enrollment)
    items = [{"name": ln.product.name, "seller": ln.product.seller.name, "price": ln.price,
              "url": ln.product.url} for ln in result.cart_lines]
    return {"items": items, "total": result.cart_total, "expires_at": link.expires_at}
