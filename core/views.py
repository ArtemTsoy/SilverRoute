"""Представления веб-сервиса «Серебряный Маршрут»."""
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.forms import CatalogFilterForm, CatalogImportForm, ProfileForm, RegisterForm
from core.models import Category, Enrollment, Group, Order, Participant, Product
from core.services import cart as cart_service
from core.services.enrollment import EnrollmentError, cancel, enroll
from core.services.importer import ImportError_, import_csv
from core.services.selection import build_list


# ---------- Каталог занятий ----------

def filter_groups(params):
    """Поиск по названию и отбор по району, дню недели и стоимости (ТЗ, п. 4.1)."""
    districts = Group.objects.order_by("district").values_list("district", flat=True).distinct()
    form = CatalogFilterForm(params or None, districts=districts)
    groups = Group.objects.all()
    if form.is_valid():
        d = form.cleaned_data
        if d["q"]:
            groups = groups.filter(Q(title__icontains=d["q"]) | Q(activity__icontains=d["q"]))
        if d["district"]:
            groups = groups.filter(district=d["district"])
        if d["weekday"] is not None:
            groups = groups.filter(weekday=d["weekday"])
        if d["cost"] == "free":
            groups = groups.filter(cost=0)
        elif d["cost"] == "paid":
            groups = groups.filter(cost__gt=0)
        if d["cost_max"] is not None:
            groups = groups.filter(cost__lte=d["cost_max"])
    return form, groups


def catalog(request):
    form, groups = filter_groups(request.GET)
    return render(request, "core/catalog.html", {"form": form, "groups": groups})


def group_detail(request, pk):
    group = get_object_or_404(Group, pk=pk)
    return render(request, "core/group_detail.html", {"group": group})


def _participant(request):
    try:
        return request.user.participant
    except Participant.DoesNotExist:
        return None


@login_required
def enroll_confirm(request, pk):
    """«Записаться» → подтверждение записи."""
    group = get_object_or_404(Group, pk=pk)
    participant = _participant(request)
    if participant is None:
        messages.error(request, "Для записи нужен профиль участника.")
        return redirect("group_detail", pk=pk)
    age_ok = group.age_min <= participant.age <= group.age_max
    if request.method == "POST":
        try:
            enrollment = enroll(participant, group.pk)
        except EnrollmentError as exc:
            messages.error(request, str(exc))
            return redirect("group_detail", pk=pk)
        messages.success(request, f"Запись подтверждена: {group.title}.")
        return redirect("checklist", pk=enrollment.pk)
    others = Group.objects.filter(activity=group.activity, age_min__lte=participant.age,
                                  age_max__gte=participant.age).exclude(pk=group.pk)
    return render(request, "core/enroll_confirm.html",
                  {"group": group, "age_ok": age_ok, "others": others})


@login_required
def my_enrollments(request):
    participant = _participant(request)
    enrollments = participant.enrollments.select_related("group") if participant else []
    return render(request, "core/my_enrollments.html", {"enrollments": enrollments})


@login_required
@require_POST
def enrollment_cancel(request, pk):
    participant = _participant(request)
    get_object_or_404(Enrollment, pk=pk, participant=participant)
    cancel(pk, participant)
    messages.success(request, "Запись отменена, место возвращено в группу.")
    return redirect("my_enrollments")


# ---------- Профиль ----------

@login_required
def profile(request):
    """Изменять параметры и ограничения может только владелец профиля."""
    participant = _participant(request)
    if participant is None:
        messages.info(request, "Профиль участника есть только у участников. Учётная запись сотрудника его не имеет.")
        return redirect("admin:index" if request.user.is_staff else "catalog")
    form = ProfileForm(request.POST or None, instance=participant)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Профиль сохранён. Списки вещей пересчитаны.")
        return redirect("profile")
    return render(request, "core/profile.html", {"form": form, "participant": participant})


def register(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        Participant.objects.create(user=user, age=form.cleaned_data["age"])
        login(request, user)
        return redirect("profile")
    return render(request, "registration/register.html", {"form": form})


# ---------- Список вещей и корзина ----------

def _own_enrollment(request, pk):
    return get_object_or_404(Enrollment.objects.select_related("group", "participant"),
                             pk=pk, participant__user=request.user, status=Enrollment.ACTIVE)


@login_required
def checklist(request, pk):
    enrollment = _own_enrollment(request, pk)
    if request.method == "POST":
        category = get_object_or_404(Category, code=request.POST.get("category"))
        action = request.POST.get("action")
        if action == "owned":
            cart_service.set_mark(enrollment, category, owned=True)
        elif action == "not_owned":
            cart_service.set_mark(enrollment, category, owned=False)
        elif action == "add":
            cart_service.set_mark(enrollment, category, wanted=True)
        elif action == "remove":
            cart_service.set_mark(enrollment, category, wanted=False)
        return redirect("checklist", pk=pk)
    result = build_list(enrollment)
    links = enrollment.share_links.filter(revoked_at__isnull=True).order_by("-created_at")
    return render(request, "core/checklist.html",
                  {"enrollment": enrollment, "r": result, "share_links": links})


@login_required
@require_POST
def buy_sbp(request, pk):
    enrollment = _own_enrollment(request, pk)
    orders = cart_service.create_orders(enrollment)
    if not orders:
        messages.error(request, "Корзина пуста.")
        return redirect("checklist", pk=pk)
    return redirect(f"/enrollments/{pk}/orders/?ids=" + ",".join(str(o.pk) for o in orders))


@login_required
def orders(request, pk):
    enrollment = _own_enrollment(request, pk)
    ids = [int(i) for i in request.GET.get("ids", "").split(",") if i.isdigit()]
    qs = enrollment.orders.filter(pk__in=ids).select_related("seller").prefetch_related("lines__product")
    return render(request, "core/orders.html", {"enrollment": enrollment, "orders": qs})


@login_required
@require_POST
def share_create(request, pk):
    enrollment = _own_enrollment(request, pk)
    cart_service.create_share_link(enrollment)
    messages.success(request, "Ссылка создана. Срок действия — 24 часа.")
    return redirect("checklist", pk=pk)


@login_required
@require_POST
def share_revoke(request, pk):
    enrollment = _own_enrollment(request, pk)
    cart_service.revoke_share_links(enrollment)
    messages.success(request, "Ссылка отозвана.")
    return redirect("checklist", pk=pk)


def shared_cart(request, token):
    data = cart_service.shared_cart(token)
    if data is None:
        return render(request, "core/shared_closed.html", status=410)
    return render(request, "core/shared_cart.html", data)


# ---------- Тестовая страница продавца (оплата без списания средств) ----------

def test_seller_checkout(request, order_id):
    order = get_object_or_404(Order.objects.select_related("seller"), pk=order_id)
    if request.method == "POST":
        if request.POST.get("action") == "pay":
            order.status = Order.PAID
        else:
            order.status = Order.CANCELLED
        order.save(update_fields=["status"])
    return render(request, "core/test_seller.html", {"order": order})


# ---------- Витрина ----------

def showcase(request):
    products = Product.objects.select_related("seller", "category").filter(in_stock=True)
    category = request.GET.get("category")
    if category:
        products = products.filter(category__code=category)
    page = Paginator(products, 30).get_page(request.GET.get("page"))
    return render(request, "core/showcase.html",
                  {"page": page, "categories": Category.objects.all(), "category": category})


# ---------- Сотрудник: импорт каталога ----------

@staff_member_required
def catalog_import(request):
    form = CatalogImportForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            n = import_csv(form.cleaned_data["file"].read())
        except ImportError_ as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"Загружено предложений: {n}.")
            return redirect("catalog_import")
    return render(request, "core/catalog_import.html", {"form": form})


# ---------- JSON API ----------

def api_groups(request):
    _, groups = filter_groups(request.GET)
    data = [{
        "id": g.id, "title": g.title, "district": g.district, "address": g.address,
        "weekday": g.get_weekday_display(), "date": g.date.isoformat(), "time": g.time.strftime("%H:%M"),
        "cost": str(g.cost), "age": f"{g.age_min}–{g.age_max}", "benefits": g.benefits,
        "seats_free": g.seats_free,
    } for g in groups[:100]]
    return JsonResponse({"groups": data})


@login_required
def api_checklist(request, pk):
    enrollment = _own_enrollment(request, pk)
    r = build_list(enrollment)

    def line(ln):
        return {"category": ln.category.name, "required": ln.required, "owned": ln.owned,
                "in_cart": ln.in_cart, "explanations": ln.explanations, "note": ln.note,
                "product": ln.product and {"code": ln.product.code, "name": ln.product.name,
                                           "seller": ln.product.seller.name, "price": str(ln.price),
                                           "price_stale": ln.product.price_stale}}
    return JsonResponse({
        "season": r.season, "warnings": [w["text"] for w in r.warnings],
        "items": [line(ln) for ln in r.lines], "required_total": str(r.required_total),
        "cart_total": str(r.cart_total), "budget": r.budget and str(r.budget),
        "budget_diff": r.budget_diff is not None and str(r.budget_diff) or None,
    })
