# AI Terraform Security Reviewer

A small, local-first CLI that summarizes Terraform plan changes and Checkov findings. It uses
only the Python standard library at runtime and does not upload plan data.

## Use

Requires Python 3.11 or newer. Generate plan and Checkov JSON, then run:

```shell
terraform plan -out=tfplan
terraform show -json tfplan > plan.json
checkov -d . -o json > checkov.json
python -m pip install .
terraform-reviewer --plan plan.json --checkov checkov.json --output review.md
```

Use `--json` instead of `--output` for a machine-readable count summary. Terraform plan files
may contain secrets; keep generated plans and reports out of source control. The included
`.gitignore` excludes the example output filenames.

## Development

```shell
python -m pip install -e ".[dev]"
ruff check .
pytest
```

CI runs lint and tests on pull requests and pushes to `main`. See [SPEC.md](SPEC.md) for the
input format and [LICENSE](LICENSE) for reuse terms.
