from django.contrib.auth.decorators import login_required
from django.urls import path

from . import views
from .controllers import AuthController

authController = AuthController()

urlpatterns = [
    path('', views.home, name='home'),
    path('courses/<slug:courseSlug>/', views.course_page, name='course-page'),
    path('login/', views.login, name='login'),
    path('register/', views.register, name='register'),
    path('account/', views.account, name='account'),
    path('edit-account/', views.edit_account, name='edit-account'),
    path('api/account/register/', authController.register, name='api-register'),
    path('api/account/login/', authController.login, name='api-login'),
    path('api/account/logout/', authController.logout, name='api-logout'),
    path('api/account/edit/', login_required(authController.editAccount), name='api-edit-account'),
    path('api/account/delete/', login_required(authController.deleteAccount), name='api-delete-account'),
]
