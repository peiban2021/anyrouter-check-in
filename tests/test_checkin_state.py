import sys
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import checkin
from checkin import generate_balance_hash
from utils.browser import BrowserLoginResult
from utils.config import AccountConfig, AppConfig


def test_balance_hash_changes_when_quota_changes():
	before = {'account_1': {'quota': 100.0, 'used': 20.0}}
	after = {'account_1': {'quota': 125.0, 'used': 20.0}}

	assert generate_balance_hash(before) != generate_balance_hash(after)


def test_balance_hash_changes_when_used_quota_changes():
	before = {'account_1': {'quota': 100.0, 'used': 20.0}}
	after = {'account_1': {'quota': 100.0, 'used': 21.0}}

	assert generate_balance_hash(before) != generate_balance_hash(after)


def test_balance_hash_is_stable_for_equivalent_balances():
	left = {
		'account_2': {'quota': 50.0, 'used': 1.0},
		'account_1': {'quota': 100.0, 'used': 20.0},
	}
	right = {
		'account_1': {'used': 20.0, 'quota': 100.0},
		'account_2': {'used': 1.0, 'quota': 50.0},
	}

	assert generate_balance_hash(left) == generate_balance_hash(right)


@pytest.mark.parametrize(
	('credentials', 'expected_identifier'),
	[
		({'username': 'test_user'}, 'test_user'),
		({'email': 'test@example.com'}, 'test@example.com'),
		({'username': 'test_user', 'email': 'test@example.com'}, 'test_user'),
		({'username': '', 'email': 'test@example.com'}, 'test@example.com'),
	],
)
async def test_checkin_passes_login_identifier_and_verified_session(monkeypatch, credentials, expected_identifier):
	monkeypatch.delenv('PROVIDERS', raising=False)
	app_config = AppConfig.load_from_env()
	account = AccountConfig.from_dict({**credentials, 'password': 'test_password', 'provider': 'anyrouter_legacy'}, 0)
	login = AsyncMock(return_value=BrowserLoginResult(cookies={'session': 'fresh_session'}, api_user='123'))
	requests = Mock(return_value=(True, None, None))
	monkeypatch.setattr(checkin, 'login_with_credentials', login)
	monkeypatch.setattr(checkin, 'run_check_in_requests', requests)

	result = await checkin.check_in_account(account, 0, app_config)

	login.assert_awaited_once_with(
		'Account 1',
		app_config.get_provider('anyrouter_legacy'),
		'anyrouter_legacy',
		expected_identifier,
		'test_password',
	)
	assert requests.call_args.args[0] == {'session': 'fresh_session'}
	assert requests.call_args.kwargs['api_user_override'] == '123'
	assert result == (True, None, None)


async def test_failed_username_login_does_not_use_old_cookies(monkeypatch):
	monkeypatch.delenv('PROVIDERS', raising=False)
	account = AccountConfig.from_dict(
		{
			'username': 'test_user',
			'password': 'test_password',
			'cookies': {'session': 'old_session'},
			'provider': 'anyrouter_legacy',
		},
		0,
	)
	requests = Mock()
	monkeypatch.setattr(checkin, 'login_with_credentials', AsyncMock(return_value=None))
	monkeypatch.setattr(checkin, 'run_check_in_requests', requests)

	assert await checkin.check_in_account(account, 0, AppConfig.load_from_env()) == (False, None, None)
	requests.assert_not_called()


@pytest.mark.parametrize(
	('credentials', 'expected_identifier'),
	[
		({'username': 'test_user'}, 'test_user'),
		({'email': 'test@example.com'}, 'test@example.com'),
		({'username': 'test_user', 'email': 'test@example.com'}, 'test_user'),
		({'username': '', 'email': 'test@example.com'}, 'test@example.com'),
	],
)
async def test_newapi_checkin_passes_login_identifier_and_session(monkeypatch, credentials, expected_identifier):
	monkeypatch.delenv('PROVIDERS', raising=False)
	app_config = AppConfig.load_from_env()
	account = AccountConfig.from_dict({**credentials, 'password': 'test_password'}, 0)
	session = Mock()
	login = AsyncMock(return_value=session)
	check_in = AsyncMock(return_value=(True, None, None))
	legacy_login = AsyncMock()
	legacy_requests = Mock()
	monkeypatch.setattr(checkin, 'login_with_newapi_session', login)
	monkeypatch.setattr(checkin, 'run_newapi_check_in', check_in)
	monkeypatch.setattr(checkin, 'login_with_credentials', legacy_login)
	monkeypatch.setattr(checkin, 'run_check_in_requests', legacy_requests)

	result = await checkin.check_in_account(account, 0, app_config)

	login.assert_awaited_once_with(
		'Account 1', app_config.get_provider('anyrouter'), 'anyrouter', expected_identifier, 'test_password'
	)
	check_in.assert_awaited_once_with(session, 'Account 1', app_config.get_provider('anyrouter'))
	legacy_login.assert_not_awaited()
	legacy_requests.assert_not_called()
	assert result == (True, None, None)


@pytest.mark.parametrize('credentials', [{'username': 'test_user'}, {'email': 'test@example.com'}])
async def test_failed_newapi_login_does_not_use_old_cookies(monkeypatch, credentials):
	monkeypatch.delenv('PROVIDERS', raising=False)
	account = AccountConfig.from_dict(
		{**credentials, 'password': 'test_password', 'cookies': {'session': 'old_session'}}, 0
	)
	login = AsyncMock(return_value=None)
	check_in = AsyncMock()
	legacy_login = AsyncMock()
	prepare_cookies = AsyncMock()
	legacy_requests = Mock()
	monkeypatch.setattr(checkin, 'login_with_newapi_session', login)
	monkeypatch.setattr(checkin, 'run_newapi_check_in', check_in)
	monkeypatch.setattr(checkin, 'login_with_credentials', legacy_login)
	monkeypatch.setattr(checkin, 'prepare_cookies', prepare_cookies)
	monkeypatch.setattr(checkin, 'run_check_in_requests', legacy_requests)

	assert await checkin.check_in_account(account, 0, AppConfig.load_from_env()) == (False, None, None)
	login.assert_awaited_once()
	check_in.assert_not_awaited()
	legacy_login.assert_not_awaited()
	prepare_cookies.assert_not_awaited()
	legacy_requests.assert_not_called()
