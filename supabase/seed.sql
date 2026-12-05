-- Small, manually curated starter catalogue for KitchenOS v0.1.
-- Original seed records; expand through reviewed, provenance-aware imports.
with seed(canonical_name, category_slug, unit_code) as (
  values
    ('Rice', 'grains-cereals', 'g'),
    ('Wheat flour', 'grains-cereals', 'g'),
    ('Oats', 'grains-cereals', 'g'),
    ('Poha', 'grains-cereals', 'g'),
    ('Toor dal', 'pulses-legumes', 'g'),
    ('Moong dal', 'pulses-legumes', 'g'),
    ('Masoor dal', 'pulses-legumes', 'g'),
    ('Urad dal', 'pulses-legumes', 'g'),
    ('Chickpeas', 'pulses-legumes', 'g'),
    ('Kidney beans', 'pulses-legumes', 'g'),
    ('Onion', 'vegetables', 'g'),
    ('Tomato', 'vegetables', 'g'),
    ('Potato', 'vegetables', 'g'),
    ('Carrot', 'vegetables', 'g'),
    ('Cucumber', 'vegetables', 'g'),
    ('Spinach', 'vegetables', 'g'),
    ('Coriander leaves', 'vegetables', 'g'),
    ('Green chilli', 'vegetables', 'g'),
    ('Garlic', 'vegetables', 'g'),
    ('Ginger', 'vegetables', 'g'),
    ('Lemon', 'fruits', 'each'),
    ('Banana', 'fruits', 'each'),
    ('Apple', 'fruits', 'each'),
    ('Milk', 'dairy', 'ml'),
    ('Curd', 'dairy', 'g'),
    ('Paneer', 'dairy', 'g'),
    ('Egg', 'other', 'each'),
    ('Chicken', 'meat-seafood', 'g'),
    ('Fish', 'meat-seafood', 'g'),
    ('Cooking oil', 'other', 'ml'),
    ('Salt', 'spices-seasonings', 'g'),
    ('Sugar', 'other', 'g'),
    ('Turmeric powder', 'spices-seasonings', 'g'),
    ('Cumin seeds', 'spices-seasonings', 'g'),
    ('Red chilli powder', 'spices-seasonings', 'g'),
    ('Coriander powder', 'spices-seasonings', 'g'),
    ('Garam masala', 'spices-seasonings', 'g'),
    ('Tea', 'beverages', 'g'),
    ('Coffee', 'beverages', 'g'),
    ('Bread', 'bakery', 'g')
)
insert into public.ingredients(canonical_name, category_id, default_unit_id, source_name)
select s.canonical_name, c.id, u.id, 'KitchenOS curated seed'
from seed s
join public.ingredient_categories c on c.slug = s.category_slug
join public.units u on u.code = s.unit_code
on conflict (canonical_name) do nothing;

with aliases(canonical_name, alias, locale) as (
  values
    ('Wheat flour', 'Atta', 'en-IN'),
    ('Wheat flour', 'Chapati flour', 'en-IN'),
    ('Toor dal', 'Arhar dal', 'en-IN'),
    ('Moong dal', 'Mung dal', 'en-IN'),
    ('Chickpeas', 'Chana', 'en-IN'),
    ('Kidney beans', 'Rajma', 'en-IN'),
    ('Coriander leaves', 'Cilantro', 'en'),
    ('Curd', 'Yogurt', 'en'),
    ('Cooking oil', 'Vegetable oil', 'en')
)
insert into public.ingredient_aliases(ingredient_id, alias, normalized_alias, locale)
select i.id, a.alias, lower(trim(a.alias)), a.locale
from aliases a
join public.ingredients i on i.canonical_name = a.canonical_name
on conflict (locale, normalized_alias) do nothing;
