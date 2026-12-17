from django.urls import path

from participant import views

urlpatterns = [
    path('sign-in/', views.SignInView.as_view(), name='sign-in'),
    path('sign-in/refresh/', views.SignInRefreshView.as_view(), name='sign-in-refresh'),
    path('sign-out/', views.SignOutView.as_view(), name='sign-out'),
    path('sign-up/', views.SignUpView.as_view(), name='sign-up'),
    path('password-reset/', views.PasswordResetView.as_view(), name='password-reset'),
    path('password-change/', views.PasswordChangeView.as_view(), name='password-change'),
    path('profile/', views.ProfileView.as_view(), name='profile'),
    path('plan/<int:event_id>/', views.PlanListView.as_view(), name='plans'),
    path('workshop/<int:event_id>/', views.WorkshopPlanListView.as_view(), name='workshop-plans'),
    path('mode/<int:event_id>/', views.ModeOfAttendancePlanListView.as_view(), name='mode-plans'),
    path('participation/<int:event_id>/', views.ParticipationListView.as_view(), name='participations'),
    path('id-card/<int:event_id>/', views.IDCardView.as_view(), name='id-card'),
    path('addon/<int:event_id>/', views.AddonHoldingListView.as_view(), name='addon-holdings'),
    path('attachment/', views.AttachmentListView.as_view(), name='all-attachments'),
    path('attachment/<int:event_id>/', views.AttachmentListView.as_view(), name='attachments'),
    path('cv/<int:event_id>/', views.CVView.as_view(), name='cv'),
    path('referral/<int:event_id>/', views.ReferralView.as_view(), name='referral'),
    path('file/<path:file_id>/', views.FileView.as_view(), name='file'),
]
