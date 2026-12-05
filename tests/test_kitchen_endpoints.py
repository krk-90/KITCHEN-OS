from uuid import UUID
from unittest.mock import patch
from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app
from app.backend import kitchen_endpoints as kitchen


_CONTEXT = kitchen.RequestContext(
    user_id=UUID("11111111-1111-4111-8111-111111111111"),
    access_token="test-user-jwt",
)


def setup_function() -> None:
    app.dependency_overrides[kitchen.get_request_context] = lambda: _CONTEXT


def teardown_function() -> None:
    app.dependency_overrides.clear()


def test_live_health_endpoint() -> None:
    response = TestClient(app).get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@patch.object(kitchen, "_rest", return_value="household-id")
def test_create_household_uses_atomic_database_rpc(rest) -> None:
    response = TestClient(app).post(
        "/api/v1/households",
        json={"name": "  Home  ", "timezone": "Asia/Kolkata", "locale": "en-IN", "currency_code": "INR"},
    )
    assert response.status_code == 201
    assert response.json()["id"] == "household-id"
    args = rest.call_args.kwargs
    assert rest.call_args.args[1] == "rpc/create_household"
    assert args["payload"]["p_name"] == "Home"


@patch.object(kitchen, "_rest", return_value=[{"id": "location-id", "name": "Pantry"}])
def test_create_location_is_household_scoped(rest) -> None:
    response = TestClient(app).post(
        "/api/v1/households/22222222-2222-4222-8222-222222222222/locations",
        json={"name": "Pantry shelf", "location_type": "pantry", "sort_order": 4},
    )
    assert response.status_code == 201
    assert rest.call_args.kwargs["payload"]["created_by"] == str(_CONTEXT.user_id)


@patch.object(kitchen, "_rest", return_value=[{"inventory_item_id": "item-id"}])
def test_inventory_quantity_is_sent_as_decimal_text(rest) -> None:
    response = TestClient(app).post(
        "/api/v1/households/22222222-2222-4222-8222-222222222222/inventory",
        json={
            "ingredient_id": "33333333-3333-4333-8333-333333333333",
            "storage_location_id": "44444444-4444-4444-8444-444444444444",
            "quantity": "1.375",
            "unit_id": "55555555-5555-4555-8555-555555555555",
            "expiry_status": "unknown",
            "idempotency_key": "66666666-6666-4666-8666-666666666666",
        },
    )
    assert response.status_code == 201
    assert rest.call_args.kwargs["payload"]["p_quantity"] == "1.375"


@patch.object(kitchen, "_rest", return_value=[{"movement_id": "movement-id"}])
def test_consumption_is_a_negative_movement(rest) -> None:
    response = TestClient(app).post(
        "/api/v1/households/22222222-2222-4222-8222-222222222222/inventory/77777777-7777-4777-8777-777777777777/consume",
        json={"quantity": "0.250", "reason": "Lunch", "idempotency_key": "88888888-8888-4888-8888-888888888888"},
    )
    assert response.status_code == 200
    assert Decimal(rest.call_args.kwargs["payload"]["p_quantity_delta"]) == Decimal("-0.250")
    assert rest.call_args.kwargs["payload"]["p_movement_type"] == "consumption"


@patch.object(kitchen, "_rest", return_value=[{"movement_id": "movement-id"}])
def test_adjustment_requires_reason_and_preserves_signed_delta(rest) -> None:
    response = TestClient(app).post(
        "/api/v1/households/22222222-2222-4222-8222-222222222222/inventory/77777777-7777-4777-8777-777777777777/adjust",
        json={"delta": "-0.125", "reason": "Physical count correction", "idempotency_key": "99999999-9999-4999-8999-999999999999"},
    )
    assert response.status_code == 200
    assert rest.call_args.kwargs["payload"]["p_quantity_delta"] == "-0.125"


@patch.object(kitchen, "_rest", return_value="invitation-id")
@patch.object(kitchen.secrets, "token_urlsafe", return_value="a-secure-test-invitation-token-value-123456")
def test_invitation_persists_hash_and_returns_raw_token_once(token_urlsafe, rest) -> None:
    response = TestClient(app).post(
        "/api/v1/households/22222222-2222-4222-8222-222222222222/invitations",
        json={"email": "member@example.com"},
    )
    assert response.status_code == 201
    assert response.json()["token"] == "a-secure-test-invitation-token-value-123456"
    assert rest.call_args.kwargs["payload"]["p_token_hash"] != response.json()["token"]
    assert len(rest.call_args.kwargs["payload"]["p_token_hash"]) == 64


def test_invalid_barcode_is_rejected_before_provider_call() -> None:
    with patch.object(kitchen, "_rest") as rest:
        response = TestClient(app).get("/api/v1/products/barcode/not-a-barcode")
    assert response.status_code == 422
    rest.assert_not_called()


@patch.object(kitchen, "_rest", return_value=[])
def test_ingredient_search_returns_empty_when_no_matches(rest) -> None:
    response = TestClient(app).get("/api/v1/ingredients?query=unknown-item")
    assert response.status_code == 200
    assert response.json() == []
