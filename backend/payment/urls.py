from django.urls import path

from payment import views

urlpatterns = [
    path('price/', views.PriceView.as_view(), name='payment-price'),
    path('create/', views.CreatePaymentView.as_view(), name='payment-create'),
    path('verify/<int:pk>/', views.VerifyPaymentView.as_view(), name='payment-verify'),
    path('mode-change/<int:event_id>/', views.ModeChangeView.as_view(), name='mode-change'),
    path('mode-change/<int:event_id>/quote/', views.ModeChangeQuoteView.as_view(), name='mode-change-quote'),
    path('verify/mode-change/<int:pk>/', views.VerifyModeChangeView.as_view(), name='mode-change-verify'),
]
