from functools import lru_cache

from datetime import date, timedelta

import plaid
from plaid.api import plaid_api
from plaid.model.country_code import CountryCode
from plaid.model.item_public_token_exchange_request import ItemPublicTokenExchangeRequest
from plaid.model.link_token_create_request import LinkTokenCreateRequest
from plaid.model.link_token_create_request_user import LinkTokenCreateRequestUser
from plaid.model.products import Products
from plaid.model.sandbox_public_token_create_request import SandboxPublicTokenCreateRequest
from plaid.model.sandbox_public_token_create_request_options import SandboxPublicTokenCreateRequestOptions
from plaid.model.sandbox_public_token_create_request_options_transactions import (
    SandboxPublicTokenCreateRequestOptionsTransactions,
)
from plaid.model.sandbox_item_fire_webhook_request import SandboxItemFireWebhookRequest
from plaid.model.sandbox_transactions_create_request import SandboxTransactionsCreateRequest
from plaid.model.custom_sandbox_transaction import CustomSandboxTransaction
from plaid.model.transactions_sync_request import TransactionsSyncRequest
from plaid.model.webhook_type import WebhookType

from app.core.config import settings

SANDBOX_INSTITUTION_ID = "ins_109508"


class PlaidNotConfiguredError(RuntimeError):
    pass


@lru_cache
def get_plaid_client() -> plaid_api.PlaidApi:
    if not settings.plaid_client_id or not settings.plaid_secret:
        raise PlaidNotConfiguredError("Plaid credentials are not configured.")

    host = plaid.Environment.Sandbox if settings.plaid_env == "sandbox" else plaid.Environment.Production
    configuration = plaid.Configuration(
        host=host,
        api_key={"clientId": settings.plaid_client_id, "secret": settings.plaid_secret},
    )
    api_client = plaid.ApiClient(configuration)
    return plaid_api.PlaidApi(api_client)


def create_link_token(client_user_id: str) -> str:
    client = get_plaid_client()
    request = LinkTokenCreateRequest(
        products=[Products("transactions")],
        client_name="FlowVector",
        country_codes=[CountryCode("US")],
        language="en",
        user=LinkTokenCreateRequestUser(client_user_id=client_user_id),
    )
    response = client.link_token_create(request)
    return response.link_token


def exchange_public_token(public_token: str) -> tuple[str, str]:
    client = get_plaid_client()
    response = client.item_public_token_exchange(
        ItemPublicTokenExchangeRequest(public_token=public_token)
    )
    return response.access_token, response.item_id


def create_sandbox_public_token() -> str:
    client = get_plaid_client()
    end = date.today()
    start = end - timedelta(days=90)
    response = client.sandbox_public_token_create(
        SandboxPublicTokenCreateRequest(
            institution_id=SANDBOX_INSTITUTION_ID,
            initial_products=[Products("transactions")],
            options=SandboxPublicTokenCreateRequestOptions(
                transactions=SandboxPublicTokenCreateRequestOptionsTransactions(
                    start_date=start,
                    end_date=end,
                )
            ),
        )
    )
    return response.public_token


def seed_sandbox_transactions(access_token: str) -> None:
    """Insert sample sandbox transactions so /transactions/sync returns data immediately."""
    client = get_plaid_client()
    today = date.today()
    sample = [
        CustomSandboxTransaction(
            amount=89.99,
            description="AWS Subscription",
            date_transacted=today - timedelta(days=10),
            date_posted=today - timedelta(days=10),
            iso_currency_code="USD",
        ),
        CustomSandboxTransaction(
            amount=2500.0,
            description="Office Rent",
            date_transacted=today - timedelta(days=8),
            date_posted=today - timedelta(days=8),
            iso_currency_code="USD",
        ),
        CustomSandboxTransaction(
            amount=-5000.0,
            description="Client Payment - Acme Corp",
            date_transacted=today - timedelta(days=6),
            date_posted=today - timedelta(days=6),
            iso_currency_code="USD",
        ),
        CustomSandboxTransaction(
            amount=8500.0,
            description="Payroll",
            date_transacted=today - timedelta(days=3),
            date_posted=today - timedelta(days=3),
            iso_currency_code="USD",
        ),
    ]
    client.sandbox_transactions_create(
        SandboxTransactionsCreateRequest(access_token=access_token, transactions=sample)
    )


def fire_transactions_sync_webhook(access_token: str) -> None:
    client = get_plaid_client()
    try:
        client.sandbox_item_fire_webhook(
            SandboxItemFireWebhookRequest(
                access_token=access_token,
                webhook_code="SYNC_UPDATES_AVAILABLE",
                webhook_type=WebhookType("TRANSACTIONS"),
            )
        )
    except Exception:
        # Webhook optional for sandbox demo when no webhook URL is configured on the item.
        pass


def fetch_all_transactions(access_token: str) -> list[dict]:
    client = get_plaid_client()
    cursor: str | None = None
    transactions: list[dict] = []

    while True:
        if cursor is None:
            request = TransactionsSyncRequest(access_token=access_token)
        else:
            request = TransactionsSyncRequest(access_token=access_token, cursor=cursor)
        response = client.transactions_sync(request)
        transactions.extend([txn.to_dict() for txn in response.added])
        cursor = response.next_cursor
        if not response.has_more:
            break

    return transactions
