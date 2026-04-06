from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter

from apps.core.responses import success_response
from apps.core.permissions import IsNotDebarred, IsFundManagerOrSuperAdmin
from apps.payments.models import Payment
from apps.payments.serializers import PaymentSerializer, MarkPaidSerializer
from apps.payments.services import mark_payment_paid

class PaymentListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    serializer_class = PaymentSerializer
    queryset = Payment.objects.select_related('round', 'chit_fund', 'member').order_by('-created_at')
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['chit_fund', 'member', 'status', 'payment_type']
    ordering_fields = ['due_date', 'created_at', 'amount']

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
            
        serializer = self.get_serializer(queryset, many=True)
        return success_response(data=serializer.data)


class PaymentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    serializer_class = PaymentSerializer
    queryset = Payment.objects.select_related('round', 'chit_fund', 'member')

    def retrieve(self, request, *args, **kwargs):
        return success_response(data=self.get_serializer(self.get_object()).data)


class MarkPaymentPaidView(APIView):
    permission_classes = [IsFundManagerOrSuperAdmin]

    def patch(self, request, pk):
        serializer = MarkPaidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = mark_payment_paid(
            payment_id=pk,
            actor=request.user,
            paid_at=serializer.validated_data.get('paid_at')
        )
        return success_response(
            data=PaymentSerializer(payment).data,
            message="Payment marked as paid"
        )
