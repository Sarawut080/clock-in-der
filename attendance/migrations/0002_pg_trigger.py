"""PostgreSQL-specific append-only trigger for attendance records (BR4)."""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("attendance", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            CREATE OR REPLACE FUNCTION attendance_append_only() RETURNS trigger
            LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'attendance is append-only (BR4): % is not allowed', TG_OP;
            END;
            $$;

            DROP TRIGGER IF EXISTS attendance_no_update_delete ON attendance;
            CREATE TRIGGER attendance_no_update_delete
                BEFORE UPDATE OR DELETE ON attendance
                FOR EACH ROW EXECUTE FUNCTION attendance_append_only();
            """,
            reverse_sql="""
            DROP TRIGGER IF EXISTS attendance_no_update_delete ON attendance;
            DROP FUNCTION IF EXISTS attendance_append_only();
            """,
        ),
    ]
