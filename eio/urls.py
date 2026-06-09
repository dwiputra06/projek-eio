from django.contrib import admin
from django.urls import path, include

from django.conf import settings
from django.conf.urls.static import static

from authentication.views import (
    login_view,
    register_view,
    logout_view
)

urlpatterns = [

    path(
        'admin/',
        admin.site.urls
    ),

    path(
        '',
        login_view,
        name='login'
    ),

    path(
        'register/',
        register_view,
        name='register'
    ),

    path(
        'logout/',
        logout_view,
        name='logout'
    ),

    path(
        'dashboard/',
        include('dashboard.urls')
    ),

]

urlpatterns += static(
    settings.MEDIA_URL,
    document_root=settings.MEDIA_ROOT
)