from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from core import views

urlpatterns = [
    path("", views.catalog, name="catalog"),
    path("groups/<int:pk>/", views.group_detail, name="group_detail"),
    path("groups/<int:pk>/enroll/", views.enroll_confirm, name="enroll_confirm"),
    path("my/", views.my_enrollments, name="my_enrollments"),
    path("enrollments/<int:pk>/", views.checklist, name="checklist"),
    path("enrollments/<int:pk>/cancel/", views.enrollment_cancel, name="enrollment_cancel"),
    path("enrollments/<int:pk>/buy/", views.buy_sbp, name="buy_sbp"),
    path("enrollments/<int:pk>/orders/", views.orders, name="orders"),
    path("enrollments/<int:pk>/share/", views.share_create, name="share_create"),
    path("enrollments/<int:pk>/share/revoke/", views.share_revoke, name="share_revoke"),
    path("share/<str:token>/", views.shared_cart, name="shared_cart"),
    path("test-seller/<int:order_id>/", views.test_seller_checkout, name="test_seller"),
    path("showcase/", views.showcase, name="showcase"),
    path("profile/", views.profile, name="profile"),
    path("register/", views.register, name="register"),
    path("staff/import/", views.catalog_import, name="catalog_import"),
    path("api/groups/", views.api_groups, name="api_groups"),
    path("api/enrollments/<int:pk>/list/", views.api_checklist, name="api_checklist"),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
