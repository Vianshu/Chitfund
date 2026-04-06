from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter

from apps.core.responses import success_response
from apps.core.permissions import IsNotDebarred, IsFundManagerOrSuperAdmin, IsActiveMember
from apps.rounds.models import Round
from apps.rounds.serializers import (
    RoundSerializer, RoundDetailSerializer,
    PlaceBidSerializer, BidSerializer
)
from apps.rounds.services import activate_round, open_bidding, place_bid

class RoundListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    serializer_class = RoundSerializer
    queryset = Round.objects.select_related('chit_fund', 'winner').order_by('round_number')
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['chit_fund', 'status']
    ordering_fields = ['round_number', 'created_at']

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
            
        serializer = self.get_serializer(queryset, many=True)
        return success_response(data=serializer.data)

class RoundDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    serializer_class = RoundDetailSerializer
    queryset = Round.objects.select_related('chit_fund', 'winner').prefetch_related('bids__bidder')

    def retrieve(self, request, *args, **kwargs):
        return success_response(data=self.get_serializer(self.get_object()).data)

class ActivateRoundView(APIView):
    permission_classes = [IsFundManagerOrSuperAdmin]

    def post(self, request, pk):
        rnd = activate_round(round_id=pk, actor=request.user)
        return success_response(
            data=RoundSerializer(rnd).data,
            message="Round activated"
        )

class OpenBiddingView(APIView):
    permission_classes = [IsFundManagerOrSuperAdmin]

    def post(self, request, pk):
        rnd = open_bidding(round_id=pk, actor=request.user)
        return success_response(
            data=RoundSerializer(rnd).data,
            message="Bidding opened"
        )

class PlaceBidView(APIView):
    permission_classes = [IsActiveMember]

    def post(self, request, pk):
        serializer = PlaceBidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bid = place_bid(round_id=pk, user=request.user, validated_data=serializer.validated_data)
        return success_response(
            data=BidSerializer(bid).data,
            message="Bid placed successfully",
            status_code=201
        )


class CloseBiddingView(APIView):
    permission_classes = [IsFundManagerOrSuperAdmin]

    def post(self, request, pk):
        from apps.rounds.services import close_bidding
        rnd = close_bidding(round_id=pk)
        return success_response(
            data=RoundSerializer(rnd).data,
            message="Bidding closed successfully"
        )
