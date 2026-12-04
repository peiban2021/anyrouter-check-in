import json

import pytest

from utils.config import load_accounts_config


@pytest.mark.parametrize(
	('credentials', 'expected_identifier'),
	[
		({'username': 'test_user'}, 'test_user'),
		({'email': 'test@example.com'}, 'test@example.com'),
		({'email': 'legacy_username'}, 'legacy_username'),
		({'username': 'test_user', 'email': 'test@example.com'}, 'test_user'),
		({'username': '', 'email': 'test@example.com'}, 'test@example.com'),
	],
)
def test_password_login_loads_without_api_user(monkeypatch, credentials, expected_identifier):
	monkeypatch.setenv('ANYROUTER_ACCOUNTS', json.dumps([{**credentials, 'password': 'test_password'}]))

	accounts = load_accounts_config()

	assert accounts is not None
	assert len(accounts) == 1
	assert accounts[0].get_login_identifier() == expected_identifier
	assert accounts[0].has_login_credentials()
	assert accounts[0].api_user is None


@pytest.mark.parametrize(
	'credentials',
	[
		{'username': 'test_user'},
		{'username': 'test_user', 'password': ''},
		{'username': '', 'password': 'test_password'},
		{'password': 'test_password'},
	],
)
def test_incomplete_password_login_is_rejected(monkeypatch, credentials):
	monkeypatch.setenv('ANYROUTER_ACCOUNTS', json.dumps([credentials]))

	assert load_accounts_config() is None


def test_session_cookie_login_remains_supported(monkeypatch):
	monkeypatch.setenv('ANYROUTER_ACCOUNTS', json.dumps([{'cookies': {'session': 'test_session'}, 'api_user': '123'}]))

	accounts = load_accounts_config()

	assert accounts is not None
	assert accounts[0].cookies == {'session': 'test_session'}
	assert accounts[0].api_user == '123'
	assert not accounts[0].has_login_credentials()
