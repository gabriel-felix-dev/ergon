"""Acesso PostgreSQL da aplicação, concentrado na camada Model."""

from contextlib import contextmanager
import os
import ssl
from time import perf_counter
from urllib.parse import unquote, urlparse

import pg8000.dbapi
from flask import g, has_request_context
from config import setting, worker_env
from supabase_ca import SUPABASE_ROOT_CA


class DatabaseConfigurationError(Exception):
    pass


class DatabaseUnavailableError(Exception):
    pass


def _database_url():
    value = setting("DATABASE_URL")
    if not value:
        raise DatabaseConfigurationError("Configure DATABASE_URL com a URI real do PostgreSQL")
    return value


def _ssl_context(host):
    context = ssl.create_default_context()
    ca_file = os.environ.get("DATABASE_SSL_CA_FILE")
    if ca_file:
        context.load_verify_locations(cafile=ca_file)
    elif host.endswith(".pooler.supabase.com"):
        context.load_verify_locations(cadata=SUPABASE_ROOT_CA)
    if host.endswith(".pooler.supabase.com"):
        # O intermediário do pooler Supabase não tem Key Usage. Python 3.13+
        # o rejeita em modo X.509 estrito; CA e hostname continuam verificados.
        context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return context


def _connect():
    binding = getattr(worker_env(), "HYPERDRIVE", None)
    if binding is not None:
        options = dict(
            user=binding.user,
            password=binding.password,
            host=binding.host,
            port=int(binding.port),
            database=binding.database,
            ssl_context=False,
            timeout=10,
        )
    else:
        parts = urlparse(_database_url())
        if parts.scheme not in ("postgres", "postgresql") or not parts.hostname:
            raise DatabaseConfigurationError("DATABASE_URL deve ser uma URL PostgreSQL válida")
        if parts.hostname == "host":
            raise DatabaseConfigurationError("DATABASE_URL ainda usa o servidor de exemplo 'host'; informe o endereço real do PostgreSQL")
        try:
            port = parts.port or 5432
        except ValueError as error:
            raise DatabaseConfigurationError("DATABASE_URL tem uma porta inválida") from error
        local = parts.hostname in ("localhost", "127.0.0.1", "::1")
        options = dict(
            user=unquote(parts.username or ""),
            password=unquote(parts.password or ""),
            host=parts.hostname,
            port=port,
            database=unquote(parts.path.lstrip("/") or "postgres"),
            ssl_context=False if local else _ssl_context(parts.hostname),
            timeout=10,
        )
    started = perf_counter()
    try:
        return pg8000.dbapi.connect(**options)
    except (pg8000.dbapi.InterfaceError, pg8000.dbapi.DatabaseError) as error:
        raise DatabaseUnavailableError("Não foi possível conectar ao PostgreSQL; confira DATABASE_URL, acesso à rede e se o banco está ativo") from error
    finally:
        if has_request_context():
            g.db_connect_ms = g.get('db_connect_ms', 0) + (perf_counter() - started) * 1000


def close_request_connection(error=None):
    connection = g.pop('db_connection', None)
    if connection is not None:
        connection.close()


@contextmanager
def transaction():
    # Reutiliza o socket somente dentro da requisição. Commits e rollbacks
    # continuam nos mesmos limites; não há conexão global entre usuários.
    scoped = has_request_context()
    connection = g.get('db_connection') if scoped else None
    if connection is None:
        connection = _connect()
        if scoped:
            g.db_connection = connection
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        if not scoped:
            connection.close()


def _query(cursor, sql, parameters):
    started = perf_counter()
    try:
        cursor.execute(sql, parameters)
    finally:
        if has_request_context():
            g.db_query_ms = g.get('db_query_ms', 0) + (perf_counter() - started) * 1000
            g.db_queries = g.get('db_queries', 0) + 1


def one(connection, sql, parameters=()):
    cursor = connection.cursor()
    try:
        _query(cursor, sql, parameters)
        row = cursor.fetchone()
        return dict(zip((col[0] for col in cursor.description), row)) if row else None
    finally:
        cursor.close()


def all_rows(connection, sql, parameters=()):
    cursor = connection.cursor()
    try:
        _query(cursor, sql, parameters)
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    finally:
        cursor.close()


def execute(connection, sql, parameters=()):
    cursor = connection.cursor()
    try:
        _query(cursor, sql, parameters)
        return cursor.rowcount
    finally:
        cursor.close()
