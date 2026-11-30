"""Configuração local ou binding da requisição em Cloudflare Workers."""

import os

from flask import has_request_context, request


def worker_env():
    if has_request_context():
        return request.environ.get('workers.env')
    return None


def setting(name, default=None):
    env = worker_env()
    if env is not None:
        value = getattr(env, name, None)
        if value is not None:
            return str(value)
    return os.environ.get(name, default)
