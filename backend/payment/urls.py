from django.urls import path

from payment import views

urlpatterns = [
    path('price/', views.PriceView.as_view(), name='payment-price'),
    path('create/', views.CreatePaymentView.as_view(), name='payment-create'),
    path('verify/<int:pk>/', views.VerifyPaymentView.as_view(), name='payment-verify'),
    path('price/group/', views.GroupPriceView.as_view(), name='group-payment-price'),
    path('create/group/', views.CreateGroupPaymentView.as_view(), name='group-payment-create'),
    path('verify/group/<int:pk>/', views.VerifyGroupPaymentView.as_view(), name='group-payment-verify'),
    path('mode-change/<int:event_id>/', views.ModeChangeView.as_view(), name='mode-change'),
    path('mode-change/<int:event_id>/quote/', views.ModeChangeQuoteView.as_view(), name='mode-change-quote'),
    path('verify/mode-change/<int:pk>/', views.VerifyModeChangeView.as_view(), name='mode-change-verify'),
]
