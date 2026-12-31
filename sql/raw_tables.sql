create schema if not exists raw;

-- Schemas of dbt. Its first tasks run in parallel and would all try to create them.
create schema if not exists seeds;
create schema if not exists staging;
create schema if not exists intermediate;
create schema if not exists marts;

-- What the portal listed at the time of a run. Shows renamed, moved and removed files.
create table if not exists raw.resources (
    run_at       timestamptz not null,
    resource_id  text not null,
    dataset_id   text not null,
    publisher    text not null,
    title        text not null,
    url          text not null,
    primary key (run_at, resource_id)
);

-- One row per attempt to download a file, also when it failed or nothing changed.
create table if not exists raw.fetches (
    run_at         timestamptz not null,
    resource_id    text not null,
    outcome        text not null check (outcome in ('new', 'unchanged', 'failed')),
    detail         text,
    sha256         text,
    bytes          bigint,
    etag           text,
    last_modified  text,
    landing_key    text,
    primary key (run_at, resource_id)
);

-- One row per different version of a file.
create table if not exists raw.files (
    resource_id         text not null,
    sha256              text not null,
    landing_key         text not null,
    first_seen_at       timestamptz not null,
    is_price_list       boolean not null,
    problem             text,
    encoding            text,
    delimiter           text,
    header              text[],
    header_is_standard  boolean,
    nul_characters      integer,
    row_count           integer,
    malformed_count     integer,
    loaded_at           timestamptz not null default now(),
    primary key (resource_id, sha256)
);

-- Only the newest version of every file. Older versions are in the landing zone.
create table if not exists raw.price_rows (
    resource_id     text not null,
    sha256          text not null,
    row_number      integer not null,
    category        text, category_name  text, product_name   text, brand         text,
    barcode         text, unit           text, store_format   text, list_date     text,
    regular_price   text, unit_price     text, discount_price text, discount_start text,
    discount_end    text, vat_rate       text, list_type      text,
    primary key (resource_id, row_number)
);

create table if not exists raw.malformed_rows (
    resource_id  text not null,
    sha256       text not null,
    row_number   integer not null,
    field_count  integer not null,
    content      text not null,
    primary key (resource_id, row_number)
);

-- Hash of every list in every version of a file. See price_file.fingerprints.
create table if not exists raw.list_fingerprints (
    resource_id    text not null,
    sha256         text not null,
    store_format   text not null,
    list_type      text not null,
    list_date      text not null,
    row_count      integer not null,
    fingerprint    text not null,
    first_seen_at  timestamptz not null,
    primary key (resource_id, sha256, store_format, list_type, list_date)
);
