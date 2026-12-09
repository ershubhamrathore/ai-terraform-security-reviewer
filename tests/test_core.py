import json

import pytest

from reviewer.core import ReviewError, load_review, render_markdown


def write_json(tmp_path, name, value):
    path = tmp_path / name
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def make_inputs(tmp_path, actions=None, failed_checks=None):
    plan = {
        "resource_changes": [
            {
                "address": "aws_s3_bucket.logs",
                "type": "aws_s3_bucket",
                "change": {"actions": actions or ["create"]},
            },
            {
                "address": "aws_iam_role.unchanged",
                "type": "aws_iam_role",
                "change": {"actions": ["no-op"]},
            },
        ]
    }
    checkov = {"results": {"failed_checks": failed_checks or []}}
    return write_json(tmp_path, "plan.json", plan), write_json(tmp_path, "checkov.json", checkov)


def test_summarizes_changes_and_omits_noop_resources(tmp_path):
    plan, checkov = make_inputs(tmp_path, ["delete", "create"])

    review = load_review(plan, checkov)

    assert review.summary() == {
        "resources_changed": 1,
        "creates": 1,
        "updates": 0,
        "deletes": 1,
        "reads": 0,
        "replacements": 1,
        "failed_checks": 0,
    }
    assert "aws_iam_role.unchanged" not in render_markdown(review)


def test_report_does_not_include_plan_values(tmp_path):
    plan = write_json(
        tmp_path,
        "plan.json",
        {
            "resource_changes": [
                {
                    "address": "aws_db_instance.main",
                    "type": "aws_db_instance",
                    "change": {
                        "actions": ["update"],
                        "after": {"password": "do-not-send-this-secret"},
                    },
                }
            ]
        },
    )
    checkov = write_json(tmp_path, "checkov.json", {"results": {"failed_checks": []}})

    review = load_review(plan, checkov)

    assert "do-not-send-this-secret" not in render_markdown(review)


def test_rejects_malformed_checkov_report(tmp_path):
    plan, _ = make_inputs(tmp_path)
    checkov = write_json(tmp_path, "checkov.json", {"results": {}})

    with pytest.raises(ReviewError, match="results.failed_checks"):
        load_review(plan, checkov)


def test_rejects_invalid_plan_actions(tmp_path):
    plan, checkov = make_inputs(tmp_path, ["destroy-everything"])

    with pytest.raises(ReviewError, match="valid Terraform actions"):
        load_review(plan, checkov)


def test_escapes_markdown_table_delimiters(tmp_path):
    finding = {
        "check_id": "CKV_TEST",
        "check_name": "Bucket | `public` <unsafe>",
        "resource": "aws_s3_bucket.logs",
        "file_path": "modules/logs/main.tf",
        "severity": "high",
    }
    plan, checkov = make_inputs(tmp_path, failed_checks=[finding])

    report = render_markdown(load_review(plan, checkov))

    assert "Bucket \\| &#96;public&#96; &lt;unsafe&gt;" in report
