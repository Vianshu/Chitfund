import sys
import argparse
import requests

CREDS = {
    'admin': ('admin@test.com', 'Admin@1234'),
    'manager1': ('manager@test.com', 'Manager@1234'),
    'manager2': ('manager2@test.com', 'Manager@1234'),
    'member1': ('member1@test.com', 'Member@1234'),
    'member2': ('member2@test.com', 'Member@1234'),
    'member3': ('member3@test.com', 'Member@1234'),
}

pass_count = 0
fail_count = 0

def check(label, condition, detail=""):
    global pass_count, fail_count
    if condition:
        print(f"  [PASS] {label}")
        pass_count += 1
    else:
        print(f"  [FAIL] {label} ({detail})")
        fail_count += 1

def section(title):
    print(f"\n{'='*50}\n{title}\n{'='*50}")


def extract_list(resp):
    """Extract a list of results from any API response format.

    Handles:
      - Paginated: {"data": {"count": N, "results": [...]}}
      - success_response: {"data": [...]}
      - Raw DRF list: [...]
    """
    if resp.status_code != 200:
        return []
    body = resp.json()
    # Raw list
    if isinstance(body, list):
        return body
    data = body.get('data', body)
    # Paginated dict with 'results' key
    if isinstance(data, dict) and 'results' in data:
        return data['results']
    # Plain list under 'data'
    if isinstance(data, list):
        return data
    return []


class Client:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip('/')
        self.token = None
        self.refresh_token = None

    def set_token(self, token):
        self.token = token

    def clear_token(self):
        self.token = None
        self.refresh_token = None

    def login(self, role):
        email, password = CREDS[role]
        # Auth URLs live under /api/v1/auth/auth/ (accounts urls.py mounts auth/ paths under api/v1/auth/)
        resp = self.post('/api/v1/auth/auth/login/', {'email': email, 'password': password})
        if resp.status_code == 200:
            body = resp.json()
            # SimpleJWT returns tokens at top level: {"access": "...", "refresh": "..."}
            self.token = body.get('access')
            self.refresh_token = body.get('refresh')
            # Also check if wrapped in 'data' key
            if not self.token and 'data' in body:
                self.token = body['data'].get('access')
                self.refresh_token = body['data'].get('refresh')
        return resp

    def get_headers(self):
        if self.token:
            return {'Authorization': f'Bearer {self.token}'}
        return {}

    def get(self, path, params=None):
        return requests.get(f"{self.base_url}{path}", params=params, headers=self.get_headers())

    def post(self, path, data=None):
        return requests.post(f"{self.base_url}{path}", json=data, headers=self.get_headers())

    def patch(self, path, data=None):
        return requests.patch(f"{self.base_url}{path}", json=data, headers=self.get_headers())

    def delete(self, path):
        return requests.delete(f"{self.base_url}{path}", headers=self.get_headers())


def test_health(c):
    section("Health & Docs Tests")
    resp = c.get('/api/docs/')
    check("GET /api/docs/ returns 200", resp.status_code == 200, resp.status_code)
    
    resp = c.get('/api/schema/')
    check("GET /api/schema/ returns 200", resp.status_code == 200, resp.status_code)

def test_auth(c):
    section("Auth Tests")
    c.clear_token()
    
    resp = c.login('admin')
    check("Admin login success (200)", resp.status_code == 200, resp.status_code)
    check("Has access + refresh tokens", c.token is not None, "Missing tokens")
    
    c.clear_token()
    resp = c.post('/api/v1/auth/auth/login/', {'email': 'admin@test.com', 'password': 'wrong'})
    check("Wrong password returns 401", resp.status_code == 401, resp.status_code)
    
    resp = c.post('/api/v1/auth/auth/login/', {'email': 'ghost@test.com', 'password': 'Pass@123'})
    check("Nonexistent email returns 401", resp.status_code == 401, resp.status_code)
    
    c.login('member1')
    resp = c.get('/api/v1/auth/auth/me/')
    check("GET /me/ with token returns 200", resp.status_code == 200, resp.status_code)
    data_me = resp.json().get('data', {}) if resp.status_code == 200 else {}
    check("Email matches member1", data_me.get('email') == CREDS['member1'][0], data_me.get('email'))
    
    c.clear_token()
    resp = c.get('/api/v1/auth/auth/me/')
    check("GET /me/ without token returns 401", resp.status_code == 401, resp.status_code)
    
    c.login('member1')
    refresh = c.refresh_token
    resp = c.post('/api/v1/auth/auth/refresh/', {'refresh': refresh})
    check("Token refresh returns 200", resp.status_code == 200, resp.status_code)
    
    resp = c.post('/api/v1/auth/auth/logout/', {'refresh': refresh})
    check("Logout succeeds", resp.status_code in [200, 204, 205], resp.status_code)
    
    resp = c.post('/api/v1/auth/auth/refresh/', {'refresh': refresh})
    check("Blacklisted refresh returns 401", resp.status_code == 401, resp.status_code)

def test_user_management(c):
    section("User Management Tests")
    
    c.login('admin')
    resp = c.get('/api/v1/auth/users/')
    check("Admin GET /api/v1/auth/users/ returns 200", resp.status_code == 200, resp.status_code)
    
    c.login('member1')
    resp = c.get('/api/v1/auth/users/')
    check("Member1 GET /api/v1/auth/users/ returns 403", resp.status_code == 403, resp.status_code)

def test_fund_lifecycle(c):
    section("Fund Lifecycle Tests")
    
    # monthly_installment = chit_value / number_of_members = 120000 / 3 = 40000
    c.login('manager1')
    resp = c.post('/api/v1/chitfunds/create/', {
        'name': 'Smoke Test Fund',
        'chit_value': 120000,
        'duration_months': 3,
        'number_of_members': 3,
        'manager_commission_percent': 5.00,
        'monthly_installment': 40000.00
    })
    check("Manager creates fund (201)", resp.status_code == 201, f"{resp.status_code}: {resp.text[:200]}")
    fund_data = resp.json().get('data', {}) if resp.status_code == 201 else {}
    fund_id = fund_data.get('id')
    check("Fund status is draft", fund_data.get('status') == 'draft', fund_data.get('status'))
    
    c.login('member1')
    resp = c.post('/api/v1/chitfunds/create/', {
        'name': 'Hacker Fund', 'chit_value': 120000, 'duration_months': 3,
        'number_of_members': 3, 'monthly_installment': 40000.00
    })
    check("Member1 creates fund returns 403", resp.status_code == 403, resp.status_code)
    
    c.login('manager1')
    resp = c.post(f"/api/v1/chitfunds/{fund_id}/publish/")
    check("Manager1 publishes fund (200)", resp.status_code == 200, resp.status_code)
    
    c.login('member1')
    resp = c.post(f"/api/v1/chitfunds/{fund_id}/join/")
    check("Member1 joins (201)", resp.status_code == 201, resp.status_code)
    
    c.login('member2')
    resp = c.post(f"/api/v1/chitfunds/{fund_id}/join/")
    check("Member2 joins (201)", resp.status_code == 201, resp.status_code)
    
    c.login('member3')
    resp = c.post(f"/api/v1/chitfunds/{fund_id}/join/")
    check("Member3 joins (201)", resp.status_code == 201, resp.status_code)
    
    c.login('member1')
    resp = c.post(f"/api/v1/chitfunds/{fund_id}/join/")
    check("Member1 joins again returns 400", resp.status_code == 400, resp.status_code)
    
    c.login('manager1')
    resp = c.post(f"/api/v1/chitfunds/{fund_id}/start/")
    check("Manager1 starts fund (200)", resp.status_code == 200, resp.status_code)
    
    resp = c.get(f"/api/v1/chitfunds/{fund_id}/")
    fund_status = resp.json().get('data', {}).get('status') if resp.status_code == 200 else None
    check("Fund status is active", fund_status == 'active', fund_status)
    
    resp = c.post(f"/api/v1/chitfunds/{fund_id}/cancel/")
    check("Manager1 cancels active fund returns 403", resp.status_code == 403, resp.status_code)
    
    return fund_id

def test_round_and_bidding(c, fund_id):
    section("Round & Bidding Tests")
    
    c.login('manager1')
    resp = c.get(f"/api/v1/rounds/?chit_fund={fund_id}")
    check("GET rounds returns 200", resp.status_code == 200, resp.status_code)
    rounds = extract_list(resp)
    check("Has rounds", len(rounds) > 0, f"Got {len(rounds)} rounds")
    
    round_id = None
    if rounds:
        r = rounds[0]
        round_id = r.get('id')
        check("Round 1 status is pending", r.get('status') == 'pending', r.get('status'))
        check("Round number is 1", r.get('round_number') == 1, r.get('round_number'))
    
    resp = c.post(f"/api/v1/rounds/{round_id}/activate/")
    check("Manager1 activates round (200)", resp.status_code == 200, resp.status_code)
    
    c.login('member1')
    resp = c.post(f"/api/v1/rounds/{round_id}/activate/")
    check("Member1 activates returns 403", resp.status_code == 403, resp.status_code)
    
    c.login('manager1')
    resp = c.post(f"/api/v1/rounds/{round_id}/open-bidding/")
    check("Manager1 opens-bidding (200)", resp.status_code == 200, resp.status_code)
    r_data = resp.json().get('data', {}) if resp.status_code == 200 else {}
    check("timer_expires_at not null", r_data.get('timer_expires_at') is not None, "Is None")
    
    c.login('member1')
    resp = c.post(f"/api/v1/rounds/{round_id}/bid/", {'amount': 48000})
    check("Member1 bids 48000 (201)", resp.status_code == 201, resp.status_code)
    
    c.login('member2')
    resp = c.post(f"/api/v1/rounds/{round_id}/bid/", {'amount': 42000})
    check("Member2 bids 42000 (201)", resp.status_code == 201, resp.status_code)
    
    c.login('member3')
    resp = c.post(f"/api/v1/rounds/{round_id}/bid/", {'amount': 55000})
    check("Member3 bids 55000 (201)", resp.status_code == 201, resp.status_code)
    
    c.login('member1')
    resp = c.post(f"/api/v1/rounds/{round_id}/bid/", {'amount': 40000})
    check("Member1 bids again returns 400", resp.status_code == 400, resp.status_code)
    
    resp = c.post(f"/api/v1/rounds/{round_id}/bid/", {'amount': 999999})
    check("Member1 bids 999999 returns 400", resp.status_code == 400, resp.status_code)
    
    resp = c.post(f"/api/v1/rounds/{round_id}/bid/", {'amount': 0})
    check("Member1 bids 0 returns 400", resp.status_code == 400, resp.status_code)
    
    return round_id

def test_payments(c, fund_id, round_id):
    section("Payments Tests")
    
    # Close bidding first so payments get created
    c.login('manager1')
    resp = c.post(f"/api/v1/rounds/{round_id}/close-bidding/")
    check("Manager1 closes bidding (200)", resp.status_code == 200, f"{resp.status_code}: {resp.text[:200]}")
    
    c.login('manager1')
    
    resp = c.get(f"/api/v1/payments/?chit_fund={fund_id}")
    check("GET payments returns 200", resp.status_code == 200, resp.status_code)
    payments = extract_list(resp)
    
    if payments:
        pending = [p for p in payments if p.get('status') == 'pending']
        if pending:
            p_id = pending[0]['id']
            resp = c.patch(f"/api/v1/payments/{p_id}/mark-paid/")
            check("Mark payment paid as manager1 (200)", resp.status_code == 200, resp.status_code)
            
            c.login('member1')
            resp = c.patch(f"/api/v1/payments/{p_id}/mark-paid/")
            check("Member1 mark-paid returns 403", resp.status_code == 403, resp.status_code)
            
            c.login('manager1')
            resp = c.patch(f"/api/v1/payments/{p_id}/mark-paid/")
            check("Mark already-paid again returns 400", resp.status_code == 400, resp.status_code)
        else:
            print("  [FAIL] No pending payments found to test mark-paid")
            global fail_count; fail_count += 3
    else:
        print("  [FAIL] No payments found (round might not be closed yet)")
        fail_count += 3

def test_analytics(c, fund_id):
    section("Analytics Tests")
    
    c.login('manager1')
    resp = c.get(f"/api/v1/analytics/funds/{fund_id}/dashboard/")
    check("Fund dashboard returns 200", resp.status_code == 200, resp.status_code)
    data = resp.json().get('data', {}) if resp.status_code == 200 else {}
    check("Has payment_stats", 'payment_stats' in data, "")
    check("Has round_stats", 'round_stats' in data, "")
    check("member_count is 3", data.get('member_count') == 3, data.get('member_count'))
    
    resp = c.get(f"/api/v1/analytics/funds/{fund_id}/trends/monthly/")
    check("Monthly trend returns 200", resp.status_code == 200, resp.status_code)
    check("Monthly trend is list", isinstance(resp.json().get('data'), list), type(resp.json().get('data')))
    
    c.login('admin')
    resp = c.get('/api/v1/analytics/admin/overview/')
    check("Admin overview returns 200", resp.status_code == 200, resp.status_code)
    data_adm = resp.json().get('data', {}) if resp.status_code == 200 else {}
    check("Has fund_stats", 'fund_stats' in data_adm, "")
    check("Has user_stats", 'user_stats' in data_adm, "")
    check("Has payment_stats", 'payment_stats' in data_adm, "")
    
    c.login('member1')
    resp = c.get('/api/v1/analytics/admin/overview/')
    check("Member1 admin overview returns 403", resp.status_code == 403, resp.status_code)
    
    c.login('manager1')
    resp = c.get("/api/v1/analytics/funds/00000000-0000-0000-0000-000000000000/dashboard/")
    check("Dashboard with invalid UUID returns 404", resp.status_code == 404, resp.status_code)

def test_access_control(c):
    section("Access Control Tests")
    
    c.clear_token()
    resp = c.get('/api/v1/chitfunds/')
    check("Unauthenticated GET funds returns 401", resp.status_code == 401, resp.status_code)
    
    resp = c.get('/api/v1/payments/')
    check("Unauthenticated GET payments returns 401", resp.status_code == 401, resp.status_code)
    
    c.login('member1')
    resp = c.get('/api/v1/chitfunds/')
    check("Member1 GET funds returns 200", resp.status_code == 200, resp.status_code)
    
    resp = c.get('/api/v1/auth/users/')
    check("Member1 GET users returns 403", resp.status_code == 403, resp.status_code)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:8000', help='Base URL for API')
    args = parser.parse_args()
    
    print(f"Running smoke tests against: {args.base_url}")
    c = Client(args.base_url)
    
    test_health(c)
    test_auth(c)
    test_user_management(c)
    fund_id = test_fund_lifecycle(c)
    round_id = None
    if fund_id:
        round_id = test_round_and_bidding(c, fund_id)
        if round_id:
            test_payments(c, fund_id, round_id)
        test_analytics(c, fund_id)
    else:
        print("\nSkipping round, payment, and analytics tests due to missing fund_id")
        global fail_count
        fail_count += 20
        
    test_access_control(c)
    
    total = pass_count + fail_count
    pass_pct = (pass_count / total * 100) if total > 0 else 0
    print(f"\n{'='*50}")
    print(f"Final Summary: {pass_count}/{total} passed ({pass_pct:.1f}%)")
    print(f"{'='*50}")
    
    if fail_count > 0:
        sys.exit(1)
    sys.exit(0)

if __name__ == '__main__':
    main()
