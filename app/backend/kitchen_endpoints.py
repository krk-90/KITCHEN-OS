"""KitchenOS v0.1 household, catalogue, barcode and inventory API.

All household reads/writes use the caller's Supabase JWT against PostgREST so
PostgreSQL RLS remains active. The service-role client is used only to cache
validated third-party product metadata on the server.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from supabase_auth.errors import AuthApiError

from security.auth.outh import create_admin_client, get_authenticated_user

router = APIRouter(tags=["kitchen"])
_bearer = HTTPBearer(auto_error=False)
_BARCODE_RE = re.compile(r"^[0-9]{8,14}$")
_OPEN_FOOD_FACTS_URL = "https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
logger = logging.getLogger(__name__)


class RequestContext(BaseModel):
    user_id: UUID
    access_token: str


class HouseholdCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)
    locale: str = Field(default="en-IN", min_length=2, max_length=16)
    currency_code: str = Field(default="INR", pattern=r"^[A-Z]{3}$")


class LocationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    location_type: str = Field(pattern=r"^(pantry|refrigerator|freezer|other)$")
    sort_order: int = Field(default=0, ge=0, le=1000)


class LocationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    location_type: str | None = Field(default=None, pattern=r"^(pantry|refrigerator|freezer|other)$")
    sort_order: int | None = Field(default=None, ge=0, le=1000)
    archive: bool = False


class HouseholdUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    locale: str | None = Field(default=None, min_length=2, max_length=16)
    currency_code: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")


class InventoryCreate(BaseModel):
    ingredient_id: UUID | None = None
    product_id: UUID | None = None
    storage_location_id: UUID
    quantity: Decimal = Field(gt=0, le=Decimal("1000000000"))
    unit_id: UUID
    expiry_status: str = Field(pattern=r"^(known|unknown|not_applicable)$")
    expiry_date: date | None = None
    notes: str | None = Field(default=None, max_length=500)
    idempotency_key: UUID


class MovementCreate(BaseModel):
    quantity: Decimal = Field(gt=0, le=Decimal("1000000000"))
    reason: str | None = Field(default=None, max_length=300)
    idempotency_key: UUID


class AdjustmentCreate(BaseModel):
    delta: Decimal = Field(ge=Decimal("-1000000000"), le=Decimal("1000000000"))

    @field_validator("delta")
    @classmethod
    def validate_non_zero_delta(cls, value: Decimal) -> Decimal:
        if value == 0:
            raise ValueError("Adjustment delta cannot be zero.")
        return value
    reason: str = Field(min_length=1, max_length=300)
    idempotency_key: UUID


def get_request_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> RequestContext:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    try:
        response = get_authenticated_user(token)
    except AuthApiError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except Exception as exc:
        logger.warning("Supabase Auth validation failed: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Authentication service unavailable.") from exc
    if response is None or response.user is None:
        raise HTTPException(status_code=401, detail="Invalid access token.")
    return RequestContext(user_id=UUID(response.user.id), access_token=token)


def _supabase_config() -> tuple[str, str]:
    url = os.getenv("supabase_url", "").strip().rstrip("/")
    key = os.getenv("supabase_public_anon_key", "").strip()
    if not url or not key:
        raise HTTPException(status_code=503, detail="Supabase API configuration is missing.")
    return url, key


def _rest(
    context: RequestContext,
    resource: str,
    *,
    method: str = "GET",
    params: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    prefer: str | None = None,
) -> Any:
    url, anon_key = _supabase_config()
    headers = {
        "apikey": anon_key,
        "Authorization": f"Bearer {context.access_token}",
        "Accept": "application/json",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if prefer:
        headers["Prefer"] = prefer
    try:
        with httpx.Client(timeout=httpx.Timeout(10.0, connect=3.0)) as client:
            response = client.request(
                method,
                f"{url}/rest/v1/{resource.lstrip('/')}",
                params=params,
                json=payload,
                headers=headers,
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Database request timed out.") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Database service unavailable.") from exc
    if response.status_code >= 400:
        try:
            body = response.json()
            message = body.get("message") or body.get("details") or "Database request failed."
            code = body.get("code")
        except ValueError:
            message, code = "Database request failed.", None
        if response.status_code in (401, 403) or code == "42501":
            raise HTTPException(status_code=403, detail="Household access denied.")
        if code == "23505":
            raise HTTPException(status_code=409, detail="A record with these details already exists.")
        if code in ("23514", "22023"):
            raise HTTPException(status_code=422, detail=message)
        if code == "23503":
            raise HTTPException(status_code=422, detail="The requested resource reference is invalid.")
        if code == "P0002" or response.status_code == 404:
            raise HTTPException(status_code=404, detail="Resource not found.")
        raise HTTPException(status_code=502, detail="Database request failed.")
    if response.status_code == 204 or not response.content:
        return None
    return response.json()


@router.post("/households", status_code=status.HTTP_201_CREATED)
def create_household(
    body: HouseholdCreate,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    result = _rest(
        context,
        "rpc/create_household",
        method="POST",
        payload={
            "p_name": body.name.strip(),
            "p_timezone": body.timezone,
            "p_locale": body.locale,
            "p_currency_code": body.currency_code,
        },
    )
    return {"id": result, "message": "Household created."}


@router.get("/households")
def list_households(
    context: RequestContext = Depends(get_request_context),
) -> list[dict[str, Any]]:
    return _rest(
        context,
        "household_members",
        params={
            "select": "household_id,role,joined_at,households(id,name,timezone,locale,currency_code,created_at)",
            "user_id": f"eq.{context.user_id}",
            "order": "joined_at.asc",
        },
    )


@router.get("/households/{household_id}")
def get_household(
    household_id: UUID,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    rows = _rest(
        context,
        "households",
        params={
            "select": "id,name,timezone,locale,currency_code,created_at,updated_at",
            "id": f"eq.{household_id}",
            "limit": "1",
        },
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Household not found.")
    return rows[0]


@router.patch("/households/{household_id}")
def update_household(
    household_id: UUID,
    body: HouseholdUpdate,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide at least one household setting to update.")
    rows = _rest(
        context,
        "households",
        method="PATCH",
        params={"id": f"eq.{household_id}", "select": "id,name,timezone,locale,currency_code,updated_at"},
        payload=changes,
        prefer="return=representation",
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Household not found.")
    return rows[0]


@router.get("/households/{household_id}/locations")
def list_locations(
    household_id: UUID,
    include_archived: bool = False,
    context: RequestContext = Depends(get_request_context),
) -> list[dict[str, Any]]:
    params = {
        "select": "id,name,location_type,sort_order,archived_at,created_at",
        "household_id": f"eq.{household_id}",
        "order": "sort_order.asc,name.asc",
    }
    if not include_archived:
        params["archived_at"] = "is.null"
    return _rest(context, "storage_locations", params=params)


@router.post("/households/{household_id}/locations", status_code=201)
def create_location(
    household_id: UUID,
    body: LocationCreate,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    rows = _rest(
        context,
        "storage_locations",
        method="POST",
        params={"select": "id,name,location_type,sort_order"},
        payload={
            "household_id": str(household_id),
            "name": body.name.strip(),
            "location_type": body.location_type,
            "sort_order": body.sort_order,
            "created_by": str(context.user_id),
        },
        prefer="return=representation",
    )
    return rows[0]


@router.get("/ingredients")
def search_ingredients(
    query: str = Query(default="", max_length=80),
    limit: int = Query(default=25, ge=1, le=50),
    context: RequestContext = Depends(get_request_context),
) -> list[dict[str, Any]]:
    cleaned = re.sub(r"[^\w\s-]", "", query.strip())[:80]
    fields = "id,canonical_name,category_id,default_unit_id"
    if not cleaned:
        return _rest(
            context, "ingredients",
            params={"select": fields, "is_active": "eq.true", "order": "canonical_name.asc", "limit": str(limit)},
        )
    canonical = _rest(
        context, "ingredients",
        params={"select": fields, "is_active": "eq.true", "canonical_name": f"ilike.*{cleaned}*", "limit": str(limit)},
    )
    aliases = _rest(
        context, "ingredient_aliases",
        params={"select": "ingredient_id", "normalized_alias": f"ilike.*{cleaned.lower()}*", "limit": str(limit)},
    )
    ids = list(dict.fromkeys([row["id"] for row in canonical] + [row["ingredient_id"] for row in aliases]))
    if not ids:
        return []
    missing = [item for item in ids if item not in {row["id"] for row in canonical}]
    if missing:
        extra = _rest(
            context, "ingredients",
            params={"select": fields, "is_active": "eq.true", "id": f"in.({','.join(missing)})", "limit": str(limit)},
        )
        canonical.extend(extra)
    return canonical[:limit]


@router.get("/ingredient-categories")
def list_ingredient_categories(
    context: RequestContext = Depends(get_request_context),
) -> list[dict[str, Any]]:
    return _rest(
        context,
        "ingredient_categories",
        params={"select": "id,name,slug", "order": "name.asc"},
    )


@router.get("/units")
def list_units(
    dimension: str | None = Query(default=None, pattern=r"^(mass|volume|count)$"),
    context: RequestContext = Depends(get_request_context),
) -> list[dict[str, Any]]:
    params = {"select": "id,code,name,dimension,to_base_factor", "is_active": "eq.true", "order": "dimension.asc,code.asc"}
    if dimension:
        params["dimension"] = f"eq.{dimension}"
    return _rest(context, "units", params=params)


@router.get("/products/barcode/{barcode}")
def lookup_barcode(
    barcode: str,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    if not _BARCODE_RE.fullmatch(barcode):
        raise HTTPException(status_code=422, detail="Barcode must contain 8 to 14 digits.")
    try:
        with httpx.Client(timeout=httpx.Timeout(8.0, connect=3.0), headers={"User-Agent": "KitchenOS/0.1 (product lookup)"}) as client:
            response = client.get(_OPEN_FOOD_FACTS_URL.format(barcode=barcode))
            response.raise_for_status()
            if len(response.content) > 1_000_000:
                raise HTTPException(status_code=502, detail="Product provider response exceeded the size limit.")
            payload = response.json()
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Product provider timed out. Add the item manually.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Product provider unavailable. Add the item manually.") from exc
    if payload.get("status") != 1 or not isinstance(payload.get("product"), dict):
        raise HTTPException(status_code=404, detail="Product not found. Add the item manually.")

    source = payload["product"]
    product_name = (source.get("product_name") or "").strip()
    if not product_name:
        raise HTTPException(status_code=404, detail="Provider returned no usable product name. Add the item manually.")
    image_url = source.get("image_url")
    if not isinstance(image_url, str) or not image_url.startswith("https://"):
        image_url = None
    package_text = (source.get("quantity") or "").strip()[:100]
    net_quantity = None
    net_unit_id = None
    quantity_match = re.fullmatch(r"([0-9]+(?:[.,][0-9]+)?)\s*(kg|g|mg|l|ml)", package_text, re.IGNORECASE)
    fetched_at = datetime.now(timezone.utc).isoformat()
    normalized = {
        "barcode": barcode,
        "product_name": product_name[:250],
        "package_quantity_text": package_text or None,
        "fetched_at": fetched_at,
        "brand": (source.get("brands") or "")[:250] or None,
        "image_url": image_url,
        "ingredients_text": (source.get("ingredients_text") or "")[:10000] or None,
        "allergens_text": (source.get("allergens") or "")[:3000] or None,
        "provider": "open_food_facts",
        "provider_product_id": barcode,
        "data_quality_status": "unreviewed",
    }
    try:
        admin = create_admin_client()
        if quantity_match:
            net_quantity = Decimal(quantity_match.group(1).replace(",", "."))
            if net_quantity == net_quantity.quantize(Decimal("0.001")):
                unit_code = quantity_match.group(2).lower()
                unit_rows = admin.table("units").select("id").eq("code", unit_code).limit(1).execute().data
                if unit_rows:
                    net_unit_id = unit_rows[0]["id"]
                    normalized["net_quantity"] = str(net_quantity)
                    normalized["net_unit_id"] = net_unit_id
        saved = admin.table("products").upsert(normalized, on_conflict="barcode").execute()
        saved_rows = saved.data or []
        if not saved_rows:
            saved_rows = admin.table("products").select("id").eq("barcode", barcode).limit(1).execute().data
        if not saved_rows:
            raise RuntimeError("Product cache did not return a product identifier")
        product_id = saved_rows[0]["id"]
    except Exception as exc:
        logger.warning("Open Food Facts lookup succeeded but product caching failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Product found, but KitchenOS could not save it. Please try again or add the item manually.",
        ) from exc
    return {
        **normalized,
        "product_id": product_id,
        "package_quantity": package_text or None,
        "attribution": "Product data provided by Open Food Facts",
        "provider_url": f"https://world.openfoodfacts.org/product/{barcode}",
    }


@router.get("/households/{household_id}/inventory")
def list_inventory(
    household_id: UUID,
    include_depleted: bool = False,
    context: RequestContext = Depends(get_request_context),
) -> list[dict[str, Any]]:
    params = {
        "select": "id,household_id,ingredient_id,product_id,storage_location_id,quantity,unit_id,expiry_status,expiry_date,received_at,notes,ingredients(canonical_name),products(product_name,brand,barcode),storage_locations(name)",
        "household_id": f"eq.{household_id}",
        "order": "received_at.desc",
    }
    if not include_depleted:
        params["quantity"] = "gt.0"
    return _rest(context, "inventory_items", params=params)


@router.post("/households/{household_id}/inventory", status_code=201)
def create_inventory(
    household_id: UUID,
    body: InventoryCreate,
    context: RequestContext = Depends(get_request_context),
) -> Any:
    result = _rest(
        context,
        "rpc/create_inventory_item",
        method="POST",
        payload={
            "p_household_id": str(household_id),
            "p_ingredient_id": str(body.ingredient_id) if body.ingredient_id else None,
            "p_product_id": str(body.product_id) if body.product_id else None,
            "p_storage_location_id": str(body.storage_location_id),
            "p_quantity": str(body.quantity),
            "p_unit_id": str(body.unit_id),
            "p_expiry_status": body.expiry_status,
            "p_expiry_date": body.expiry_date.isoformat() if body.expiry_date else None,
            "p_notes": body.notes,
            "p_idempotency_key": str(body.idempotency_key),
        },
    )
    return result


def _movement(
    household_id: UUID,
    inventory_item_id: UUID,
    movement_type: str,
    delta: Decimal,
    reason: str | None,
    idempotency_key: UUID,
    context: RequestContext,
) -> Any:
    return _rest(
        context,
        "rpc/apply_inventory_movement",
        method="POST",
        payload={
            "p_household_id": str(household_id),
            "p_inventory_item_id": str(inventory_item_id),
            "p_movement_type": movement_type,
            "p_quantity_delta": str(delta),
            "p_reason": reason,
            "p_idempotency_key": str(idempotency_key),
        },
    )


@router.post("/households/{household_id}/inventory/{item_id}/consume")
def consume_inventory(
    household_id: UUID,
    item_id: UUID,
    body: MovementCreate,
    context: RequestContext = Depends(get_request_context),
) -> Any:
    return _movement(household_id, item_id, "consumption", -body.quantity, body.reason, body.idempotency_key, context)


@router.post("/households/{household_id}/inventory/{item_id}/waste")
def waste_inventory(
    household_id: UUID,
    item_id: UUID,
    body: MovementCreate,
    context: RequestContext = Depends(get_request_context),
) -> Any:
    return _movement(household_id, item_id, "waste", -body.quantity, body.reason, body.idempotency_key, context)


@router.post("/households/{household_id}/inventory/{item_id}/adjust")
def adjust_inventory(
    household_id: UUID,
    item_id: UUID,
    body: AdjustmentCreate,
    context: RequestContext = Depends(get_request_context),
) -> Any:
    return _movement(household_id, item_id, "adjustment", body.delta, body.reason, body.idempotency_key, context)


class InvitationCreate(BaseModel):
    email: str = Field(min_length=5, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class InvitationAccept(BaseModel):
    token: str = Field(min_length=32, max_length=256)


class IngredientSettingUpsert(BaseModel):
    ingredient_id: UUID
    low_stock_threshold: Decimal = Field(ge=0, le=Decimal("1000000000"))
    unit_id: UUID


@router.get("/households/{household_id}/members")
def list_household_members(
    household_id: UUID,
    context: RequestContext = Depends(get_request_context),
) -> list[dict[str, Any]]:
    return _rest(
        context,
        "household_members",
        params={
            "select": "id,user_id,role,joined_at,profiles(display_name)",
            "household_id": f"eq.{household_id}",
            "order": "joined_at.asc",
        },
    )


@router.post("/households/{household_id}/invitations", status_code=201)
def create_household_invitation(
    household_id: UUID,
    body: InvitationCreate,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    result = _rest(
        context,
        "rpc/create_household_invitation",
        method="POST",
        payload={
            "p_household_id": str(household_id),
            "p_email": body.email.strip().lower(),
            "p_token_hash": token_hash,
            "p_expires_at": expires_at.isoformat(),
        },
    )
    # The raw token is returned once so the owner can share it through a trusted channel.
    return {
        "invitation_id": result,
        "email": body.email.strip().lower(),
        "token": raw_token,
        "expires_at": expires_at.isoformat(),
        "delivery": "manual",
    }


@router.post("/invitations/accept")
def accept_household_invitation(
    body: InvitationAccept,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    token_hash = hashlib.sha256(body.token.encode("utf-8")).hexdigest()
    household_id = _rest(
        context,
        "rpc/accept_household_invitation",
        method="POST",
        payload={"p_token_hash": token_hash},
    )
    return {"household_id": household_id, "message": "Invitation accepted."}


@router.delete("/households/{household_id}/invitations/{invitation_id}", status_code=204)
def revoke_household_invitation(
    household_id: UUID,
    invitation_id: UUID,
    context: RequestContext = Depends(get_request_context),
) -> None:
    _rest(
        context,
        "rpc/revoke_household_invitation",
        method="POST",
        payload={
            "p_household_id": str(household_id),
            "p_invitation_id": str(invitation_id),
        },
    )
    return None


@router.delete("/households/{household_id}/members/{member_id}", status_code=204)
def remove_household_member(
    household_id: UUID,
    member_id: UUID,
    context: RequestContext = Depends(get_request_context),
) -> None:
    _rest(
        context,
        "rpc/remove_household_member",
        method="POST",
        payload={
            "p_household_id": str(household_id),
            "p_member_id": str(member_id),
        },
    )
    return None


@router.patch("/households/{household_id}/locations/{location_id}", status_code=200)
def update_location(
    household_id: UUID,
    location_id: UUID,
    body: LocationUpdate,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    changes = body.model_dump(exclude_unset=True, exclude_none=True, exclude={"archive"})
    if body.archive:
        if changes:
            raise HTTPException(status_code=422, detail="Archive a location separately from editing it.")
        changes = {"archived_at": datetime.now(timezone.utc).isoformat()}
    if not changes:
        raise HTTPException(status_code=422, detail="Provide location changes or set archive=true.")
    if "name" in changes:
        changes["name"] = changes["name"].strip()
    rows = _rest(
        context,
        "storage_locations",
        method="PATCH",
        params={
            "id": f"eq.{location_id}",
            "household_id": f"eq.{household_id}",
            "select": "id,name,location_type,sort_order,archived_at,updated_at",
        },
        payload=changes,
        prefer="return=representation",
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Storage location not found.")
    return rows[0]


@router.get("/households/{household_id}/settings/low-stock")
def get_low_stock_settings(
    household_id: UUID,
    context: RequestContext = Depends(get_request_context),
) -> list[dict[str, Any]]:
    return _rest(
        context,
        "household_ingredient_settings",
        params={
            "select": "id,ingredient_id,low_stock_threshold,unit_id,ingredients(canonical_name),units(code,dimension)",
            "household_id": f"eq.{household_id}",
            "order": "created_at.asc",
        },
    )


@router.put("/households/{household_id}/settings/low-stock", status_code=200)
def upsert_low_stock_setting(
    household_id: UUID,
    body: IngredientSettingUpsert,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    rows = _rest(
        context,
        "household_ingredient_settings",
        method="POST",
        params={
            "on_conflict": "household_id,ingredient_id",
            "select": "id,household_id,ingredient_id,low_stock_threshold,unit_id",
        },
        payload={
            "household_id": str(household_id),
            "ingredient_id": str(body.ingredient_id),
            "low_stock_threshold": str(body.low_stock_threshold),
            "unit_id": str(body.unit_id),
        },
        prefer="resolution=merge-duplicates,return=representation",
    )
    return rows[0]


@router.get("/households/{household_id}/dashboard")
def inventory_dashboard(
    household_id: UUID,
    context: RequestContext = Depends(get_request_context),
) -> dict[str, Any]:
    expiry = _rest(
        context,
        "inventory_expiry_status",
        params={
            "select": "inventory_item_id,ingredient_id,product_id,storage_location_id,quantity,unit_id,expiry_status,expiry_date,expiry_state",
            "household_id": f"eq.{household_id}",
            "quantity": "gt.0",
            "order": "expiry_date.asc.nullslast",
        },
    )
    settings = _rest(
        context,
        "household_ingredient_settings",
        params={
            "select": "ingredient_id,low_stock_threshold,unit_id,ingredients(canonical_name),units(code,dimension,to_base_factor)",
            "household_id": f"eq.{household_id}",
        },
    )
    low_stock = _rest(
        context,
        "inventory_low_stock_status",
        params={
            "select": "ingredient_id,canonical_name,low_stock_threshold,threshold_unit_code,usable_base_quantity,threshold_base_quantity,is_low_stock",
            "household_id": f"eq.{household_id}",
            "is_low_stock": "eq.true",
            "order": "canonical_name.asc",
        },
    )
    return {
        "expiry": expiry,
        "low_stock": low_stock,
        "low_stock_thresholds": settings,
    }
