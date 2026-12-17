"""Модели данных веб-сервиса «Серебряный Маршрут».

Состав сущностей соответствует ТЗ ЛР09.08.001, разделы 4.1, 4.2 и приложение А.
"""
import secrets
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

WEEKDAYS = [
    (0, "Понедельник"),
    (1, "Вторник"),
    (2, "Среда"),
    (3, "Четверг"),
    (4, "Пятница"),
    (5, "Суббота"),
    (6, "Воскресенье"),
]


class Category(models.Model):
    """Категория вещей к занятию (палки, обувь, перчатки, термос…)."""

    code = models.SlugField("код", unique=True)
    name = models.CharField("название", max_length=100)

    class Meta:
        verbose_name = "категория вещей"
        verbose_name_plural = "категории вещей"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Restriction(models.Model):
    """Ограничение подбора, которое участник указывает в профиле."""

    code = models.SlugField("код", unique=True)
    name = models.CharField("название", max_length=150)

    class Meta:
        verbose_name = "ограничение"
        verbose_name_plural = "ограничения"

    def __str__(self):
        return self.name


class Participant(models.Model):
    """Профиль участника: идентификатор, возраст и необязательные параметры подбора."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="participant")
    age = models.PositiveSmallIntegerField(
        "возраст", validators=[MinValueValidator(1), MaxValueValidator(120)]
    )
    height_cm = models.PositiveSmallIntegerField(
        "рост, см", null=True, blank=True, validators=[MinValueValidator(50), MaxValueValidator(250)]
    )
    shoe_size = models.PositiveSmallIntegerField(
        "размер обуви", null=True, blank=True, validators=[MinValueValidator(30), MaxValueValidator(50)]
    )
    budget = models.DecimalField(
        "бюджет, руб.", max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    restrictions = models.ManyToManyField(Restriction, blank=True, verbose_name="ограничения")

    class Meta:
        verbose_name = "участник"
        verbose_name_plural = "участники"
        constraints = [
            models.CheckConstraint(check=Q(height_cm__isnull=True) | Q(height_cm__gt=0), name="participant_height_positive"),
            models.CheckConstraint(check=Q(shoe_size__isnull=True) | Q(shoe_size__gte=30, shoe_size__lte=50), name="participant_shoe_bounds"),
            models.CheckConstraint(check=Q(budget__isnull=True) | Q(budget__gte=0), name="participant_budget_nonneg"),
        ]

    @property
    def participant_id(self):
        return f"SR-{self.pk:05d}"

    def __str__(self):
        return f"{self.participant_id} ({self.user.username})"


class Group(models.Model):
    """Группа занятий в центре досуга."""

    VENUES = [("park", "Парк"), ("pool", "Бассейн"), ("hall", "Зал")]

    title = models.CharField("название", max_length=200)
    activity = models.CharField("вид занятия", max_length=100)
    venue = models.CharField("площадка", max_length=10, choices=VENUES)
    outdoor = models.BooleanField("на улице", default=False)
    district = models.CharField("район", max_length=100)
    address = models.CharField("адрес", max_length=255)
    date = models.DateField("дата занятия")
    weekday = models.PositiveSmallIntegerField("день недели", choices=WEEKDAYS, editable=False)
    time = models.TimeField("время")
    cost = models.DecimalField("стоимость, руб.", max_digits=8, decimal_places=2, default=0,
                               validators=[MinValueValidator(Decimal("0"))])
    age_min = models.PositiveSmallIntegerField("возраст от", default=55)
    age_max = models.PositiveSmallIntegerField("возраст до", default=120)
    benefits = models.CharField("льготы", max_length=255, blank=True)
    seats_total = models.PositiveIntegerField("всего мест")
    seats_free = models.PositiveIntegerField("свободных мест")

    class Meta:
        verbose_name = "группа"
        verbose_name_plural = "группы"
        ordering = ["date", "time"]
        constraints = [
            models.CheckConstraint(check=Q(seats_free__gte=0) & Q(seats_free__lte=models.F("seats_total")), name="group_seats_bounds"),
            models.CheckConstraint(check=Q(cost__gte=0), name="group_cost_nonneg"),
            models.CheckConstraint(check=Q(age_min__lte=models.F("age_max")), name="group_age_range"),
        ]

    def save(self, *args, **kwargs):
        self.weekday = self.date.weekday()
        super().save(*args, **kwargs)

    @property
    def is_free(self):
        return self.cost == 0

    def __str__(self):
        return self.title


class GroupItem(models.Model):
    """Шаблон списка: обязательные и дополнительные вещи, заданные сотрудником."""

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="items", verbose_name="группа")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name="категория")
    required = models.BooleanField("обязательная", default=True)
    insole = models.CharField("стелька (для обуви)", max_length=100, blank=True)
    note = models.CharField("пояснение", max_length=255, blank=True)

    class Meta:
        verbose_name = "вещь из шаблона"
        verbose_name_plural = "шаблон списка вещей"
        unique_together = [("group", "category")]

    def __str__(self):
        return f"{self.group}: {self.category}"


class Rule(models.Model):
    """Правило подбора из таблицы условий (приложение А).

    Каждое правило содержит условие, действие и пояснение для участника.
    """

    CONDITIONS = [
        ("age_out_of_range", "Возраст вне диапазона группы"),
        ("activity_at_venue", "Вид занятия на площадке"),
        ("outdoor_months", "Занятие на улице в указанные месяцы"),
        ("height_given", "Указан рост участника"),
        ("restriction", "Указано ограничение"),
        ("shoe_size_known", "Известен размер обуви"),
    ]
    ACTIONS = [
        ("suggest_other_group", "Показать возрастное условие и предложить другую группу"),
        ("add_items", "Добавить вещи в список"),
        ("filter_height", "Оставить модели по росту (включая границы)"),
        ("exclude_without_feature", "Исключить модели без признака и с неизвестным значением"),
        ("filter_shoes", "Оставить обувь нужного размера, нескользящую, со стелькой из шаблона"),
    ]

    order = models.PositiveSmallIntegerField("порядок", default=0)
    condition = models.CharField("условие", max_length=30, choices=CONDITIONS)
    condition_params = models.JSONField("параметры условия", default=dict, blank=True)
    action = models.CharField("действие", max_length=30, choices=ACTIONS)
    action_params = models.JSONField("параметры действия", default=dict, blank=True)
    explanation = models.CharField("пояснение для участника", max_length=255)
    active = models.BooleanField("действует", default=True)

    class Meta:
        verbose_name = "правило подбора"
        verbose_name_plural = "правила подбора"
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.get_condition_display()} → {self.get_action_display()}"


class Seller(models.Model):
    """Продавец товаров."""

    code = models.SlugField("код", unique=True)
    name = models.CharField("название", max_length=150)
    site_url = models.URLField("сайт", blank=True)
    sbp_supported = models.BooleanField("поддерживает переход для оплаты через СБП", default=False)
    checkout_url = models.CharField(
        "адрес страницы оплаты", max_length=255, blank=True,
        help_text="Шаблон адреса, {order} заменяется номером заказа, {items} — кодами товаров",
    )
    available = models.BooleanField("доступен", default=True)
    last_sync = models.DateTimeField("последнее обновление каталога", null=True, blank=True)

    class Meta:
        verbose_name = "продавец"
        verbose_name_plural = "продавцы"

    def __str__(self):
        return self.name


class Product(models.Model):
    """Предложение продавца на витрине."""

    code = models.PositiveIntegerField("код товара", unique=True)
    seller = models.ForeignKey(Seller, on_delete=models.CASCADE, related_name="products", verbose_name="продавец")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products", verbose_name="категория")
    name = models.CharField("название", max_length=200)
    characteristics = models.CharField("характеристики", max_length=500, blank=True)
    price = models.DecimalField("цена, руб.", max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0.01"))])
    in_stock = models.BooleanField("в продаже", default=True)
    discount_percent = models.PositiveSmallIntegerField("льготная скидка, %", default=0,
                                                        validators=[MaxValueValidator(100)])
    discount_condition = models.CharField("условия льготной скидки", max_length=255, blank=True)
    discount_min_age = models.PositiveSmallIntegerField("скидка с возраста", null=True, blank=True)
    discount_confirmed = models.BooleanField("скидка подтверждена", default=False)
    updated_at = models.DateTimeField("время обновления предложения")
    url = models.URLField("карточка товара", blank=True)
    # Признаки для правил подбора (null — значение неизвестно)
    height_min = models.PositiveSmallIntegerField("рост от, см", null=True, blank=True)
    height_max = models.PositiveSmallIntegerField("рост до, см", null=True, blank=True)
    shock_absorbing = models.BooleanField("амортизация", null=True, blank=True)
    shoe_size = models.PositiveSmallIntegerField("размер обуви", null=True, blank=True)
    non_slip = models.BooleanField("нескользящая подошва", null=True, blank=True)
    insole = models.CharField("стелька", max_length=100, blank=True)
    light = models.BooleanField("лёгкий", null=True, blank=True)
    has_button = models.BooleanField("с кнопкой", null=True, blank=True)

    class Meta:
        verbose_name = "товар"
        verbose_name_plural = "товары (витрина)"
        ordering = ["category", "price", "code"]
        indexes = [models.Index(fields=["category", "in_stock", "price", "code"])]
        constraints = [
            models.CheckConstraint(check=Q(price__gt=0), name="product_price_positive"),
        ]

    def effective_price(self, age=None):
        """Цена с учётом подтверждённой льготной скидки (приложение А, п. А.1)."""
        if (
            self.discount_confirmed and self.discount_percent
            and (self.discount_min_age is None or (age is not None and age >= self.discount_min_age))
        ):
            return (self.price * (100 - self.discount_percent) / 100).quantize(Decimal("0.01"))
        return self.price

    @property
    def price_stale(self):
        """Цена помечается устаревшей, если продавец недоступен (ТЗ, п. 4.2)."""
        return not self.seller.available

    def __str__(self):
        return f"{self.code}. {self.name}"


class Enrollment(models.Model):
    """Запись участника в группу."""

    ACTIVE, CANCELLED = "active", "cancelled"
    STATUSES = [(ACTIVE, "Активна"), (CANCELLED, "Отменена")]

    participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name="enrollments", verbose_name="участник")
    group = models.ForeignKey(Group, on_delete=models.PROTECT, related_name="enrollments", verbose_name="группа")
    status = models.CharField("состояние", max_length=10, choices=STATUSES, default=ACTIVE)
    created_at = models.DateTimeField("создана", auto_now_add=True)
    cancelled_at = models.DateTimeField("отменена", null=True, blank=True)

    class Meta:
        verbose_name = "запись"
        verbose_name_plural = "записи"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["participant", "group"], condition=Q(status="active"),
                                    name="one_active_enrollment"),
        ]

    def __str__(self):
        return f"{self.participant} → {self.group}"


class ItemMark(models.Model):
    """Отметки участника в списке: «Уже есть» и выбранные дополнительные вещи."""

    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name="marks")
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    owned = models.BooleanField("уже есть", default=False)
    wanted = models.BooleanField("добавлена в корзину", default=False)

    class Meta:
        unique_together = [("enrollment", "category")]


def _token():
    return secrets.token_urlsafe(24)


class ShareLink(models.Model):
    """Ссылка «Поделиться корзиной» — только товары и сумма, без данных профиля."""

    token = models.CharField(max_length=64, unique=True, default=_token)
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name="share_links")
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    def is_valid(self, now):
        return self.revoked_at is None and now < self.expires_at


class Order(models.Model):
    """Заказ у одного продавца (для разных продавцов — отдельные заказы)."""

    CREATED, PAID, CANCELLED = "created", "paid", "cancelled"
    STATUSES = [(CREATED, "Создан"), (PAID, "Оплачен"), (CANCELLED, "Отменён")]

    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name="orders")
    seller = models.ForeignKey(Seller, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=CREATED)
    total = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "заказ"
        verbose_name_plural = "заказы"

    def checkout_link(self):
        if not self.seller.sbp_supported or not self.seller.checkout_url:
            return None
        codes = ",".join(str(line.product.code) for line in self.lines.all())
        return self.seller.checkout_url.format(order=self.pk, items=codes)


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    price = models.DecimalField(max_digits=10, decimal_places=2)
