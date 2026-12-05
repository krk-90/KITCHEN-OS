-- KitchenOS v0.1 schema snapshot.
-- Review this file before generating the timestamped Supabase migration.
-- Do not apply to production until RLS and transaction tests pass.

create schema if not exists private;
revoke all on schema private from public;
grant usage on schema private to authenticated;

create or replace function private.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text,
  avatar_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

insert into public.profiles(id, display_name)
select u.id, nullif(trim(u.raw_user_meta_data ->> 'display_name'), '')
from auth.users u
on conflict (id) do nothing;

create table if not exists public.households (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(trim(name)) between 1 and 80),
  timezone text not null default 'Asia/Kolkata',
  locale text not null default 'en-IN',
  currency_code char(3) not null default 'INR' check (currency_code ~ '^[A-Z]{3}$'),
  created_by uuid not null references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.household_members (
  id uuid primary key default gen_random_uuid(),
  household_id uuid not null references public.households(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  role text not null check (role in ('owner', 'member')),
  joined_at timestamptz not null default now(),
  unique (household_id, user_id),
  unique (id, household_id)
);

create table if not exists public.household_invitations (
  id uuid primary key default gen_random_uuid(),
  household_id uuid not null references public.households(id) on delete cascade,
  email text not null check (email = lower(trim(email))),
  role text not null default 'member' check (role = 'member'),
  token_hash text not null unique,
  invited_by uuid not null references auth.users(id),
  expires_at timestamptz not null,
  accepted_at timestamptz,
  revoked_at timestamptz,
  created_at timestamptz not null default now(),
  check (expires_at > created_at)
);

create table if not exists public.ingredient_categories (
  id uuid primary key default gen_random_uuid(),
  name text not null unique,
  slug text not null unique
);

create table if not exists public.units (
  id uuid primary key default gen_random_uuid(),
  code text not null unique,
  name text not null,
  dimension text not null check (dimension in ('mass', 'volume', 'count')),
  to_base_factor numeric(18,8) not null check (to_base_factor > 0),
  is_active boolean not null default true
);

create table if not exists public.ingredients (
  id uuid primary key default gen_random_uuid(),
  category_id uuid references public.ingredient_categories(id),
  canonical_name text not null unique,
  default_unit_id uuid not null references public.units(id),
  is_active boolean not null default true,
  source_name text,
  source_record_id text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.ingredient_aliases (
  id uuid primary key default gen_random_uuid(),
  ingredient_id uuid not null references public.ingredients(id) on delete cascade,
  alias text not null,
  normalized_alias text not null,
  locale text not null default 'en',
  unique (locale, normalized_alias)
);

create table if not exists public.products (
  id uuid primary key default gen_random_uuid(),
  barcode text not null unique check (barcode ~ '^[0-9]{8,14}$'),
  product_name text not null,
  brand text,
  net_quantity numeric(14,3) check (net_quantity is null or net_quantity > 0),
  package_quantity_text text,
  net_unit_id uuid references public.units(id),
  image_url text,
  ingredients_text text,
  allergens_text text,
  provider text not null,
  provider_product_id text,
  source_updated_at timestamptz,
  fetched_at timestamptz not null default now(),
  data_quality_status text not null default 'unreviewed'
    check (data_quality_status in ('unreviewed', 'reviewed', 'rejected')),
  provider_payload jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (image_url is null or image_url ~ '^https://')
);

create table if not exists public.storage_locations (
  id uuid primary key default gen_random_uuid(),
  household_id uuid not null references public.households(id) on delete cascade,
  name text not null check (char_length(trim(name)) between 1 and 60),
  location_type text not null check (location_type in ('pantry', 'refrigerator', 'freezer', 'other')),
  sort_order integer not null default 0,
  archived_at timestamptz,
  created_by uuid not null references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, household_id)
);

create unique index if not exists storage_locations_active_name_uq
  on public.storage_locations (household_id, lower(trim(name)))
  where archived_at is null;

create table if not exists public.household_ingredient_settings (
  id uuid primary key default gen_random_uuid(),
  household_id uuid not null references public.households(id) on delete cascade,
  ingredient_id uuid not null references public.ingredients(id),
  low_stock_threshold numeric(14,3) not null check (low_stock_threshold >= 0),
  unit_id uuid not null references public.units(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (household_id, ingredient_id)
);

create table if not exists public.inventory_items (
  id uuid primary key default gen_random_uuid(),
  household_id uuid not null references public.households(id) on delete cascade,
  ingredient_id uuid references public.ingredients(id),
  product_id uuid references public.products(id),
  storage_location_id uuid not null,
  quantity numeric(14,3) not null default 0 check (quantity >= 0),
  unit_id uuid not null references public.units(id),
  expiry_status text not null check (expiry_status in ('known', 'unknown', 'not_applicable')),
  expiry_date date,
  received_at timestamptz not null default now(),
  notes text,
  created_by uuid not null references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, household_id),
  check (num_nonnulls(ingredient_id, product_id) = 1),
  check (
    (expiry_status = 'known' and expiry_date is not null)
    or (expiry_status <> 'known' and expiry_date is null)
  ),
  foreign key (storage_location_id, household_id)
    references public.storage_locations(id, household_id)
);

create table if not exists public.inventory_movements (
  id uuid primary key default gen_random_uuid(),
  household_id uuid not null references public.households(id) on delete cascade,
  inventory_item_id uuid not null,
  movement_type text not null check (movement_type in ('opening', 'consumption', 'waste', 'adjustment')),
  quantity_delta numeric(14,3) not null check (quantity_delta <> 0),
  unit_id uuid not null references public.units(id),
  reason text,
  idempotency_key uuid not null,
  performed_by uuid not null references auth.users(id),
  created_at timestamptz not null default now(),
  unique (household_id, idempotency_key),
  foreign key (inventory_item_id, household_id)
    references public.inventory_items(id, household_id),
  check (
    (movement_type = 'opening' and quantity_delta > 0)
    or (movement_type in ('consumption', 'waste') and quantity_delta < 0)
    or movement_type = 'adjustment'
  ),
  check (movement_type <> 'adjustment' or nullif(trim(reason), '') is not null)
);

create index if not exists household_members_user_idx
  on public.household_members(user_id, household_id);
create index if not exists household_invitations_pending_idx
  on public.household_invitations(household_id, lower(email))
  where accepted_at is null and revoked_at is null;
create index if not exists ingredient_aliases_search_idx
  on public.ingredient_aliases(locale, normalized_alias);
create index if not exists inventory_items_household_ingredient_idx
  on public.inventory_items(household_id, ingredient_id, expiry_date)
  where quantity > 0;
create index if not exists inventory_items_household_location_idx
  on public.inventory_items(household_id, storage_location_id)
  where quantity > 0;
create index if not exists inventory_movements_history_idx
  on public.inventory_movements(household_id, inventory_item_id, created_at desc);

insert into public.units(code, name, dimension, to_base_factor) values
  ('g', 'Gram', 'mass', 1),
  ('kg', 'Kilogram', 'mass', 1000),
  ('mg', 'Milligram', 'mass', 0.001),
  ('ml', 'Millilitre', 'volume', 1),
  ('l', 'Litre', 'volume', 1000),
  ('each', 'Each', 'count', 1)
on conflict (code) do nothing;

insert into public.ingredient_categories(name, slug) values
  ('Fruits', 'fruits'),
  ('Vegetables', 'vegetables'),
  ('Dairy', 'dairy'),
  ('Grains & Cereals', 'grains-cereals'),
  ('Pulses & Legumes', 'pulses-legumes'),
  ('Spices & Seasonings', 'spices-seasonings'),
  ('Meat & Seafood', 'meat-seafood'),
  ('Bakery', 'bakery'),
  ('Beverages', 'beverages'),
  ('Other', 'other')
on conflict (slug) do nothing;

create or replace function private.is_household_member(p_household_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.household_members hm
    where hm.household_id = p_household_id
      and hm.user_id = (select auth.uid())
  );
$$;

create or replace function private.is_household_owner(p_household_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.household_members hm
    where hm.household_id = p_household_id
      and hm.user_id = (select auth.uid())
      and hm.role = 'owner'
  );
$$;

revoke all on function private.is_household_member(uuid) from public;
revoke all on function private.is_household_owner(uuid) from public;
grant execute on function private.is_household_member(uuid) to authenticated;
grant execute on function private.is_household_owner(uuid) to authenticated;

create or replace function private.handle_new_auth_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles(id, display_name)
  values (new.id, nullif(trim(new.raw_user_meta_data ->> 'display_name'), ''))
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created_profile on auth.users;
create trigger on_auth_user_created_profile
  after insert on auth.users
  for each row execute function private.handle_new_auth_user();

create or replace function public.create_household(
  p_name text,
  p_timezone text default 'Asia/Kolkata',
  p_locale text default 'en-IN',
  p_currency_code char(3) default 'INR'
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_user_id uuid := (select auth.uid());
  v_household_id uuid;
begin
  if v_user_id is null then
    raise exception 'Authentication required' using errcode = '28000';
  end if;
  if p_name is null or char_length(trim(p_name)) not between 1 and 80 then
    raise exception 'Household name must contain 1 to 80 characters' using errcode = '22023';
  end if;
  if not exists (select 1 from pg_catalog.pg_timezone_names where name = p_timezone) then
    raise exception 'Invalid timezone' using errcode = '22023';
  end if;
  if p_currency_code !~ '^[A-Z]{3}$' then
    raise exception 'Currency must be a three-letter uppercase code' using errcode = '22023';
  end if;

  insert into public.households(name, timezone, locale, currency_code, created_by)
  values (trim(p_name), p_timezone, coalesce(nullif(trim(p_locale), ''), 'en-IN'), p_currency_code, v_user_id)
  returning id into v_household_id;

  insert into public.household_members(household_id, user_id, role)
  values (v_household_id, v_user_id, 'owner');

  insert into public.storage_locations(household_id, name, location_type, sort_order, created_by)
  values
    (v_household_id, 'Pantry', 'pantry', 1, v_user_id),
    (v_household_id, 'Refrigerator', 'refrigerator', 2, v_user_id),
    (v_household_id, 'Freezer', 'freezer', 3, v_user_id);

  return v_household_id;
end;
$$;

revoke all on function public.create_household(text, text, text, char) from public;
grant execute on function public.create_household(text, text, text, char) to authenticated;

create or replace function public.create_inventory_item(
  p_household_id uuid,
  p_ingredient_id uuid,
  p_product_id uuid,
  p_storage_location_id uuid,
  p_quantity numeric,
  p_unit_id uuid,
  p_expiry_status text,
  p_expiry_date date default null,
  p_notes text default null,
  p_idempotency_key uuid default gen_random_uuid()
)
returns table(inventory_item_id uuid, movement_id uuid, current_quantity numeric)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_user_id uuid := (select auth.uid());
  v_item_id uuid;
  v_movement_id uuid;
  v_subject_dimension text;
  v_unit_dimension text;
  v_existing public.inventory_movements%rowtype;
  v_existing_item public.inventory_items%rowtype;
begin
  if v_user_id is null or not private.is_household_member(p_household_id) then
    raise exception 'Household access denied' using errcode = '42501';
  end if;
  if num_nonnulls(p_ingredient_id, p_product_id) <> 1 then
    raise exception 'Exactly one stock subject is required' using errcode = '22023';
  end if;
  if p_quantity is null or p_quantity <= 0 or p_quantity <> round(p_quantity, 3) then
    raise exception 'Initial quantity must be positive and have at most three decimal places' using errcode = '22023';
  end if;
  if p_expiry_status not in ('known', 'unknown', 'not_applicable')
     or ((p_expiry_status = 'known') <> (p_expiry_date is not null)) then
    raise exception 'Expiry status and date are inconsistent' using errcode = '22023';
  end if;

  select u.dimension into v_unit_dimension
  from public.units u where u.id = p_unit_id and u.is_active;
  if v_unit_dimension is null then
    raise exception 'Unknown or inactive unit' using errcode = '22023';
  end if;

  if p_ingredient_id is not null then
    select u.dimension into v_subject_dimension
    from public.ingredients i join public.units u on u.id = i.default_unit_id
    where i.id = p_ingredient_id and i.is_active;
  else
    select 'count' into v_subject_dimension
    from public.products p where p.id = p_product_id;
  end if;
  if v_subject_dimension is null or v_subject_dimension <> v_unit_dimension then
    raise exception 'Stock unit is incompatible with the selected item' using errcode = '22023';
  end if;

  select * into v_existing
  from public.inventory_movements m
  where m.household_id = p_household_id
    and m.idempotency_key = p_idempotency_key;
  if found then
    select * into v_existing_item
    from public.inventory_items i
    where i.id = v_existing.inventory_item_id
      and i.household_id = p_household_id;
    if v_existing.movement_type <> 'opening'
       or v_existing.quantity_delta <> p_quantity
       or v_existing_item.ingredient_id is distinct from p_ingredient_id
       or v_existing_item.product_id is distinct from p_product_id
       or v_existing_item.storage_location_id <> p_storage_location_id
       or v_existing_item.unit_id <> p_unit_id
       or v_existing_item.expiry_status <> p_expiry_status
       or v_existing_item.expiry_date is distinct from p_expiry_date then
      raise exception 'Idempotency key was already used for a different operation' using errcode = '22023';
    end if;
    return query select v_existing_item.id, v_existing.id, v_existing_item.quantity;
    return;
  end if;

  insert into public.inventory_items(
    household_id, ingredient_id, product_id, storage_location_id,
    quantity, unit_id, expiry_status, expiry_date, notes, created_by
  ) values (
    p_household_id, p_ingredient_id, p_product_id, p_storage_location_id,
    p_quantity, p_unit_id, p_expiry_status, p_expiry_date, nullif(trim(p_notes), ''), v_user_id
  ) returning id into v_item_id;

  insert into public.inventory_movements(
    household_id, inventory_item_id, movement_type, quantity_delta,
    unit_id, reason, idempotency_key, performed_by
  ) values (
    p_household_id, v_item_id, 'opening', p_quantity,
    p_unit_id, 'Initial stock', p_idempotency_key, v_user_id
  ) returning id into v_movement_id;

  return query select v_item_id, v_movement_id, p_quantity;
end;
$$;

create or replace function public.apply_inventory_movement(
  p_household_id uuid,
  p_inventory_item_id uuid,
  p_movement_type text,
  p_quantity_delta numeric,
  p_reason text,
  p_idempotency_key uuid
)
returns table(movement_id uuid, current_quantity numeric, replayed boolean)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_user_id uuid := (select auth.uid());
  v_item public.inventory_items%rowtype;
  v_existing public.inventory_movements%rowtype;
  v_movement_id uuid;
  v_new_quantity numeric(14,3);
begin
  if v_user_id is null or not private.is_household_member(p_household_id) then
    raise exception 'Household access denied' using errcode = '42501';
  end if;
  if p_quantity_delta is null or p_quantity_delta = 0 or p_quantity_delta <> round(p_quantity_delta, 3) then
    raise exception 'Movement delta must be non-zero and have at most three decimal places' using errcode = '22023';
  end if;
  if p_movement_type not in ('consumption', 'waste', 'adjustment') then
    raise exception 'Unsupported movement type' using errcode = '22023';
  end if;
  if p_movement_type in ('consumption', 'waste') and p_quantity_delta >= 0 then
    raise exception 'Consumption and waste must decrease stock' using errcode = '22023';
  end if;
  if p_movement_type = 'adjustment' and nullif(trim(p_reason), '') is null then
    raise exception 'Adjustment reason is required' using errcode = '22023';
  end if;

  select * into v_item
  from public.inventory_items i
  where i.id = p_inventory_item_id and i.household_id = p_household_id
  for update;
  if not found then
    raise exception 'Inventory item not found' using errcode = 'P0002';
  end if;

  select * into v_existing
  from public.inventory_movements m
  where m.household_id = p_household_id and m.idempotency_key = p_idempotency_key;
  if found then
    if v_existing.inventory_item_id <> p_inventory_item_id
       or v_existing.movement_type <> p_movement_type
       or v_existing.quantity_delta <> p_quantity_delta then
      raise exception 'Idempotency key was already used for a different operation' using errcode = '22023';
    end if;
    return query select v_existing.id, v_item.quantity, true;
    return;
  end if;

  v_new_quantity := v_item.quantity + p_quantity_delta;
  if v_new_quantity < 0 then
    raise exception 'Insufficient stock; quantity cannot become negative' using errcode = '23514';
  end if;

  insert into public.inventory_movements(
    household_id, inventory_item_id, movement_type, quantity_delta,
    unit_id, reason, idempotency_key, performed_by
  ) values (
    p_household_id, p_inventory_item_id, p_movement_type, p_quantity_delta,
    v_item.unit_id, nullif(trim(p_reason), ''), p_idempotency_key, v_user_id
  ) returning id into v_movement_id;

  update public.inventory_items
  set quantity = v_new_quantity, updated_at = now()
  where id = p_inventory_item_id and household_id = p_household_id;

  return query select v_movement_id, v_new_quantity, false;
end;
$$;

revoke all on function public.create_inventory_item(uuid, uuid, uuid, uuid, numeric, uuid, text, date, text, uuid) from public;
revoke all on function public.apply_inventory_movement(uuid, uuid, text, numeric, text, uuid) from public;
grant execute on function public.create_inventory_item(uuid, uuid, uuid, uuid, numeric, uuid, text, date, text, uuid) to authenticated;
grant execute on function public.apply_inventory_movement(uuid, uuid, text, numeric, text, uuid) to authenticated;

create or replace view public.inventory_expiry_status
with (security_invoker = true)
as
select
  i.id as inventory_item_id,
  i.household_id,
  i.ingredient_id,
  i.product_id,
  i.storage_location_id,
  i.quantity,
  i.unit_id,
  i.expiry_status,
  i.expiry_date,
  case
    when i.quantity <= 0 then 'depleted'
    when i.expiry_status = 'unknown' then 'unknown'
    when i.expiry_status = 'not_applicable' then 'not_applicable'
    when i.expiry_date < (now() at time zone h.timezone)::date then 'expired'
    when i.expiry_date = (now() at time zone h.timezone)::date then 'expires_today'
    when i.expiry_date <= (now() at time zone h.timezone)::date + 3 then 'expiring_soon'
    else 'good'
  end as expiry_state
from public.inventory_items i
join public.households h on h.id = i.household_id;

alter table public.profiles enable row level security;
alter table public.households enable row level security;
alter table public.household_members enable row level security;
alter table public.household_invitations enable row level security;
alter table public.ingredient_categories enable row level security;
alter table public.units enable row level security;
alter table public.ingredients enable row level security;
alter table public.ingredient_aliases enable row level security;
alter table public.products enable row level security;
alter table public.storage_locations enable row level security;
alter table public.household_ingredient_settings enable row level security;
alter table public.inventory_items enable row level security;
alter table public.inventory_movements enable row level security;

create policy profiles_select_own on public.profiles
  for select to authenticated using (id = (select auth.uid()));
create policy profiles_select_household_members on public.profiles
  for select to authenticated using (
    exists (
      select 1 from public.household_members hm
      where hm.user_id = profiles.id
        and private.is_household_member(hm.household_id)
    )
  );
create policy profiles_update_own on public.profiles
  for update to authenticated using (id = (select auth.uid()))
  with check (id = (select auth.uid()));

create policy households_select_member on public.households
  for select to authenticated using (private.is_household_member(id));
create policy households_update_owner on public.households
  for update to authenticated using (private.is_household_owner(id))
  with check (private.is_household_owner(id));

create policy household_members_select_member on public.household_members
  for select to authenticated using (private.is_household_member(household_id));

create policy invitations_select_owner on public.household_invitations
  for select to authenticated using (private.is_household_owner(household_id));

create policy ingredient_categories_read on public.ingredient_categories
  for select to authenticated using (true);
create policy units_read on public.units
  for select to authenticated using (is_active);
create policy ingredients_read on public.ingredients
  for select to authenticated using (is_active);
create policy ingredient_aliases_read on public.ingredient_aliases
  for select to authenticated using (
    exists (select 1 from public.ingredients i where i.id = ingredient_id and i.is_active)
  );
create policy products_read on public.products
  for select to authenticated using (true);

create policy storage_locations_select_member on public.storage_locations
  for select to authenticated using (private.is_household_member(household_id));
create policy storage_locations_insert_member on public.storage_locations
  for insert to authenticated with check (
    private.is_household_member(household_id) and created_by = (select auth.uid())
  );
create policy storage_locations_update_member on public.storage_locations
  for update to authenticated using (private.is_household_member(household_id))
  with check (private.is_household_member(household_id));

create policy household_settings_select_member on public.household_ingredient_settings
  for select to authenticated using (private.is_household_member(household_id));
create policy household_settings_insert_member on public.household_ingredient_settings
  for insert to authenticated with check (private.is_household_member(household_id));
create policy household_settings_update_member on public.household_ingredient_settings
  for update to authenticated using (private.is_household_member(household_id))
  with check (private.is_household_member(household_id));

create policy inventory_items_select_member on public.inventory_items
  for select to authenticated using (private.is_household_member(household_id));
create policy inventory_movements_select_member on public.inventory_movements
  for select to authenticated using (private.is_household_member(household_id));

grant select on public.profiles, public.households, public.household_members,
  public.household_invitations, public.ingredient_categories, public.units,
  public.ingredients, public.ingredient_aliases, public.products,
  public.storage_locations, public.household_ingredient_settings,
  public.inventory_items, public.inventory_movements, public.inventory_expiry_status
to authenticated;
grant update (display_name, avatar_url) on public.profiles to authenticated;
grant update (name, timezone, locale, currency_code) on public.households to authenticated;
grant insert (household_id, name, location_type, sort_order, created_by)
  on public.storage_locations to authenticated;
grant update (name, location_type, sort_order, archived_at)
  on public.storage_locations to authenticated;
grant insert (household_id, ingredient_id, low_stock_threshold, unit_id)
  on public.household_ingredient_settings to authenticated;
grant update (low_stock_threshold, unit_id)
  on public.household_ingredient_settings to authenticated;

revoke insert, update, delete on public.household_members from anon, authenticated;
revoke insert, update, delete on public.household_invitations from anon, authenticated;
revoke insert, update, delete on public.inventory_items from anon, authenticated;
revoke insert, update, delete on public.inventory_movements from anon, authenticated;
revoke insert, update, delete on public.ingredients, public.ingredient_aliases,
  public.ingredient_categories, public.units, public.products from anon, authenticated;


-- Invitation lifecycle: raw tokens are generated by the API and only their SHA-256
-- hashes are stored. The token is returned to the owner once for secure sharing.
create or replace function public.create_household_invitation(
  p_household_id uuid,
  p_email text,
  p_token_hash text,
  p_expires_at timestamptz
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_id uuid;
begin
  if auth.uid() is null or not private.is_household_owner(p_household_id) then
    raise exception 'Owner permission required' using errcode = '42501';
  end if;
  if p_email is null or position('@' in trim(p_email)) < 2
     or p_token_hash is null or char_length(p_token_hash) <> 64
     or p_expires_at <= now() or p_expires_at > now() + interval '7 days' then
    raise exception 'Invalid invitation details' using errcode = '22023';
  end if;
  insert into public.household_invitations(
    household_id, email, token_hash, invited_by, expires_at
  ) values (
    p_household_id, lower(trim(p_email)), p_token_hash, auth.uid(), p_expires_at
  )
  returning id into v_id;
  return v_id;
end;
$$;

create or replace function public.accept_household_invitation(p_token_hash text)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_user_id uuid := auth.uid();
  v_email text := lower(trim(coalesce(auth.jwt() ->> 'email', '')));
  v_invitation public.household_invitations%rowtype;
begin
  if v_user_id is null or v_email = '' then
    raise exception 'Authenticated email required' using errcode = '28000';
  end if;
  select * into v_invitation
  from public.household_invitations i
  where i.token_hash = p_token_hash
    and i.email = v_email
    and i.accepted_at is null
    and i.revoked_at is null
    and i.expires_at > now()
  for update;
  if not found then
    raise exception 'Invitation is invalid, expired, revoked, or belongs to another email'
      using errcode = '22023';
  end if;

  insert into public.household_members(household_id, user_id, role)
  values (v_invitation.household_id, v_user_id, 'member')
  on conflict (household_id, user_id) do nothing;

  update public.household_invitations
  set accepted_at = now()
  where id = v_invitation.id;

  return v_invitation.household_id;
end;
$$;

create or replace function public.remove_household_member(
  p_household_id uuid,
  p_member_id uuid
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_role text;
  v_owner_count integer;
begin
  if auth.uid() is null or not private.is_household_owner(p_household_id) then
    raise exception 'Owner permission required' using errcode = '42501';
  end if;
  perform 1 from public.households where id = p_household_id for update;
  if not found then
    raise exception 'Household not found' using errcode = 'P0002';
  end if;
  select role into v_role
  from public.household_members
  where id = p_member_id and household_id = p_household_id
  for update;
  if not found then
    raise exception 'Household member not found' using errcode = 'P0002';
  end if;
  if v_role = 'owner' then
    select count(*) into v_owner_count
    from public.household_members
    where household_id = p_household_id and role = 'owner';
    if v_owner_count <= 1 then
      raise exception 'The last household owner cannot be removed' using errcode = '23514';
    end if;
  end if;
  delete from public.household_members
  where id = p_member_id and household_id = p_household_id;
end;
$$;

create or replace view public.inventory_low_stock_status
with (security_invoker = true)
as
select
  s.household_id,
  s.ingredient_id,
  i.canonical_name,
  s.low_stock_threshold,
  threshold_unit.code as threshold_unit_code,
  s.low_stock_threshold * threshold_unit.to_base_factor as threshold_base_quantity,
  coalesce(
    sum(batch.quantity * batch_unit.to_base_factor) filter (
      where batch.quantity > 0
        and (
          batch.expiry_status <> 'known'
          or batch.expiry_date >= (now() at time zone h.timezone)::date
        )
    ),
    0
  ) as usable_base_quantity,
  coalesce(
    sum(batch.quantity * batch_unit.to_base_factor) filter (
      where batch.quantity > 0
        and (
          batch.expiry_status <> 'known'
          or batch.expiry_date >= (now() at time zone h.timezone)::date
        )
    ),
    0
  ) <= s.low_stock_threshold * threshold_unit.to_base_factor as is_low_stock
from public.household_ingredient_settings s
join public.households h on h.id = s.household_id
join public.ingredients i on i.id = s.ingredient_id
join public.units threshold_unit on threshold_unit.id = s.unit_id
left join public.inventory_items batch
  on batch.household_id = s.household_id and batch.ingredient_id = s.ingredient_id
left join public.units batch_unit on batch_unit.id = batch.unit_id
group by
  s.household_id, s.ingredient_id, i.canonical_name,
  s.low_stock_threshold, threshold_unit.code, threshold_unit.to_base_factor;

create or replace function private.validate_household_ingredient_setting()
returns trigger
language plpgsql
set search_path = ''
as $$
declare
  v_expected_dimension text;
  v_actual_dimension text;
begin
  select u.dimension into v_expected_dimension
  from public.ingredients i
  join public.units u on u.id = i.default_unit_id
  where i.id = new.ingredient_id;

  select dimension into v_actual_dimension
  from public.units where id = new.unit_id and is_active;

  if v_expected_dimension is null or v_actual_dimension is null
     or v_expected_dimension <> v_actual_dimension then
    raise exception 'Threshold unit is incompatible with the ingredient'
      using errcode = '22023';
  end if;
  return new;
end;
$$;

drop trigger if exists validate_household_ingredient_setting on public.household_ingredient_settings;
create trigger validate_household_ingredient_setting
  before insert or update of ingredient_id, unit_id
  on public.household_ingredient_settings
  for each row execute function private.validate_household_ingredient_setting();

create or replace function private.prevent_archive_location_with_stock()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if old.archived_at is null and new.archived_at is not null
     and exists (
       select 1 from public.inventory_items i
       where i.storage_location_id = old.id
         and i.household_id = old.household_id
         and i.quantity > 0
     ) then
    raise exception 'Move or consume active stock before archiving this location'
      using errcode = '23514';
  end if;
  return new;
end;
$$;

drop trigger if exists prevent_archive_location_with_stock on public.storage_locations;
create trigger prevent_archive_location_with_stock
  before update of archived_at on public.storage_locations
  for each row execute function private.prevent_archive_location_with_stock();

revoke all on function public.create_household_invitation(uuid, text, text, timestamptz) from public;
revoke all on function public.accept_household_invitation(text) from public;
revoke all on function public.remove_household_member(uuid, uuid) from public;
grant execute on function public.create_household_invitation(uuid, text, text, timestamptz) to authenticated;
grant execute on function public.accept_household_invitation(text) to authenticated;
grant execute on function public.remove_household_member(uuid, uuid) to authenticated;

grant select on public.inventory_low_stock_status to authenticated;


create or replace function public.revoke_household_invitation(
  p_household_id uuid,
  p_invitation_id uuid
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null or not private.is_household_owner(p_household_id) then
    raise exception 'Owner permission required' using errcode = '42501';
  end if;
  update public.household_invitations
  set revoked_at = now()
  where id = p_invitation_id
    and household_id = p_household_id
    and accepted_at is null
    and revoked_at is null;
  if not found then
    raise exception 'Pending invitation not found' using errcode = 'P0002';
  end if;
end;
$$;

revoke all on function public.revoke_household_invitation(uuid, uuid) from public;
grant execute on function public.revoke_household_invitation(uuid, uuid) to authenticated;


-- Prevent multiple simultaneously pending invitations to the same email.
create unique index if not exists household_invitations_one_pending_email_uq
  on public.household_invitations(household_id, email)
  where accepted_at is null and revoked_at is null;

-- Keep updated_at consistent for direct, RLS-protected updates.
drop trigger if exists profiles_set_updated_at on public.profiles;
create trigger profiles_set_updated_at before update on public.profiles
  for each row execute function private.set_updated_at();
drop trigger if exists households_set_updated_at on public.households;
create trigger households_set_updated_at before update on public.households
  for each row execute function private.set_updated_at();
drop trigger if exists ingredients_set_updated_at on public.ingredients;
create trigger ingredients_set_updated_at before update on public.ingredients
  for each row execute function private.set_updated_at();
drop trigger if exists products_set_updated_at on public.products;
create trigger products_set_updated_at before update on public.products
  for each row execute function private.set_updated_at();
drop trigger if exists storage_locations_set_updated_at on public.storage_locations;
create trigger storage_locations_set_updated_at before update on public.storage_locations
  for each row execute function private.set_updated_at();
drop trigger if exists household_settings_set_updated_at on public.household_ingredient_settings;
create trigger household_settings_set_updated_at before update on public.household_ingredient_settings
  for each row execute function private.set_updated_at();
drop trigger if exists inventory_items_set_updated_at on public.inventory_items;
create trigger inventory_items_set_updated_at before update on public.inventory_items
  for each row execute function private.set_updated_at();

-- Trusted backend cache writer; this role is never exposed to clients.
grant select, insert, update on public.products to service_role;


create or replace function private.validate_household_preferences()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if not exists (
    select 1 from pg_catalog.pg_timezone_names where name = new.timezone
  ) then
    raise exception 'Invalid household timezone' using errcode = '22023';
  end if;
  if new.locale is null or nullif(trim(new.locale), '') is null then
    raise exception 'Household locale cannot be empty' using errcode = '22023';
  end if;
  return new;
end;
$$;

drop trigger if exists validate_household_preferences on public.households;
create trigger validate_household_preferences
  before insert or update of timezone, locale
  on public.households
  for each row execute function private.validate_household_preferences();
