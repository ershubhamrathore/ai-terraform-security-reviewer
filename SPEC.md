# Specification

The CLI reads Terraform plan JSON (`resource_changes`) and Checkov JSON
(`results.failed_checks`) and writes a Markdown review or JSON summary.

- Python 3.11+
- Standard-library runtime dependencies only
- Malformed inputs fail with a non-zero exit status
- CI runs Ruff and pytest on pull requests and pushes to `main`
