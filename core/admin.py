"""Рабочее место сотрудника: расписание, каталог и правила подбора (ТЗ, п. 3.2)."""
from django.contrib import admin

from core.models import (Category, Enrollment, Group, GroupItem, Order, Participant, Product,
                         Restriction, Rule, Seller)


class GroupItemInline(admin.TabularInline):
    model = GroupItem
    extra = 1


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ["title", "district", "weekday", "date", "time", "cost", "seats_free", "seats_total"]
    list_filter = ["district", "weekday", "venue"]
    search_fields = ["title", "activity"]
    inlines = [GroupItemInline]


@admin.register(Rule)
class RuleAdmin(admin.ModelAdmin):
    list_display = ["order", "condition", "action", "explanation", "active"]
    list_editable = ["active"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "category", "seller", "price", "in_stock", "updated_at"]
    list_filter = ["category", "seller", "in_stock"]
    search_fields = ["name", "code"]


@admin.register(Seller)
class SellerAdmin(admin.ModelAdmin):
    list_display = ["name", "sbp_supported", "available", "last_sync"]


@admin.register(Participant)
class ParticipantAdmin(admin.ModelAdmin):
    """Ограничения участника сотрудник не изменяет — это делает только владелец профиля."""
    list_display = ["participant_id", "user", "age"]
    readonly_fields = ["restrictions", "height_cm", "shoe_size", "budget"]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["participant", "group", "status", "created_at"]
    list_filter = ["status", "group"]


admin.site.register(Category)
admin.site.register(Restriction)
admin.site.register(Order)
admin.site.site_header = "Серебряный Маршрут — сотрудник центра"
