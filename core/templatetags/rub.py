from decimal import Decimal

from django import template

register = template.Library()


@register.filter
def rub(value):
    """Сумма в рублях: 3600 → «3 600», 630.5 → «630,50»."""
    if value is None or value == "":
        return ""
    value = Decimal(value)
    if value == value.to_integral_value():
        text = f"{int(value):,}"
    else:
        text = f"{value:,.2f}".replace(".", "#")
    return text.replace(",", " ").replace("#", ",")
