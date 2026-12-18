from django.urls import path
from . import views

app_name = 'gallery'

urlpatterns = [
    path('', views.ArtworkListView.as_view(), name='list'),
    path('collections/', views.CollectionListView.as_view(), name='collections'),
    path('collections/<slug:slug>/', views.CollectionDetailView.as_view(), name='collection_detail'),
    path('favorites/', views.FavoritesView.as_view(), name='favorites'),
    path('exhibition/', views.VirtualExhibitionView.as_view(), name='exhibition'),
    path('upcoming-projects/', views.ExhibitionListView.as_view(), name='upcoming_projects'),
    path('exhibitions/', views.ExhibitionListView.as_view(), name='exhibitions'),
    path('exhibitions/<slug:slug>/', views.ExhibitionDetailView.as_view(), name='exhibition_detail'),
    path('api/favorite/toggle/', views.toggle_favorite, name='toggle-favorite'),
    path('api/', views.ArtworkListAPIView.as_view(), name='api-list'),
    path('api/categories/', views.CategoryListAPIView.as_view(), name='api-categories'),
    path('api/<slug:slug>/', views.ArtworkDetailAPIView.as_view(), name='api-detail'),
    path('<slug:slug>/', views.ArtworkDetailView.as_view(), name='detail'),
]
