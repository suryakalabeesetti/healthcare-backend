from django.db import migrations

# Corrective migration (Phase 8 DB security audit): the earlier lock-down
# migrations (accounts/0002, patients/0002, doctors/0002, mappings/0002)
# revoked anon/authenticated privileges on the TABLES themselves, but never
# touched the sequences backing each table's auto-incrementing primary key.
# Supabase grants its "anon"/"authenticated" Data API roles default
# privileges on every new object created in the "public" schema, including
# sequences — confirmed by direct inspection (relacl) to still include
# USAGE/SELECT/UPDATE for anon and authenticated on every app and Django
# sequence. USAGE lets those roles call nextval()/currval() (leaking
# approximate row counts), and UPDATE lets them call setval() (letting them
# corrupt the id counter). This has no effect on the Django/Supabase "owner"
# role our app actually connects as.
#
# This does not edit any previously applied migration; it is a new,
# additive corrective step, deliberately scoped to the same categories of
# privilege the earlier migrations already revoked (no unrelated
# privileges are touched). No broad "EXCEPTION WHEN OTHERS" here: role
# existence is checked explicitly, and any other error aborts the
# migration instead of being silently swallowed.

REVOKE_PUBLIC_SQL = """
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC;
"""

REVOKE_SUPABASE_ROLES_SQL = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon';
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM authenticated';
    END IF;
END $$;
"""


class Migration(migrations.Migration):

    dependencies = [
        ("mappings", "0002_lock_down_supabase_data_api"),
        ("accounts", "0002_lock_down_supabase_data_api"),
        ("patients", "0003_alter_patient_options"),
        ("doctors", "0003_alter_doctor_options"),
        ("admin", "0001_initial"),
        ("sessions", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=REVOKE_PUBLIC_SQL, reverse_sql=migrations.RunSQL.noop),
        migrations.RunSQL(sql=REVOKE_SUPABASE_ROLES_SQL, reverse_sql=migrations.RunSQL.noop),
    ]
