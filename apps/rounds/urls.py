from django.urls import path
from apps.rounds import views

urlpatterns = [
    path('', views.RoundListView.as_view(), name='round_list'),
    path('<uuid:pk>/', views.RoundDetailView.as_view(), name='round_detail'),
    path('<uuid:pk>/activate/', views.ActivateRoundView.as_view(), name='round_activate'),
    path('<uuid:pk>/open-bidding/', views.OpenBiddingView.as_view(), name='round_open_bidding'),
    path('<uuid:pk>/bid/', views.PlaceBidView.as_view(), name='round_place_bid'),
    path('<uuid:pk>/close-bidding/', views.CloseBiddingView.as_view(), name='round_close_bidding'),
]
