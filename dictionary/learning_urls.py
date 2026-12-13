from django.urls import path

from . import learning


urlpatterns = [
    path('', learning.learn_home, name='learn_home'),
    path('elementary/', learning.elementary_course, name='elementary_course'),
    path('elementary/review/', learning.elementary_review, name='elementary_review'),
    path('elementary/progress/', learning.elementary_progress, name='elementary_progress'),
    path('elementary/sets/<slug:set_id>/review/', learning.elementary_set_review, name='elementary_set_review'),
    path('elementary/lessons/<slug:lesson_id>/', learning.elementary_lesson, name='elementary_lesson'),
    path('elementary/lessons/<slug:lesson_id>/scramble/', learning.elementary_lesson_scramble, name='elementary_lesson_scramble'),
    path('<slug:course_id>/', learning.course_page, name='learn_course'),
    path('<slug:course_id>/review/', learning.course_review, name='learn_review'),
    path('<slug:course_id>/progress/', learning.course_progress, name='learn_progress'),
    path('<slug:course_id>/sets/<slug:set_id>/review/', learning.course_set_review, name='learn_set_review'),
    path('<slug:course_id>/lessons/<slug:lesson_id>/', learning.course_lesson, name='learn_lesson'),
    path('<slug:course_id>/lessons/<slug:lesson_id>/scramble/', learning.course_lesson_scramble, name='learn_lesson_scramble'),
]
