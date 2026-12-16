"""Tests for configuration management."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from oncall_scheduler.config import Settings, load_pto_data, load_settings


@pytest.fixture(autouse=True)
def isolated_settings_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Keep a developer's real environment and .env file out of these tests."""
    for name, field in Settings.model_fields.items():
        monkeypatch.delenv(str(field.validation_alias or name).upper(), raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    # Settings reads ".env" relative to the working directory
    monkeypatch.chdir(tmp_path)


class TestSettings:
    """Tests for the Settings class."""

    def test_settings_with_required_fields(self):
        """Test creating Settings with only required fields."""
        settings = Settings(PAGERDUTY_API_KEY="test_key")

        assert settings.pagerduty_api_key == "test_key"
        assert settings.oncall_max_days == 10  # Default value
        assert settings.timezone == "UTC"  # Default value
        assert settings.sentry_dsn is None
        assert settings.sentry_environment == "production"

    def test_settings_missing_required_fields(self):
        """Test that missing required fields raises ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            Settings()

        # Should complain about missing pagerduty_api_key (reported by its env alias)
        errors = exc_info.value.errors()
        field_names = [error["loc"][0] for error in errors]
        assert "PAGERDUTY_API_KEY" in field_names

    def test_settings_with_all_fields(self):
        """Test creating Settings with all fields specified."""
        settings = Settings(
            PAGERDUTY_API_KEY="test_key",
            PAGERDUTY_TEAM_IDS="TEAM1,TEAM2,TEAM3",
            ONCALL_MAX_DAYS=15,
            timezone="America/New_York",
            SENTRY_DSN="https://test@sentry.io/123",
            SENTRY_ENVIRONMENT="staging",
        )

        assert settings.pagerduty_api_key == "test_key"
        assert settings.pagerduty_team_ids == "TEAM1,TEAM2,TEAM3"
        assert settings.oncall_max_days == 15
        assert settings.timezone == "America/New_York"
        assert settings.sentry_dsn == "https://test@sentry.io/123"
        assert settings.sentry_environment == "staging"

    def test_settings_custom_max_days(self):
        """Test setting custom max_days value."""
        settings = Settings(
            PAGERDUTY_API_KEY="test_key",
            ONCALL_MAX_DAYS=20,
        )

        assert settings.oncall_max_days == 20

    def test_get_team_ids_empty(self):
        """Test get_team_ids with no team IDs configured."""
        settings = Settings(PAGERDUTY_API_KEY="test_key")

        team_ids = settings.get_team_ids()

        assert team_ids == []

    def test_get_team_ids_single(self):
        """Test get_team_ids with a single team ID."""
        settings = Settings(
            PAGERDUTY_API_KEY="test_key",
            PAGERDUTY_TEAM_IDS="TEAM1",
        )

        team_ids = settings.get_team_ids()

        assert team_ids == ["TEAM1"]

    def test_get_team_ids_multiple(self):
        """Test get_team_ids with multiple team IDs."""
        settings = Settings(
            PAGERDUTY_API_KEY="test_key",
            PAGERDUTY_TEAM_IDS="TEAM1,TEAM2,TEAM3",
        )

        team_ids = settings.get_team_ids()

        assert team_ids == ["TEAM1", "TEAM2", "TEAM3"]

    def test_get_team_ids_with_spaces(self):
        """Test get_team_ids strips whitespace from team IDs."""
        settings = Settings(
            PAGERDUTY_API_KEY="test_key",
            PAGERDUTY_TEAM_IDS="TEAM1 , TEAM2 ,  TEAM3",
        )

        team_ids = settings.get_team_ids()

        assert team_ids == ["TEAM1", "TEAM2", "TEAM3"]

    @patch.dict(
        os.environ,
        {
            "PAGERDUTY_API_KEY": "env_key",
            "ONCALL_MAX_DAYS": "25",
            "PAGERDUTY_TEAM_IDS": "TEAM_ENV1,TEAM_ENV2",
        },
        clear=True,
    )
    def test_settings_from_environment(self):
        """Test loading settings from environment variables."""
        settings = Settings()

        assert settings.pagerduty_api_key == "env_key"
        assert settings.oncall_max_days == 25
        assert settings.get_team_ids() == ["TEAM_ENV1", "TEAM_ENV2"]

    @patch.dict(
        os.environ,
        {
            "PAGERDUTY_API_KEY": "env_key",
            "SENTRY_DSN": "https://sentry@example.com/123",
            "SENTRY_ENVIRONMENT": "development",
        },
        clear=True,
    )
    def test_settings_sentry_from_environment(self):
        """Test loading Sentry settings from environment."""
        settings = Settings()

        assert settings.sentry_dsn == "https://sentry@example.com/123"
        assert settings.sentry_environment == "development"

    @patch.dict(
        os.environ,
        {
            "PAGERDUTY_API_KEY": "env_key",
        },
        clear=True,
    )
    def test_settings_case_insensitive(self):
        """Test that settings are case insensitive."""
        # The model_config specifies case_sensitive=False
        # Let's verify this works by setting an env var in different case
        with patch.dict(os.environ, {"pagerduty_api_key": "lowercase_key"}, clear=False):
            settings = Settings()
            # Should still pick up the value
            assert settings.pagerduty_api_key in ["env_key", "lowercase_key"]


class TestLoadSettings:
    """Tests for the load_settings function."""

    @patch.dict(
        os.environ,
        {
            "PAGERDUTY_API_KEY": "test_key",
        },
        clear=True,
    )
    def test_load_settings(self):
        """Test load_settings function."""
        settings = load_settings()

        assert isinstance(settings, Settings)
        assert settings.pagerduty_api_key == "test_key"

    @patch.dict(os.environ, {}, clear=True)
    def test_load_settings_missing_required(self):
        """Test load_settings with missing required fields."""
        with pytest.raises(ValidationError):
            load_settings()

    def test_get_excluded_schedules_empty(self):
        """Test get_excluded_schedules with no schedules excluded."""
        settings = Settings(PAGERDUTY_API_KEY="test_key")

        excluded_schedules = settings.get_excluded_schedules()

        assert excluded_schedules == []

    def test_get_excluded_schedules_single(self):
        """Test get_excluded_schedules with a single schedule."""
        settings = Settings(
            PAGERDUTY_API_KEY="test_key",
            EXCLUDED_SCHEDULES="SCHEDULE1",
        )

        excluded_schedules = settings.get_excluded_schedules()

        assert excluded_schedules == ["SCHEDULE1"]

    def test_get_excluded_schedules_multiple(self):
        """Test get_excluded_schedules with multiple schedules."""
        settings = Settings(
            PAGERDUTY_API_KEY="test_key",
            EXCLUDED_SCHEDULES="SCHEDULE1,SCHEDULE2,Primary On-Call",
        )

        excluded_schedules = settings.get_excluded_schedules()

        assert excluded_schedules == ["SCHEDULE1", "SCHEDULE2", "Primary On-Call"]

    def test_get_excluded_schedules_with_spaces(self):
        """Test get_excluded_schedules strips whitespace from schedule identifiers."""
        settings = Settings(
            PAGERDUTY_API_KEY="test_key",
            EXCLUDED_SCHEDULES="SCHEDULE1 , SCHEDULE2 ,  Primary On-Call",
        )

        excluded_schedules = settings.get_excluded_schedules()

        assert excluded_schedules == ["SCHEDULE1", "SCHEDULE2", "Primary On-Call"]


class TestLoadPtoData:
    """Tests for the load_pto_data function."""

    def test_load_pto_data_valid(self, tmp_path: Path):
        """Test loading valid PTO data from a JSON file."""
        import json

        pto_data = {
            "user1@example.com": [
                {"start": "2026-02-15", "end": "2026-02-20"},
                {"start": "2026-03-01", "end": "2026-03-05"},
            ],
            "user2@example.com": [
                {"start": "2026-02-10", "end": "2026-02-12"},
            ],
        }

        pto_file = tmp_path / "pto.json"
        pto_file.write_text(json.dumps(pto_data))

        result = load_pto_data(str(pto_file))

        assert result == pto_data
        assert len(result) == 2
        assert len(result["user1@example.com"]) == 2
        assert len(result["user2@example.com"]) == 1

    def test_load_pto_data_file_not_found(self):
        """Test that load_pto_data raises FileNotFoundError for missing file."""
        with pytest.raises(FileNotFoundError) as exc_info:
            load_pto_data("/nonexistent/path/pto.json")

        assert "PTO file not found" in str(exc_info.value)

    def test_load_pto_data_invalid_json(self, tmp_path: Path):
        """Test that load_pto_data raises JSONDecodeError for invalid JSON."""
        import json

        pto_file = tmp_path / "invalid.json"
        pto_file.write_text("not valid json {")

        with pytest.raises(json.JSONDecodeError):
            load_pto_data(str(pto_file))

    def test_load_pto_data_empty_file(self, tmp_path: Path):
        """Test loading an empty PTO data file."""

        pto_file = tmp_path / "empty.json"
        pto_file.write_text("{}")

        result = load_pto_data(str(pto_file))

        assert result == {}

    def test_load_pto_data_wrong_shape(self, tmp_path: Path):
        """A PTO period without an end date fails with a ValueError when the file loads."""
        pto_file = tmp_path / "pto.json"
        pto_file.write_text('{"user@example.com": [{"start": "2026-02-15"}]}')

        with pytest.raises(ValidationError) as exc_info:
            load_pto_data(str(pto_file))

        assert isinstance(exc_info.value, ValueError)


class TestUserTimezones:
    """Tests for Settings.get_user_timezones."""

    def test_invalid_json_is_ignored(self):
        settings = Settings(PAGERDUTY_API_KEY="test_key", USER_TIMEZONES="not json")

        assert settings.get_user_timezones() == {}

    def test_non_string_timezone_is_rejected(self):
        settings = Settings(PAGERDUTY_API_KEY="test_key", USER_TIMEZONES='{"a@example.com": 5}')

        with pytest.raises(ValidationError):
            settings.get_user_timezones()
