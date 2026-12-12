-- Pharmacy Hub v4 pilot: dedicated, invitation-only catalog.
-- DRAFT: review existing schema and run authorization tests before applying.
-- No existing tables are altered. No user is automatically an administrator.
begin;
create schema phub_v4_private;
revoke all on schema phub_v4_private from public, anon, authenticated;
create table public.phub_v4_members (
  user_id uuid primary key references auth.users(id) on delete cascade,
  role text not null check (role in ('admin','viewer')),
  enabled boolean not null default false,
  created_at timestamptz not null default now()
);
create table public.phub_v4_master (
  id text primary key check (id='main'),
  revision bigint not null check (revision>0),
  document jsonb not null check (
    jsonb_typeof(document)='object' and
    document ?& array['version','settings','products','sources','prices'] and
    document->>'version'='3' and
    jsonb_typeof(document->'settings')='object' and
    jsonb_typeof(document->'products')='array' and
    jsonb_typeof(document->'sources')='array' and
    jsonb_typeof(document->'prices')='array'
  ),
  updated_at timestamptz not null default now(),
  updated_by uuid
);
create table public.phub_v4_staff_catalog (
  id text primary key check (id='main'),
  revision bigint not null,
  document jsonb not null,
  updated_at timestamptz not null
);
create table public.phub_v4_history (
  revision bigint primary key,
  document jsonb not null,
  changed_at timestamptz not null,
  changed_by uuid
);
alter table public.phub_v4_members enable row level security;
alter table public.phub_v4_master enable row level security;
alter table public.phub_v4_staff_catalog enable row level security;
alter table public.phub_v4_history enable row level security;
revoke all on public.phub_v4_members,public.phub_v4_master,public.phub_v4_staff_catalog,public.phub_v4_history from public,anon,authenticated;
grant select on public.phub_v4_members,public.phub_v4_master,public.phub_v4_staff_catalog,public.phub_v4_history to authenticated;
grant update (revision,document) on public.phub_v4_master to authenticated;
create policy own_membership on public.phub_v4_members for select to authenticated
  using (user_id=(select auth.uid()));
create policy staff_read on public.phub_v4_staff_catalog for select to authenticated
  using (exists (select 1 from public.phub_v4_members m where m.user_id=(select auth.uid()) and m.enabled));
create policy admin_master_read on public.phub_v4_master for select to authenticated
  using (exists (select 1 from public.phub_v4_members m where m.user_id=(select auth.uid()) and m.enabled and m.role='admin'));
create policy admin_master_update on public.phub_v4_master for update to authenticated
  using (exists (select 1 from public.phub_v4_members m where m.user_id=(select auth.uid()) and m.enabled and m.role='admin'))
  with check (exists (select 1 from public.phub_v4_members m where m.user_id=(select auth.uid()) and m.enabled and m.role='admin'));
create policy admin_history_read on public.phub_v4_history for select to authenticated
  using (exists (select 1 from public.phub_v4_members m where m.user_id=(select auth.uid()) and m.enabled and m.role='admin'));

-- No client grants allow account changes, direct history writes or staff catalog writes.
create function phub_v4_private.validate_revision() returns trigger
language plpgsql security invoker set search_path='' as $$
begin
  if auth.uid() is null or not exists (select 1 from public.phub_v4_members m where m.user_id=auth.uid() and m.enabled and m.role='admin') then
    raise exception 'Administrator required';
  end if;
  if new.revision<>old.revision+1 then raise exception 'Revision conflict'; end if;
  if pg_column_size(new.document)>8000000 then raise exception 'Catalog exceeds pilot size limit'; end if;
  if jsonb_array_length(new.document->'products')>30000 or jsonb_array_length(new.document->'prices')>300000 then raise exception 'Catalog too large'; end if;
  if exists (select 1 from jsonb_array_elements(new.document->'products') p where coalesce(p->>'id','') !~ '^[A-Za-z0-9_-]{1,100}
  return new;
end $$;
revoke all on function phub_v4_private.validate_revision() from public,anon,authenticated;
create trigger phub_v4_validate before update on public.phub_v4_master
for each row execute function phub_v4_private.validate_revision();

-- Internal trigger, not a callable API. Admin-only change authorization verified again.
-- Only the initial trusted database-owner insert can publish without an auth user.
create function phub_v4_private.publish_revision() returns trigger
language plpgsql security definer set search_path='' as $$
declare staff_doc jsonb;
begin
  if TG_OP='UPDATE' and (auth.uid() is null or not exists (
    select 1 from public.phub_v4_members m where m.user_id=auth.uid() and m.enabled and m.role='admin'
  )) then raise exception 'Administrator required'; end if;
  staff_doc=jsonb_build_object(
    'app','Pharmacy Price Hub','version',3,
    'settings',jsonb_build_object('name',coalesce(new.document#>>'{settings,name}','Pharmacy Hub'),'lang','en','lastBackup',''),
    'products',coalesce((select jsonb_agg(p-'notes') from jsonb_array_elements(new.document->'products') p where coalesce(p->>'archived','false')='false'),'[]'::jsonb),
    'sources',coalesce((select jsonb_agg(s) from jsonb_array_elements(new.document->'sources') s where s->>'id' in ('own','legacy')),'[]'::jsonb),
    'prices',coalesce((select jsonb_agg(q-'notes') from jsonb_array_elements(new.document->'prices') q
      where q->>'type'='sale' and q->>'source_id' in ('own','legacy')
      and exists (select 1 from jsonb_array_elements(new.document->'products') p where p->>'id'=q->>'product_id' and coalesce(p->>'archived','false')='false')),'[]'::jsonb)
  );
  insert into public.phub_v4_staff_catalog(id,revision,document,updated_at)
    values(new.id,new.revision,staff_doc,new.updated_at)
    on conflict (id) do update set revision=excluded.revision,document=excluded.document,updated_at=excluded.updated_at;
  insert into public.phub_v4_history(revision,document,changed_at,changed_by)
    values(new.revision,new.document,new.updated_at,new.updated_by);
  return new;
end $$;
revoke all on function phub_v4_private.publish_revision() from public,anon,authenticated;
create trigger phub_v4_publish after insert or update on public.phub_v4_master
for each row execute function phub_v4_private.publish_revision();
commit;
 or length(btrim(coalesce(p->>'brand',''))) not between 1 and 160) then raise exception 'Invalid product'; end if;
  if exists (select 1 from jsonb_array_elements(new.document->'products') p group by p->>'id' having count(*)>1) then raise exception 'Duplicate product ID'; end if;
  if exists (select 1 from jsonb_array_elements(new.document->'sources') s where coalesce(s->>'id','') !~ '^[A-Za-z0-9_-]{1,100}
  return new;
end $$;
revoke all on function phub_v4_private.validate_revision() from public,anon,authenticated;
create trigger phub_v4_validate before update on public.phub_v4_master
for each row execute function phub_v4_private.validate_revision();

-- Internal trigger, not a callable API. Admin-only change authorization verified again.
-- Only the initial trusted database-owner insert can publish without an auth user.
create function phub_v4_private.publish_revision() returns trigger
language plpgsql security definer set search_path='' as $$
declare staff_doc jsonb;
begin
  if TG_OP='UPDATE' and (auth.uid() is null or not exists (
    select 1 from public.phub_v4_members m where m.user_id=auth.uid() and m.enabled and m.role='admin'
  )) then raise exception 'Administrator required'; end if;
  staff_doc=jsonb_build_object(
    'app','Pharmacy Price Hub','version',3,
    'settings',jsonb_build_object('name',coalesce(new.document#>>'{settings,name}','Pharmacy Hub'),'lang','en','lastBackup',''),
    'products',coalesce((select jsonb_agg(p-'notes') from jsonb_array_elements(new.document->'products') p where coalesce(p->>'archived','false')='false'),'[]'::jsonb),
    'sources',coalesce((select jsonb_agg(s) from jsonb_array_elements(new.document->'sources') s where s->>'id' in ('own','legacy')),'[]'::jsonb),
    'prices',coalesce((select jsonb_agg(q-'notes') from jsonb_array_elements(new.document->'prices') q
      where q->>'type'='sale' and q->>'source_id' in ('own','legacy')
      and exists (select 1 from jsonb_array_elements(new.document->'products') p where p->>'id'=q->>'product_id' and coalesce(p->>'archived','false')='false')),'[]'::jsonb)
  );
  insert into public.phub_v4_staff_catalog(id,revision,document,updated_at)
    values(new.id,new.revision,staff_doc,new.updated_at)
    on conflict (id) do update set revision=excluded.revision,document=excluded.document,updated_at=excluded.updated_at;
  insert into public.phub_v4_history(revision,document,changed_at,changed_by)
    values(new.revision,new.document,new.updated_at,new.updated_by);
  return new;
end $$;
revoke all on function phub_v4_private.publish_revision() from public,anon,authenticated;
create trigger phub_v4_publish after insert or update on public.phub_v4_master
for each row execute function phub_v4_private.publish_revision();
commit;
 or length(btrim(coalesce(s->>'name',''))) not between 1 and 120) then raise exception 'Invalid source'; end if;
  if exists (select 1 from jsonb_array_elements(new.document->'sources') s group by s->>'id' having count(*)>1) then raise exception 'Duplicate source ID'; end if;
  if exists (select 1 from jsonb_array_elements(new.document->'prices') q where coalesce(q->>'id','') !~ '^[A-Za-z0-9_-]{1,100}
  return new;
end $$;
revoke all on function phub_v4_private.validate_revision() from public,anon,authenticated;
create trigger phub_v4_validate before update on public.phub_v4_master
for each row execute function phub_v4_private.validate_revision();

-- Internal trigger, not a callable API. Admin-only change authorization verified again.
-- Only the initial trusted database-owner insert can publish without an auth user.
create function phub_v4_private.publish_revision() returns trigger
language plpgsql security definer set search_path='' as $$
declare staff_doc jsonb;
begin
  if TG_OP='UPDATE' and (auth.uid() is null or not exists (
    select 1 from public.phub_v4_members m where m.user_id=auth.uid() and m.enabled and m.role='admin'
  )) then raise exception 'Administrator required'; end if;
  staff_doc=jsonb_build_object(
    'app','Pharmacy Price Hub','version',3,
    'settings',jsonb_build_object('name',coalesce(new.document#>>'{settings,name}','Pharmacy Hub'),'lang','en','lastBackup',''),
    'products',coalesce((select jsonb_agg(p-'notes') from jsonb_array_elements(new.document->'products') p where coalesce(p->>'archived','false')='false'),'[]'::jsonb),
    'sources',coalesce((select jsonb_agg(s) from jsonb_array_elements(new.document->'sources') s where s->>'id' in ('own','legacy')),'[]'::jsonb),
    'prices',coalesce((select jsonb_agg(q-'notes') from jsonb_array_elements(new.document->'prices') q
      where q->>'type'='sale' and q->>'source_id' in ('own','legacy')
      and exists (select 1 from jsonb_array_elements(new.document->'products') p where p->>'id'=q->>'product_id' and coalesce(p->>'archived','false')='false')),'[]'::jsonb)
  );
  insert into public.phub_v4_staff_catalog(id,revision,document,updated_at)
    values(new.id,new.revision,staff_doc,new.updated_at)
    on conflict (id) do update set revision=excluded.revision,document=excluded.document,updated_at=excluded.updated_at;
  insert into public.phub_v4_history(revision,document,changed_at,changed_by)
    values(new.revision,new.document,new.updated_at,new.updated_by);
  return new;
end $$;
revoke all on function phub_v4_private.publish_revision() from public,anon,authenticated;
create trigger phub_v4_publish after insert or update on public.phub_v4_master
for each row execute function phub_v4_private.publish_revision();
commit;
 or coalesce(q->>'type','') not in ('sale','purchase') or jsonb_typeof(q->'value') is distinct from 'number' or coalesce(q->>'date','') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}
  return new;
end $$;
revoke all on function phub_v4_private.validate_revision() from public,anon,authenticated;
create trigger phub_v4_validate before update on public.phub_v4_master
for each row execute function phub_v4_private.validate_revision();

-- Internal trigger, not a callable API. Admin-only change authorization verified again.
-- Only the initial trusted database-owner insert can publish without an auth user.
create function phub_v4_private.publish_revision() returns trigger
language plpgsql security definer set search_path='' as $$
declare staff_doc jsonb;
begin
  if TG_OP='UPDATE' and (auth.uid() is null or not exists (
    select 1 from public.phub_v4_members m where m.user_id=auth.uid() and m.enabled and m.role='admin'
  )) then raise exception 'Administrator required'; end if;
  staff_doc=jsonb_build_object(
    'app','Pharmacy Price Hub','version',3,
    'settings',jsonb_build_object('name',coalesce(new.document#>>'{settings,name}','Pharmacy Hub'),'lang','en','lastBackup',''),
    'products',coalesce((select jsonb_agg(p-'notes') from jsonb_array_elements(new.document->'products') p where coalesce(p->>'archived','false')='false'),'[]'::jsonb),
    'sources',coalesce((select jsonb_agg(s) from jsonb_array_elements(new.document->'sources') s where s->>'id' in ('own','legacy')),'[]'::jsonb),
    'prices',coalesce((select jsonb_agg(q-'notes') from jsonb_array_elements(new.document->'prices') q
      where q->>'type'='sale' and q->>'source_id' in ('own','legacy')
      and exists (select 1 from jsonb_array_elements(new.document->'products') p where p->>'id'=q->>'product_id' and coalesce(p->>'archived','false')='false')),'[]'::jsonb)
  );
  insert into public.phub_v4_staff_catalog(id,revision,document,updated_at)
    values(new.id,new.revision,staff_doc,new.updated_at)
    on conflict (id) do update set revision=excluded.revision,document=excluded.document,updated_at=excluded.updated_at;
  insert into public.phub_v4_history(revision,document,changed_at,changed_by)
    values(new.revision,new.document,new.updated_at,new.updated_by);
  return new;
end $$;
revoke all on function phub_v4_private.publish_revision() from public,anon,authenticated;
create trigger phub_v4_publish after insert or update on public.phub_v4_master
for each row execute function phub_v4_private.publish_revision();
commit;

    or not exists (select 1 from jsonb_array_elements(new.document->'products') p where p->>'id'=q->>'product_id')
    or not exists (select 1 from jsonb_array_elements(new.document->'sources') s where s->>'id'=q->>'source_id')) then raise exception 'Invalid price record'; end if;
  if exists (select 1 from jsonb_array_elements(new.document->'prices') q where (q->>'value')::numeric<0 or (q->>'value')::numeric>1000000000 or ((q->>'value')::numeric=0 and coalesce(q->>'verified','false')='true') or (q->>'date')::date>current_date) then raise exception 'Invalid price or date'; end if;
  if exists (select 1 from jsonb_array_elements(new.document->'prices') q group by q->>'id' having count(*)>1) then raise exception 'Duplicate price ID'; end if;
  new.updated_at=now(); new.updated_by=auth.uid();
  return new;
end $$;
revoke all on function phub_v4_private.validate_revision() from public,anon,authenticated;
create trigger phub_v4_validate before update on public.phub_v4_master
for each row execute function phub_v4_private.validate_revision();

-- Internal trigger, not a callable API. Admin-only change authorization verified again.
-- Only the initial trusted database-owner insert can publish without an auth user.
create function phub_v4_private.publish_revision() returns trigger
language plpgsql security definer set search_path='' as $$
declare staff_doc jsonb;
begin
  if TG_OP='UPDATE' and (auth.uid() is null or not exists (
    select 1 from public.phub_v4_members m where m.user_id=auth.uid() and m.enabled and m.role='admin'
  )) then raise exception 'Administrator required'; end if;
  staff_doc=jsonb_build_object(
    'app','Pharmacy Price Hub','version',3,
    'settings',jsonb_build_object('name',coalesce(new.document#>>'{settings,name}','Pharmacy Hub'),'lang','en','lastBackup',''),
    'products',coalesce((select jsonb_agg(p-'notes') from jsonb_array_elements(new.document->'products') p where coalesce(p->>'archived','false')='false'),'[]'::jsonb),
    'sources',coalesce((select jsonb_agg(s) from jsonb_array_elements(new.document->'sources') s where s->>'id' in ('own','legacy')),'[]'::jsonb),
    'prices',coalesce((select jsonb_agg(q-'notes') from jsonb_array_elements(new.document->'prices') q
      where q->>'type'='sale' and q->>'source_id' in ('own','legacy')
      and exists (select 1 from jsonb_array_elements(new.document->'products') p where p->>'id'=q->>'product_id' and coalesce(p->>'archived','false')='false')),'[]'::jsonb)
  );
  insert into public.phub_v4_staff_catalog(id,revision,document,updated_at)
    values(new.id,new.revision,staff_doc,new.updated_at)
    on conflict (id) do update set revision=excluded.revision,document=excluded.document,updated_at=excluded.updated_at;
  insert into public.phub_v4_history(revision,document,changed_at,changed_by)
    values(new.revision,new.document,new.updated_at,new.updated_by);
  return new;
end $$;
revoke all on function phub_v4_private.publish_revision() from public,anon,authenticated;
create trigger phub_v4_publish after insert or update on public.phub_v4_master
for each row execute function phub_v4_private.publish_revision();
commit;
