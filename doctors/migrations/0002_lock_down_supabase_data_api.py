from django.db import migrations

# Dedicated lock-down for the new doctors_doctor table, following the same
# pattern as patients/migrations/0002_lock_down_supabase_data_api.py. Does
# NOT rely on the accounts or patients lock-down migrations — each new
# table needs its own grant to this protection.
#
# Enables row-level security (default-deny, no policies) and revokes any
# inherited privileges for Supabase's "anon"/"authenticated" Data API roles,
# so Django remains the only access path to doctor data.
#
# The exception handlers make this a safe no-op on a plain/local/Docker
# PostgreSQL instance, where those roles do not exist.

LOCK_DOWN_SQL = """
DO $$
BEGIN
    EXECUTE 'ALTER TABLE doctors_doctor ENABLE ROW LEVEL SECURITY';
EXCEPTION WHEN OTHERS THEN
    NULL;
END $$;

DO $$
BEGIN
    EXECUTE 'REVOKE ALL ON doctors_doctor FROM anon';
EXCEPTION WHEN undefined_object THEN
    NULL;
END $$;

DO $$
BEGIN
    EXECUTE 'REVOKE ALL ON doctors_doctor FROM authenticated';
EXCEPTION WHEN undefined_object THEN
    NULL;
END $$;
"""


class Migration(migrations.Migration):

    dependencies = [
        ("doctors", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=LOCK_DOWN_SQL, reverse_sql=migrations.RunSQL.noop),
    ]
