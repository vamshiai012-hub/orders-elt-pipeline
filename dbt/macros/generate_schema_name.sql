-- Use the schema name from dbt_project.yml as-is (staging, marts)
-- instead of dbt's default "main_staging" style names.
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name else target.schema }}
{%- endmacro %}
