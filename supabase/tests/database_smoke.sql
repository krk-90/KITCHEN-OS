-- PostgreSQL integration smoke tests for KitchenOS v0.1.
-- Run as the database owner after schema.sql and seed.sql have been applied.

insert into auth.users(id, email) values
  ('11111111-1111-4111-8111-111111111111', 'owner@example.com'),
  ('22222222-2222-4222-8222-222222222222', 'member@example.com'),
  ('33333333-3333-4333-8333-333333333333', 'outsider@example.com')
on conflict (id) do nothing;

set role authenticated;
select set_config('request.jwt.claim.sub', '11111111-1111-4111-8111-111111111111', false);
select set_config('request.jwt.claims', '{"sub":"11111111-1111-4111-8111-111111111111","email":"owner@example.com"}', false);

select public.create_household('CI Household', 'Asia/Kolkata', 'en-IN', 'INR') as household_id \gset
select set_config('test.household_id', :'household_id', false);
do $$
begin
  if (select count(*) from public.storage_locations
      where household_id = current_setting('test.household_id')::uuid) <> 3 then
    raise exception 'Household creation did not create exactly three default locations';
  end if;
  if (select count(*) from public.household_members
      where household_id = current_setting('test.household_id')::uuid and role = 'owner') <> 1 then
    raise exception 'Household creation did not create exactly one owner';
  end if;
end;
$$;

do $$
declare
  v_ingredient uuid;
  v_unit uuid;
  v_location uuid;
  v_item uuid;
  v_replay_item uuid;
  v_movement uuid;
  v_replay_movement uuid;
  v_quantity numeric;
  v_replayed boolean;
  v_expiry_state text;
  v_low_stock boolean;
  v_owner_member uuid;
begin
  select id into v_ingredient from public.ingredients where canonical_name = 'Rice';
  select id into v_unit from public.units where code = 'g';
  select id into v_location from public.storage_locations
  where household_id = current_setting('test.household_id')::uuid and name = 'Pantry';

  select inventory_item_id into v_item
  from public.create_inventory_item(
    current_setting('test.household_id')::uuid, v_ingredient, null, v_location, 100, v_unit,
    'known', current_date + 2, 'CI stock',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
  );

  select inventory_item_id into v_replay_item
  from public.create_inventory_item(
    current_setting('test.household_id')::uuid, v_ingredient, null, v_location, 100, v_unit,
    'known', current_date + 2, 'CI stock',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
  );
  if v_item <> v_replay_item then
    raise exception 'Inventory creation idempotency failed';
  end if;

  select movement_id, current_quantity, replayed
  into v_movement, v_quantity, v_replayed
  from public.apply_inventory_movement(
    current_setting('test.household_id')::uuid, v_item, 'consumption', -20, 'CI consume',
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
  );
  if v_quantity <> 80 or v_replayed then
    raise exception 'Initial inventory movement failed';
  end if;

  select movement_id, current_quantity, replayed
  into v_replay_movement, v_quantity, v_replayed
  from public.apply_inventory_movement(
    current_setting('test.household_id')::uuid, v_item, 'consumption', -20, 'CI consume',
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
  );
  if v_replay_movement <> v_movement or v_quantity <> 80 or not v_replayed then
    raise exception 'Inventory movement idempotency failed';
  end if;

  begin
    perform * from public.apply_inventory_movement(
      current_setting('test.household_id')::uuid, v_item, 'consumption', -100, 'Overdraw',
      'cccccccc-cccc-4ccc-8ccc-cccccccccccc'
    );
    raise exception 'Expected overdraw rejection';
  exception when check_violation then
    null;
  end;

  insert into public.household_ingredient_settings(
    household_id, ingredient_id, low_stock_threshold, unit_id
  ) values (current_setting('test.household_id')::uuid, v_ingredient, 90, v_unit);

  select is_low_stock into v_low_stock
  from public.inventory_low_stock_status
  where household_id = current_setting('test.household_id')::uuid and ingredient_id = v_ingredient;
  if not v_low_stock then
    raise exception 'Low-stock calculation failed';
  end if;

  select expiry_state into v_expiry_state
  from public.inventory_expiry_status
  where household_id = current_setting('test.household_id')::uuid and inventory_item_id = v_item;
  if v_expiry_state <> 'expiring_soon' then
    raise exception 'Household-local expiry calculation failed: %', v_expiry_state;
  end if;

  perform public.create_household_invitation(
    current_setting('test.household_id')::uuid, 'member@example.com', repeat('a', 64), now() + interval '1 day'
  );

  select id into v_owner_member from public.household_members
  where household_id = current_setting('test.household_id')::uuid and user_id = auth.uid() and role = 'owner';
  begin
    perform public.remove_household_member(current_setting('test.household_id')::uuid, v_owner_member);
    raise exception 'Expected last-owner protection';
  exception when check_violation then
    null;
  end;
end;
$$;

select set_config('request.jwt.claim.sub', '22222222-2222-4222-8222-222222222222', false);
select set_config('request.jwt.claims', '{"sub":"22222222-2222-4222-8222-222222222222","email":"member@example.com"}', false);
select public.accept_household_invitation(repeat('a', 64));

select set_config('request.jwt.claim.sub', '33333333-3333-4333-8333-333333333333', false);
select set_config('request.jwt.claims', '{"sub":"33333333-3333-4333-8333-333333333333","email":"outsider@example.com"}', false);
do $$
begin
  if exists (select 1 from public.households where name = 'CI Household') then
    raise exception 'Cross-household RLS isolation failed';
  end if;
end;
$$;

reset role;
