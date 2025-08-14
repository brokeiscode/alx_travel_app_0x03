from django.urls import path, include
from .views import ListingViewSet, BookingViewSet, ReviewViewSet, create_payment, verify_payment
from rest_framework import routers

router = routers.DefaultRouter()
router.register(r'listings', ListingViewSet, basename='listing')
router.register(r'bookings', BookingViewSet, basename='booking')
router.register(r'reviews', ReviewViewSet, basename='review')


urlpatterns = [
    path(r'', include(router.urls)),
    path('api-auth/', include('rest_framework.urls')), # For browsable API login/logout
    path('payments/initiate/', create_payment, name='create_payment'),
    path('payments/verify/', verify_payment, name='verify_payment'),
]
