"""PostgreSQL-specific functional unique index for normalized employee names (BR8)."""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_employees_name
                ON employees (lower(regexp_replace(btrim(name), '\\s+', ' ', 'g')));
            """,
            reverse_sql="DROP INDEX IF EXISTS idx_employees_name;",
        ),
    ]
