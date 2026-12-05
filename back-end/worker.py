"""Ponto de entrada WSGI para Cloudflare Python Workers."""

from datetime import datetime, timedelta, timezone

import jwt
from workers import WorkerEntrypoint, wsgi

from app import app

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        return await wsgi.fetch(app, request, self.env)

    async def scheduled(self, controller, env, ctx):
        # Usa a mesma ponte WSGI do HTTP, que fornece o contexto síncrono ao pg8000.
        from js import Object, Request
        from pyodide.ffi import to_js

        now = datetime.now(timezone.utc)
        token = jwt.encode({'kind':'cron', 'iat':now, 'exp':now + timedelta(minutes=1)},
                           str(self.env.JWT_SECRET), algorithm='HS256')
        options = to_js({'method':'POST', 'headers':{'Authorization':'Bearer ' + token}}, dict_converter=Object.fromEntries)
        response = await wsgi.fetch(app, Request.new('https://ergon.internal/api/interno/cobrancas', options), self.env)
        if response.status >= 400:
            raise RuntimeError('Falha na emissão automática das cobranças')
