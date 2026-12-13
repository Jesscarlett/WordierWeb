"""wordierweb URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/2.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from dictionary.bookshop import bookshop, leo_ivy_bookshop, original_bookshop

urlpatterns = [
    path('admin/', admin.site.urls),
    path('learn/', include('dictionary.learning_urls')),
    path('', include('dictionary.urls')),
    path('dictionary/', include('dictionary.urls')),
    path('reading/', include('reading.urls')),
    path('', include('gai.urls')),
    path('bookshop/leo-ivy/', leo_ivy_bookshop, name='bookshop_leo_ivy'),
    path('bookshop/originals/', original_bookshop, name='bookshop_originals'),
    path('bookshop/', bookshop, name='bookshop'),

] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
