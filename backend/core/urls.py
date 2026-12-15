from django.urls import path

from core import views

urlpatterns = [
    path('event/', views.EventListView.as_view(), name='events'),
    path('speaker/<int:pk>/', views.SpeakerDetailView.as_view(), name='speaker'),
    path('seminar/<int:event_id>/', views.SeminarListView.as_view(), name='seminars'),
    path('lab-talk/<int:event_id>/', views.LabTalkListView.as_view(), name='lab-talks'),
    path('round-table/<int:event_id>/', views.RoundTableListView.as_view(), name='round-tables'),
    path('poster-session/image/', views.PosterSessionImageView.as_view(), name='poster-session-image'),
    path(
        'poster-session/image/create/',
        views.PosterSessionImageCreateView.as_view(),
        name='poster-session-image-create',
    ),
    path(
        'poster-session/<int:event_id>/image/',
        views.PosterSessionImageView.as_view(),
        name='edition-poster-session-image',
    ),
    path(
        'poster-session/<int:event_id>/image/create/',
        views.PosterSessionImageCreateView.as_view(),
        name='edition-poster-session-image-create',
    ),
    path('poster-session/<int:event_id>/', views.PosterSessionListView.as_view(), name='poster-sessions'),
    path('poster-session/<int:event_id>/posters/', views.AcceptedPosterListView.as_view(), name='accepted-posters'),
    path('poster-session/<int:event_id>/ballot/', views.PosterBallotView.as_view(), name='poster-ballot'),
    path('poster-session/<int:event_id>/ranking/', views.PosterRankingView.as_view(), name='poster-ranking'),
    path('lab-lounge/<int:event_id>/brochure/', views.LabLoungeBrochureView.as_view(), name='lab-lounge-brochure'),
    path(
        'lab-lounge/<int:event_id>/brochure/create/',
        views.LabLoungeBrochureCreateView.as_view(),
        name='lab-lounge-brochure-create',
    ),
]
