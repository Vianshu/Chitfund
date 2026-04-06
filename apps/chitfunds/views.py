from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from apps.core.responses import success_response
from apps.core.permissions import (
    IsSuperAdmin, IsActiveMember, IsNotDebarred,
    IsSuperAdminOrApprovedMember, IsFundManagerOrSuperAdmin
)
from apps.chitfunds.models import ChitFund, ChitFundMembership
from apps.chitfunds.serializers import (
    ChitFundSerializer, ChitFundDetailSerializer, CreateChitFundSerializer,
    ChitFundMembershipSerializer
)
from apps.chitfunds.services import (
    create_chit_fund, join_fund, publish_fund,
    start_fund, cancel_fund, remove_member
)


class ChitFundListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    serializer_class = ChitFundSerializer
    queryset = ChitFund.objects.select_related('created_by').order_by('-created_at')
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status', 'is_active']
    search_fields = ['name']
    ordering_fields = ['created_at', 'chit_value', 'start_date']

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return success_response(data=serializer.data)


class ChitFundCreateView(generics.CreateAPIView):
    permission_classes = [IsSuperAdminOrApprovedMember]
    serializer_class = CreateChitFundSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fund = create_chit_fund(user=request.user, validated_data=serializer.validated_data)
        return success_response(
            data=ChitFundDetailSerializer(fund).data,
            message="Chit fund created successfully",
            status_code=201
        )


class ChitFundDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    serializer_class = ChitFundDetailSerializer
    queryset = ChitFund.objects.select_related('created_by').prefetch_related('memberships__user')

    def retrieve(self, request, *args, **kwargs):
        return success_response(data=self.get_serializer(self.get_object()).data)


class JoinFundView(APIView):
    permission_classes = [IsActiveMember]

    def post(self, request, pk):
        membership = join_fund(fund_id=pk, user=request.user)
        return success_response(
            data=ChitFundMembershipSerializer(membership).data,
            message="Successfully joined the chit fund",
            status_code=201
        )


class PublishFundView(APIView):
    permission_classes = [IsFundManagerOrSuperAdmin]

    def post(self, request, pk):
        fund = publish_fund(fund_id=pk, actor=request.user)
        return success_response(
            data=ChitFundSerializer(fund).data,
            message="Fund published successfully"
        )


class StartFundView(APIView):
    permission_classes = [IsFundManagerOrSuperAdmin]

    def post(self, request, pk):
        fund = start_fund(fund_id=pk, actor=request.user)
        return success_response(
            data=ChitFundSerializer(fund).data,
            message="Fund started successfully"
        )


class CancelFundView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        fund = cancel_fund(fund_id=pk, actor=request.user)
        return success_response(
            data=ChitFundSerializer(fund).data,
            message="Fund cancelled successfully"
        )


class RemoveMemberView(APIView):
    permission_classes = [IsFundManagerOrSuperAdmin]

    def delete(self, request, pk, uid):
        remove_member(fund_id=pk, member_user_id=uid, actor=request.user)
        return success_response(message="Member removed successfully")
