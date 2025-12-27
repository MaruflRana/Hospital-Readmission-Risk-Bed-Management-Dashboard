from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("bed-board/", views.bed_board, name="bed_board"),
    path("admit/<int:bed_id>/", views.admit, name="admit"),
    path("discharge/", views.discharge_list, name="discharge_list"),
    path("discharge/<int:admission_id>/", views.discharge_do, name="discharge_do"),
    path("dashboard/", views.management_dashboard, name="management_dashboard"),
]
