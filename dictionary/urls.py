from django.urls import path
from django.views.generic import TemplateView
from . import views
from .views import get_next_word
from dictionary.sitemaps import StaticViewSitemap
from django.contrib.sitemaps.views import sitemap

sitemaps = {
    'static': StaticViewSitemap
}

urlpatterns = [
    path('', views.home, name='home'),
    path('vocabulary', TemplateView.as_view(template_name='vocabulary.html'), name='vocabulary'),
    path('dictionary', views.dict_view, name='dict_view'),
    path('pswords', views.junior_senior_words, name='pswords'),
    path('seniorwords', views.senior_words, name='seniorwords'),
    path('jokes_quotes', views.jokes_quotes, name='jokes_quotes'),
    path('quotes', views.quotes, name='quotes'),
    path('conversations', views.conversations, name='conversations'),
    path('choice_helper', views.choice_helper, name='choice_helper'),
    path('thesaurus', views.thesaurus, name='thesaurus'),
    path('fill_sentence', views.fill_sentence, name='fill_sentence'),
    path('paragraph', views.paragraph, name='paragraph'),
    path('hangman_junior', views.hangman_junior, name='hangman_junior'),
    path('about', views.about, name='about'),
    path('privacy', views.privacy, name='privacy'),
    path('aboutai', views.aboutai, name='aboutai'),
    path('fivehundredwords', views.fivehundredwords, name='fivehundredwords'),
    path('fivehundredgame', views.fivehundredgame, name='fivehundredgame'),
    path('sixhundredwords', views.sixhundredwords, name='sixhundredwords'),
    path('sixhundredgame', views.sixhundredgame, name='sixhundredgame'),
    path('sevenhundredwords', views.sevenhundredwords, name='sevenhundredwords'),
    path('sevenhundredgame', views.sevenhundredgame, name='sevenhundredgame'),
    path('onethousandadj', views.onethousandadj, name='onethousandadj'),
    path('match', views.match, name='match'),
    path('get_next_word/', get_next_word, name='get_next_word'),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}),
    path('chat', views.chat, name='chat'),
    path('hchat', views.hchat, name='hchat'),
    path('alpha', views.alpha, name='alpha'),
    path('firstwords', views.firstwords, name='firstwords'),
    path('primary500', views.primary500, name='primary500'),
    path('high600', views.high600, name='high600'),
    path("imposter", views.imposter, name="imposter"),
    path("word_spy", views.word_spy, name="word_spy"),
    path("word_chain_battle", views.word_chain_battle, name="word_chain_battle"),
    path("forbidden_word", views.forbidden_word, name="forbidden_word"),
    path("boothkin_privacy", views.boothkin_privacy, name="boothkin_privacy"),
    path("boothkin/", views.boothkin, name="boothkin"),
    path("riddlejam/", views.riddlejam, name="riddlejam"),
    path("riddlejam_privacy", views.riddlejam_privacy, name="riddlejam_privacy"),
    path("pictkin_privacy", views.pictkin_privacy, name="pictkin_privacy"),
    path("pictkin/", views.pictkin, name="pictkin"),

]

