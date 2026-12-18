from decimal import Decimal

from django import template

register = template.Library()


@register.filter
def rub(value):
    if value is None or value == "":
        return ""
    value = Decimal(value)
    if value == value.to_integral_value():
        text = f"{int(value):,}"
    else:
        text = f"{value:,.2f}".replace(".", "#")
    return text.replace(",", " ").replace("#", ",")
