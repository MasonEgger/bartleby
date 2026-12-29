# ABOUTME: Tests for build-time metadata validation against content type schemas.
# Covers required fields, type checking, choice constraints, and author references.

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from bartleby.authors import Author
from bartleby.config import (
    ContentTypeConfig,
    MetadataFieldSchema,
    PaginationConfig,
    load_config,
)
from bartleby.content import Page, discover_content, parse_front_matter
from bartleby.metadata import (
    ValidationError,
    validate_all_metadata,
    validate_page_metadata,
)

if TYPE_CHECKING:
    from bartleby.content import PageMetadataValue


def _make_page(
    *,
    source: str = "blog/posts/sample.md",
    title: str = "Sample",
    content_type_name: str | None = "blog",
    custom: dict[str, PageMetadataValue] | None = None,
    author_keys: list[str] | None = None,
) -> Page:
    """Build a minimal Page with overrides; keeps each test focused on one field."""
    return Page(
        source_path=Path(source),
        abs_source_path=Path("/abs") / source,
        title=title,
        content_type_name=content_type_name,
        custom_metadata=custom or {},
        author_keys=author_keys or [],
    )


def _make_content_type(
    *,
    metadata: dict[str, MetadataFieldSchema] | None = None,
) -> ContentTypeConfig:
    """Build a ContentTypeConfig with an explicit metadata schema."""
    return ContentTypeConfig(
        name="blog",
        path="blog/posts",
        pagination=PaginationConfig(),
        metadata=metadata or {},
    )


def _authors() -> dict[str, Author]:
    return {
        "mason": Author(
            key="mason",
            name="Mason Egger",
            description=None,
            avatar=None,
            url=None,
        ),
    }


def test_valid_metadata_passes() -> None:
    """A page satisfying every schema constraint returns no errors."""
    schema = {
        "difficulty": MetadataFieldSchema(
            field_type="string",
            required=True,
            choices=["beginner", "intermediate", "advanced"],
        ),
    }
    page = _make_page(custom={"difficulty": "intermediate"})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert errors == []


def test_missing_required_field() -> None:
    """A required field that is absent produces an error with field and file path."""
    schema = {
        "difficulty": MetadataFieldSchema(field_type="string", required=True),
    }
    page = _make_page(custom={})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert len(errors) == 1
    assert errors[0].field == "difficulty"
    assert "blog/posts/sample.md" in errors[0].file_path
    assert "required" in errors[0].message.lower()


def test_optional_field_missing_ok() -> None:
    """Missing optional fields do not raise validation errors."""
    schema = {
        "difficulty": MetadataFieldSchema(field_type="string", required=False),
    }
    page = _make_page(custom={})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert errors == []


def test_wrong_type_date() -> None:
    """A field declared as ``date`` rejects unparseable string values."""
    schema = {"published": MetadataFieldSchema(field_type="date")}
    page = _make_page(custom={"published": "not-a-date"})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert len(errors) == 1
    assert errors[0].field == "published"
    assert "date" in errors[0].message.lower()


def test_wrong_type_string() -> None:
    """A field declared as ``string`` rejects non-string values."""
    schema = {"label": MetadataFieldSchema(field_type="string")}
    page = _make_page(custom={"label": 42})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert len(errors) == 1
    assert "string" in errors[0].message.lower()


def test_wrong_type_integer() -> None:
    """A field declared as ``integer`` rejects string values."""
    schema = {"count": MetadataFieldSchema(field_type="integer")}
    page = _make_page(custom={"count": "many"})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert len(errors) == 1
    assert "integer" in errors[0].message.lower()


def test_wrong_type_boolean() -> None:
    """A field declared as ``boolean`` rejects string values."""
    schema = {"featured": MetadataFieldSchema(field_type="boolean")}
    page = _make_page(custom={"featured": "yes"})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert len(errors) == 1
    assert "boolean" in errors[0].message.lower()


def test_invalid_choice() -> None:
    """Values outside the declared choices list error with the valid options listed."""
    schema = {
        "difficulty": MetadataFieldSchema(
            field_type="string",
            choices=["beginner", "intermediate", "advanced"],
        ),
    }
    page = _make_page(custom={"difficulty": "expert"})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert len(errors) == 1
    message = errors[0].message
    assert "beginner" in message
    assert "intermediate" in message
    assert "advanced" in message


def test_valid_choice_passes() -> None:
    """A value present in ``choices`` is accepted without error."""
    schema = {
        "difficulty": MetadataFieldSchema(
            field_type="string",
            choices=["beginner", "intermediate", "advanced"],
        ),
    }
    page = _make_page(custom={"difficulty": "intermediate"})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert errors == []


def test_multiple_errors_all_reported() -> None:
    """All independent field errors surface; validation does not short-circuit."""
    schema = {
        "difficulty": MetadataFieldSchema(field_type="string", required=True),
        "count": MetadataFieldSchema(field_type="integer"),
    }
    page = _make_page(custom={"count": "many"})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert len(errors) == 2
    fields = {error.field for error in errors}
    assert fields == {"difficulty", "count"}


def test_validate_author_references() -> None:
    """Known author keys validate cleanly; unknown keys produce a clear error."""
    page_ok = _make_page(author_keys=["mason"])
    page_bad = _make_page(author_keys=["mason", "unknown"])
    assert validate_page_metadata(page_ok, _make_content_type(), _authors()) == []
    errors = validate_page_metadata(page_bad, _make_content_type(), _authors())
    assert any("unknown" in error.message for error in errors)


def test_page_without_content_type_skips_custom_validation() -> None:
    """Pages outside any content type ignore the schema entirely."""
    schema = {"difficulty": MetadataFieldSchema(field_type="string", required=True)}
    page = _make_page(content_type_name=None, custom={})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert errors == []


def test_standard_fields_validated() -> None:
    """``title`` is required for every page, including static ones."""
    page = _make_page(title="", content_type_name=None)
    errors = validate_page_metadata(page, None, _authors())
    assert [error.message for error in errors if error.field == "title"] == [
        "required field 'title' is missing "
        "(fix: set a non-empty `title` in the front matter, such as `title: My Page`)"
    ]


def test_validate_all_metadata_dispatches_per_content_type() -> None:
    """``validate_all_metadata`` finds each page's content type config and aggregates errors."""
    from bartleby.config import (
        AIConfig,
        BartlebyConfig,
        DevServerConfig,
        SiteConfig,
        ThemeConfig,
    )

    schema = {"difficulty": MetadataFieldSchema(field_type="string", required=True)}
    config = BartlebyConfig(
        site=SiteConfig(title="t", url="u"),
        nav=None,
        theme=ThemeConfig(),
        authors_file=".authors.yml",
        content_types={"blog": _make_content_type(metadata=schema)},
        taxonomies={},
        exclude_patterns=[],
        markdown_extensions=[],
        plugins=[],
        extra_css=[],
        extra_js=[],
        ai=AIConfig(),
        dev_server=DevServerConfig(),
        config_dir=Path("/tmp"),
    )
    pages = [
        _make_page(source="blog/posts/a.md", custom={"difficulty": "intermediate"}),
        _make_page(source="blog/posts/b.md", custom={}),
    ]
    errors = validate_all_metadata(pages, config, _authors())
    assert len(errors) == 1
    assert "b.md" in errors[0].file_path
    assert isinstance(errors[0], ValidationError)


# --- error-message contract: content type + field + fix hint ---------------


def test_required_field_error_names_content_type_field_and_a_fix() -> None:
    """A missing required field names the content type and field, and says how to fix it."""
    schema = {"difficulty": MetadataFieldSchema(field_type="string", required=True)}
    errors = validate_page_metadata(
        _make_page(custom={}), _make_content_type(metadata=schema), _authors()
    )
    message = errors[0].message
    assert "content_types.blog.metadata.difficulty" in message
    assert "difficulty" in message
    assert "fix:" in message
    assert "front matter" in message


def test_type_error_names_content_type_field_and_expected_type() -> None:
    """A wrong-typed value names where the schema lives and what to write instead."""
    schema = {"count": MetadataFieldSchema(field_type="integer")}
    errors = validate_page_metadata(
        _make_page(custom={"count": "three"}), _make_content_type(metadata=schema), _authors()
    )
    message = errors[0].message
    assert "content_types.blog.metadata.count" in message
    assert "integer" in message
    assert "fix:" in message


def test_choice_error_lists_the_allowed_values() -> None:
    """An out-of-choices value lists the allowed values and the schema key."""
    schema = {"level": MetadataFieldSchema(field_type="string", choices=["easy", "hard"])}
    errors = validate_page_metadata(
        _make_page(custom={"level": "medium"}),
        _make_content_type(metadata=schema),
        _authors(),
    )
    message = errors[0].message
    assert "content_types.blog.metadata.level" in message
    assert "'easy'" in message
    assert "'hard'" in message


def test_unknown_author_error_lists_known_ids_and_a_fix() -> None:
    """An unknown author key lists the known ids and says where to add it."""
    errors = validate_page_metadata(
        _make_page(author_keys=["nobody"]), _make_content_type(), _authors()
    )
    message = errors[0].message
    assert "nobody" in message
    assert "mason" in message
    assert "fix:" in message


def test_required_field_holding_a_float_is_not_missing() -> None:
    """A float is a value, so a required field that holds one is never called missing."""
    schema = {"version": MetadataFieldSchema(field_type="string", required=True)}
    page = _make_page(custom={"version": 1.2})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert len(errors) == 1
    assert "missing" not in errors[0].message
    assert "expected string for 'version', got float" in errors[0].message


@pytest.mark.parametrize("value", [4.5, float("nan")])
def test_float_in_an_integer_field_names_the_value(value: float) -> None:
    """The message quotes the float and the hint asks for a whole number."""
    schema = {"rating": MetadataFieldSchema(field_type="integer")}
    page = _make_page(custom={"rating": value})
    errors = validate_page_metadata(page, _make_content_type(metadata=schema), _authors())
    assert len(errors) == 1
    assert f"expected integer for 'rating', got {value}" in errors[0].message
    assert "whole number" in errors[0].message.split("(fix:")[1]


def test_required_field_set_to_null_is_missing(tmp_path: Path) -> None:
    """``rating:`` with no value reads as an absent key, so ``required`` reports it."""
    (tmp_path / "bartleby.yml").write_text(
        "site:\n  title: T\n  url: https://example.com\n"
        "content_types:\n  blog:\n    path: blog\n    metadata:\n"
        "      rating:\n        type: integer\n        required: true\n",
        encoding="utf-8",
    )
    config = load_config(tmp_path / "bartleby.yml")
    post = tmp_path / "content" / "blog" / "post.md"
    post.parent.mkdir(parents=True)
    post.write_text("---\ntitle: P\nrating: null\n---\n", encoding="utf-8")
    pages, _assets = discover_content(config, tmp_path / "content")
    errors = validate_all_metadata(pages, config, {})
    assert len(errors) == 1
    assert "required field 'rating' is missing" in errors[0].message


def _front_matter_errors(tmp_path: Path, *front_matters: str) -> list[ValidationError]:
    """Discover one static page per front matter block and validate them all."""
    (tmp_path / "bartleby.yml").write_text(
        "site:\n  title: T\n  url: https://example.com\n", encoding="utf-8"
    )
    content = tmp_path / "content"
    content.mkdir()
    for number, front_matter in enumerate(front_matters, start=1):
        (content / f"page-{number}.md").write_text(
            f"---\n{front_matter}\n---\n\nBody.\n", encoding="utf-8"
        )
    config = load_config(tmp_path / "bartleby.yml")
    pages, _assets = discover_content(config, content)
    return validate_all_metadata(pages, config, {})


@pytest.mark.parametrize(
    "value",
    ["12/24/2026", '"2026-13-01"', '""', "2026-02-30", "20261224", "[2026-01-01]", "true"],
    ids=["us-order", "bad-month", "empty", "no-such-day", "integer", "list", "boolean"],
)
def test_unusable_date_is_one_metadata_error(tmp_path: Path, value: str) -> None:
    """A ``date`` that is not a calendar date is one error on its page, not a raise."""
    errors = _front_matter_errors(tmp_path, f"date: {value}")
    assert [(error.file_path, error.field) for error in errors] == [("page-1.md", "date")]
    assert errors[0].message.startswith("date: ")
    assert errors[0].message.endswith("(fix: use YYYY-MM-DD)")


def test_date_error_quotes_the_value(tmp_path: Path) -> None:
    """The message shows the value the author wrote."""
    errors = _front_matter_errors(tmp_path, "date: 12/24/2026")
    assert "'12/24/2026' is not a calendar date" in errors[0].message


def test_bad_dates_on_two_pages_are_both_reported(tmp_path: Path) -> None:
    """One report holds an error for each page."""
    errors = _front_matter_errors(tmp_path, "date: 12/24/2026", "date: tomorrow")
    assert [error.file_path for error in errors] == ["page-1.md", "page-2.md"]


@pytest.mark.parametrize("value", ['"false"', '"true"', "1", "maybe"])
def test_draft_that_is_not_a_boolean_is_a_metadata_error(tmp_path: Path, value: str) -> None:
    """A quoted or non-boolean ``draft`` is an error with the way to write it."""
    errors = _front_matter_errors(tmp_path, f"draft: {value}")
    assert [error.field for error in errors] == ["draft"]
    assert errors[0].message.endswith("(fix: use true or false without quotes)")


def test_hidden_that_is_not_a_boolean_is_a_metadata_error(tmp_path: Path) -> None:
    """A quoted ``hidden`` is an error with the text and hint ``draft`` uses."""
    errors = _front_matter_errors(tmp_path, 'hidden: "true"')
    assert [(error.field, error.message) for error in errors] == [
        ("hidden", "hidden: 'true' is not a boolean (fix: use true or false without quotes)")
    ]


@pytest.mark.parametrize(
    "front_matter",
    ["draft: true", "draft: false", "draft: yes", "title: P", "draft:", "date:", "hidden: true"],
)
def test_boolean_absent_and_null_values_are_accepted(tmp_path: Path, front_matter: str) -> None:
    """A YAML boolean is accepted, and a null reads as an absent key."""
    assert _front_matter_errors(tmp_path, front_matter) == []


def test_impossible_date_in_a_custom_field_is_a_metadata_error() -> None:
    """A date YAML cannot build stays text, so the schema's own check reports it."""
    metadata, _body = parse_front_matter("---\nverified: 2026-02-30\n---\n")
    schema = {"verified": MetadataFieldSchema(field_type="date")}
    errors = validate_page_metadata(
        _make_page(custom=metadata), _make_content_type(metadata=schema), {}
    )
    assert [error.field for error in errors] == ["verified"]
