"""Подбор вещей к занятию по правилам приложения А.

Подбор детерминирован: без нейросетей, обучения моделей и внешних сервисов
(ТЗ, п. 4.8). При одинаковых исходных данных и версии каталога результат совпадает.
"""
from dataclasses import dataclass, field
from decimal import Decimal

from core.models import Category, Group, GroupItem, ItemMark, Product, Rule

SEASONS = {12: "зима", 1: "зима", 2: "зима", 3: "весна", 4: "весна", 5: "весна",
           6: "лето", 7: "лето", 8: "лето", 9: "осень", 10: "осень", 11: "осень"}


def season_for(date):
    """Сезон определяется по дате занятия."""
    return SEASONS[date.month]


@dataclass
class Need:
    category: Category
    required: bool
    explanations: list = field(default_factory=list)
    filters: dict = field(default_factory=dict)  # признак товара -> требуемое значение
    insole: str = ""


@dataclass
class Line:
    category: Category
    required: bool
    explanations: list
    product: Product | None = None
    price: Decimal | None = None
    note: str = ""
    owned: bool = False
    wanted: bool = False

    @property
    def in_cart(self):
        """Вещь попадает в корзину, если её нет у участника и найден товар."""
        if self.owned or self.product is None:
            return False
        return self.required or self.wanted


@dataclass
class Result:
    group: Group
    season: str
    warnings: list
    required_lines: list
    optional_lines: list
    budget: Decimal | None
    required_total: Decimal
    cart_total: Decimal
    optional_total: Decimal

    @property
    def lines(self):
        return self.required_lines + self.optional_lines

    @property
    def cart_lines(self):
        return [ln for ln in self.lines if ln.in_cart]

    @property
    def budget_diff(self):
        """Остаток (>0) или превышение (<0) бюджета по обязательным покупкам."""
        if self.budget is None:
            return None
        return self.budget - self.required_total

    @property
    def total_with_optional(self):
        return self.required_total + self.optional_total

    @property
    def budget_over(self):
        """Превышение бюджета обязательными покупками (0 — бюджет не превышен)."""
        diff = self.budget_diff
        return -diff if diff is not None and diff < 0 else Decimal("0")

    @property
    def optional_diff(self):
        if self.budget is None:
            return None
        return self.budget - self.total_with_optional

    @property
    def optional_over(self):
        diff = self.optional_diff
        return -diff if diff is not None and diff < 0 else Decimal("0")


def _condition_holds(rule, participant, group):
    p = rule.condition_params
    if rule.condition == "age_out_of_range":
        return not (group.age_min <= participant.age <= group.age_max)
    if rule.condition == "activity_at_venue":
        return group.activity == p.get("activity") and group.venue == p.get("venue")
    if rule.condition == "outdoor_months":
        return group.outdoor and group.date.month in p.get("months", [])
    if rule.condition == "height_given":
        return participant.height_cm is not None
    if rule.condition == "restriction":
        return participant.restrictions.filter(code=p.get("code")).exists()
    if rule.condition == "shoe_size_known":
        return participant.shoe_size is not None
    return False


def _add_need(needs, categories, code, required, explanation, filters=None, insole=""):
    category = categories[code]
    need = needs.get(code)
    if need is None:
        need = needs[code] = Need(category=category, required=required)
    need.required = need.required or required
    if explanation and explanation not in need.explanations:
        need.explanations.append(explanation)
    if filters:
        need.filters.update(filters)
    if insole:
        need.insole = insole
    return need


def build_list(enrollment):
    """Формирует список вещей и корзину для записи участника."""
    participant = enrollment.participant
    group = enrollment.group
    categories = {c.code: c for c in Category.objects.all()}
    needs = {}
    warnings = []

    # 1. Шаблон списка, заданный сотрудником для занятия
    for item in GroupItem.objects.filter(group=group).select_related("category"):
        _add_need(needs, categories, item.category.code, item.required,
                  item.note or "Указано в шаблоне занятия", insole=item.insole)

    rules = list(Rule.objects.filter(active=True))
    holding = [r for r in rules if _condition_holds(r, participant, group)]

    # 2. Правила, добавляющие вещи и предупреждения
    for rule in holding:
        a = rule.action_params
        if rule.action == "suggest_other_group":
            others = Group.objects.filter(
                activity=group.activity, age_min__lte=participant.age, age_max__gte=participant.age
            ).exclude(pk=group.pk)
            warnings.append({
                "text": rule.explanation.format(age_min=group.age_min, age_max=group.age_max),
                "groups": list(others),
            })
        elif rule.action == "add_items":
            for code in a.get("required", []):
                _add_need(needs, categories, code, True, rule.explanation)
            for code in a.get("optional", []):
                _add_need(needs, categories, code, False, rule.explanation,
                          filters=a.get("filters", {}).get(code))

    # 3. Правила, отбирающие модели
    height_rule = None
    for rule in holding:
        a = rule.action_params
        cat = a.get("category")
        if cat not in needs:
            continue
        need = needs[cat]
        if rule.action == "filter_height":
            height_rule = rule
            need.filters["height"] = participant.height_cm
            need.explanations.append(rule.explanation.format(height=participant.height_cm))
        elif rule.action == "exclude_without_feature":
            need.filters[a["feature"]] = True
            need.explanations.append(rule.explanation)
        elif rule.action == "filter_shoes":
            need.filters["shoe_size"] = participant.shoe_size
            need.filters["non_slip"] = True
            if need.insole:
                need.filters["insole"] = need.insole
            need.explanations.append(rule.explanation.format(size=participant.shoe_size, insole=need.insole or "любая"))

    # Рост не указан, а палки нужны — подбор палок откладывается
    deferred = set()
    height_rules = [r for r in rules if r.action == "filter_height"]
    for r in height_rules:
        cat = r.action_params.get("category")
        if cat in needs and participant.height_cm is None and height_rule is None:
            deferred.add(cat)

    marks = {m.category_id: m for m in ItemMark.objects.filter(enrollment=enrollment)}

    required_lines, optional_lines = [], []
    for code, need in needs.items():
        mark = marks.get(need.category.id)
        line = Line(category=need.category, required=need.required, explanations=need.explanations,
                    owned=bool(mark and mark.owned), wanted=bool(mark and mark.wanted))
        if code in deferred:
            line.note = "Рост не указан — подбор палок отложен. Укажите рост в профиле."
        else:
            product = choose_product(need, participant.age)
            if product is None:
                line.note = "Подходящих предложений нет."
            else:
                line.product = product
                line.price = product.effective_price(participant.age)
        (required_lines if need.required else optional_lines).append(line)

    order = {"poles": 0, "shoes": 1, "gloves": 2}
    required_lines.sort(key=lambda ln: (order.get(ln.category.code, 9), ln.category.name))
    optional_lines.sort(key=lambda ln: ln.category.name)

    def _sum(lines):
        return sum((ln.price for ln in lines if ln.product and not ln.owned), Decimal("0"))

    required_total = _sum(required_lines)
    optional_total = _sum(optional_lines)
    cart_total = required_total + sum(
        (ln.price for ln in optional_lines if ln.in_cart), Decimal("0"))

    return Result(group=group, season=season_for(group.date), warnings=warnings,
                  required_lines=required_lines, optional_lines=optional_lines,
                  budget=participant.budget, required_total=required_total,
                  cart_total=cart_total, optional_total=optional_total)


def choose_product(need, age):
    """Порядок выбора (приложение А, п. А.1).

    Сначала исключаются неподходящие и отсутствующие в продаже товары, затем
    выбирается самая низкая цена с учётом подтверждённой скидки, при равенстве
    цен — меньший код товара.
    """
    qs = Product.objects.filter(category=need.category, in_stock=True).select_related("seller")
    f = need.filters
    if "height" in f:
        qs = qs.filter(height_min__lte=f["height"], height_max__gte=f["height"])
    if f.get("shock_absorbing"):
        qs = qs.filter(shock_absorbing=True)  # без амортизации и неизвестные исключаются
    if "shoe_size" in f:
        qs = qs.filter(shoe_size=f["shoe_size"])
    if f.get("non_slip"):
        qs = qs.filter(non_slip=True)
    if f.get("insole"):
        qs = qs.filter(insole=f["insole"])
    if f.get("light"):
        qs = qs.filter(light=True)
    if f.get("has_button"):
        qs = qs.filter(has_button=True)
    candidates = list(qs)
    if not candidates:
        return None
    return min(candidates, key=lambda p: (p.effective_price(age), p.code))
