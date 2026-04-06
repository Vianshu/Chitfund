from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from apps.core.responses import success_response
from apps.core.permissions import IsNotDebarred, IsSuperAdmin
from apps.analytics.services import (
    get_fund_dashboard, get_member_summary,
    get_admin_overview, get_monthly_trend
)
from apps.analytics.serializers import (
    FundDashboardSerializer, MemberSummarySerializer,
    MonthlyTrendSerializer
)

class FundDashboardView(APIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    
    def get(self, request, fund_id):
        data = get_fund_dashboard(fund_id)
        serializer = FundDashboardSerializer(data)
        return success_response(data=serializer.data)


class MemberSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    
    def get(self, request, fund_id, user_id):
        data = get_member_summary(fund_id, user_id)
        serializer = MemberSummarySerializer(data)
        return success_response(data=serializer.data)


class AdminOverviewView(APIView):
    permission_classes = [IsSuperAdmin]
    
    def get(self, request):
        data = get_admin_overview()
        return success_response(data=data)


class MonthlyTrendView(APIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    
    def get(self, request, fund_id):
        trend = get_monthly_trend(fund_id)
        serializer = MonthlyTrendSerializer(trend, many=True)
        return success_response(data=serializer.data)
