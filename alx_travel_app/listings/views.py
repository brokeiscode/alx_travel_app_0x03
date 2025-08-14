import requests
import json
from django.conf import settings
from rest_framework import viewsets, filters, status
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from .serializers import ListingSerializer, BookingSerializer, ReviewSerializer
from .models import Listing, Booking, Review, Payment, PaymentStatus
from rest_framework.decorators import api_view


class ListingViewSet(viewsets.ModelViewSet):
    queryset = Listing.objects.all()
    serializer_class = ListingSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

class BookingViewSet(viewsets.ModelViewSet):
    queryset = Booking.objects.all()
    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.all()
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


@api_view(['POST'])
def create_payment(request):
    chapa_url = settings.CHAPA_URL
    chapa_secret_key = settings.CHAPA_SECRET_KEY
    chapa_currency = settings.CHAPA_CURRENCY
    chapa_callback_url = settings.CHAPA_CALLBACK_URL
    chapa_return_url = settings.CHAPA_RETURN_URL

    booking_id = request.data.get('booking_id')
    try:
        booking = Booking.objects.get(id=booking_id)
    except Booking.DoesNotExist:
        return Response({"error": "Booking not found"}, status=status.HTTP_404_NOT_FOUND)

    payment = Payment.objects.filter(booking=booking).exists()

    if payment:
        return Response({"message": "Booking payment already initialized"}, status=status.HTTP_400_BAD_REQUEST)

    # create transaction id
    transaction_id = f"payment-{booking.id}-{booking.total_price}"

    payload = {
        "amount": str(booking.total_price),
        "currency": chapa_currency,
        "email": booking.guest.email,
        "first_name": booking.guest.first_name,
        "last_name": booking.guest.last_name,
        "tx_ref": transaction_id,
        "callback_url": chapa_callback_url,
        "return_url": chapa_return_url,
        "customization": {
            "title": "Travel Payment",
            "description": f"Payment for booking number - {booking.id}"
        }
    }
    headers = {
        'Authorization': f"Bearer {chapa_secret_key}",
        'Content-Type': 'application/json'
    }

    response = requests.post(chapa_url, json=payload, headers=headers)

    if response.status_code == 200:
        data = response.json()
        if data.get("status") == "success":
            # create payment object
            payment = Payment.objects.create(
                booking=booking,
                amount=booking.total_price,
                currency=chapa_currency,
                transaction_id=transaction_id,
            )

            return Response({
                "checkout_url": data["data"]["checkout_url"],
                "tx_ref": transaction_id,
                "message": "Payment initialization complete"
            }, status=status.HTTP_200_OK)
        else:
            return Response({"error": data.get("message")}, status=status.HTTP_400_BAD_REQUEST)
    else:
        data = response.json()
        return Response({"error": data.get("message")}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def verify_payment(request):
    chapa_secret_key = settings.CHAPA_SECRET_KEY

    tx_ref = request.query_params.get("tx_ref")
    if not tx_ref:
        return Response({"error": "tx_ref is required"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        payment = Payment.objects.get(transaction_id=tx_ref)
    except Payment.DoesNotExist:
        return Response({"error": "Payment not found"}, status=status.HTTP_404_NOT_FOUND)

    url = f"https://api.chapa.co/v1/transaction/verify/{tx_ref}"
    payload = ''
    headers = {
        'Authorization': f"Bearer {chapa_secret_key}"
    }
    response = requests.get(url, headers=headers, data=payload)
    if response.status_code == 200:
        data = response.json()
        if data.get("status") == "success" and data["data"]["status"] == "success":
            payment.status = PaymentStatus.COMPLETED
            payment.save()
            return Response({"message": "Payment successful"})
        else:
            payment.status = PaymentStatus.FAILED
            payment.save()
            return Response({"message": "Payment failed"})
    else:
        data = response.json()
        return Response({"error": data.get("message")}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
