"""Reusable Supabase clients for synchronous API requests."""

from threading import local

from .database.database import get_db


_clients = local()


def get_auth_client():

    client = getattr(_clients, "auth_client", None)

    if client is None:

        client = get_db()

        _clients.auth_client = client

    return client


def get_read_client():

    client = getattr(_clients, "read_client", None)

    if client is None:

        client = get_db()

        _clients.read_client = client

    return client