"""API REST da área de administradores do Ergon."""
from datetime import date, datetime
from email.message import EmailMessage
import os
import smtplib
from urllib.parse import quote
from zoneinfo import ZoneInfo

import pg8000.exceptions
from flask import Flask, jsonify, request
from flask.json.provider import DefaultJSONProvider
from flask_mail import Mail, Message

import auth
from config import setting, worker_env
from db import DatabaseConfigurationError, DatabaseUnavailableError
import services

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 64 * 1024
app.config.update(
    MAIL_SERVER=os.environ.get('MAIL_SERVER', ''),
    MAIL_PORT=int(os.environ.get('MAIL_PORT', '587')),
    MAIL_USE_TLS=os.environ.get('MAIL_USE_TLS', 'true').lower() == 'true',
    MAIL_USERNAME=os.environ.get('MAIL_USERNAME'),
    MAIL_PASSWORD=os.environ.get('MAIL_PASSWORD'),
    MAIL_DEFAULT_SENDER=os.environ.get('MAIL_DEFAULT_SENDER'),
)
mail = Mail(app)


class ISOJSONProvider(DefaultJSONProvider):
    def default(self, value):
        if isinstance(value, date) and not isinstance(value, datetime):
            return value.isoformat()
        return super().default(value)


app.json = ISOJSONProvider(app)


@app.after_request
def response_headers(response):
    origin = setting('FRONTEND_ORIGIN', 'http://localhost:5173')
    if request.headers.get('Origin') == origin:
        response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Headers'] = 'Authorization, Content-Type'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
        response.headers['Vary'] = 'Origin'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.before_request
def preflight():
    if request.method == 'OPTIONS':
        return ('', 204)


@app.errorhandler(services.RuleError)
@app.errorhandler(auth.AccessError)
def rule_error(error):
    return jsonify({'erro': str(error)}), error.status


@app.errorhandler(DatabaseConfigurationError)
@app.errorhandler(DatabaseUnavailableError)
def database_error(error):
    app.logger.error('Falha no banco: %s', error)
    return jsonify({'erro': str(error)}), 503


@app.errorhandler(pg8000.exceptions.DatabaseError)
def postgres_error(error):
    detail = error.args[0] if error.args else {}
    code = detail.get('C') if isinstance(detail, dict) else None
    if code in ('23505', '23503', '23514'):
        return jsonify({'erro': 'Dados duplicados ou relacionamento inválido'}), 409
    app.logger.error('Erro PostgreSQL: %s', error)
    return jsonify({'erro': 'Erro ao consultar o banco de dados'}), 500


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise services.RuleError('Envie um objeto JSON')
    return data


def bearer():
    header = request.headers.get('Authorization', '')
    if not header.startswith('Bearer '):
        raise auth.AccessError('Acesso não autenticado', 401)
    return header[7:].strip()


def actor(master=False):
    user = auth.principal(bearer())
    if master:
        services.require_master(user)
    return user


def period():
    today = datetime.now(ZoneInfo('America/Bahia')).date()
    try:
        month = int(request.args.get('mes', today.month))
        year = int(request.args.get('ano', today.year))
    except ValueError:
        raise services.RuleError('Mês ou ano inválido') from None
    if month not in range(1, 13) or year not in range(2000, 10000):
        raise services.RuleError('Mês ou ano inválido')
    return month, year


def send_link(target, kind, token):
    base = setting('PUBLIC_FRONTEND_URL', '').rstrip('/')
    server = setting('MAIL_SERVER', '')
    sender = setting('MAIL_DEFAULT_SENDER', '')
    if not base or not server or not sender:
        raise services.RuleError('Configure PUBLIC_FRONTEND_URL e SMTP para enviar emails', 503)
    param = 'redefinir' if kind == 'Recuperacao' else 'convite'
    url = f'{base}/?{param}={quote(token)}'
    subject = 'Recuperação de senha — Ergon' if kind == 'Recuperacao' else 'Convite para cadastro — Ergon'
    body_text = f'Acesse o link para continuar no Ergon:\n{url}\n'
    try:
        if worker_env() is None:
            mail.send(Message(subject, recipients=[target], body=body_text))
        else:
            message = EmailMessage()
            message['Subject'] = subject
            message['From'] = sender
            message['To'] = target
            message.set_content(body_text)
            with smtplib.SMTP(server, int(setting('MAIL_PORT', '587')), timeout=10) as smtp:
                if setting('MAIL_USE_TLS', 'true').lower() == 'true':
                    smtp.starttls()
                username = setting('MAIL_USERNAME', '')
                if username:
                    smtp.login(username, setting('MAIL_PASSWORD', ''))
                smtp.send_message(message)
    except Exception as error:
        app.logger.error('Falha no envio do email: %s', error)
        raise services.RuleError('Não foi possível enviar o email; tente novamente', 503) from error


@app.get('/api/health')
def health():
    return {'status': 'ok'}


@app.post('/api/auth/login')
def login():
    data = body()
    return auth.login(services.email_value(data), services.password_value(data))


@app.post('/api/auth/logout')
def logout():
    auth.logout(bearer())
    return ('', 204)


@app.get('/api/auth/me')
def me():
    return actor()


@app.post('/api/auth/recuperar')
def recover():
    return services.recover_password(body(), send_link)


@app.post('/api/auth/redefinir/<token>')
def reset(token):
    return services.reset_password(token, body())


@app.get('/api/convites/<token>')
def invitation(token):
    return services.invitation(token)


@app.post('/api/convites/<token>/aceitar')
def accept_invitation(token):
    return services.accept_invite(token, body()), 201


@app.post('/api/convites/assistencia')
def invite_assistance():
    return services.create_invite(actor(), body(), 'Assistencia', send_link), 201


@app.post('/api/convites/administrador')
def invite_administrator():
    return services.create_invite(actor(master=True), body(), 'Administrador', send_link), 201


@app.get('/api/planos/publicos')
def public_plans():
    return services.plans(active_only=True)


@app.get('/api/planos')
def plans():
    actor()
    return services.plans()


@app.post('/api/planos')
def create_plan():
    return services.save_plan(actor(master=True), body()), 201


@app.put('/api/planos/<int:plan_id>')
def update_plan(plan_id):
    return services.save_plan(actor(master=True), body(), plan_id)


@app.get('/api/resumo')
def overview():
    actor()
    services.generate_due_charges()
    return services.overview()


@app.get('/api/dashboard')
def dashboard():
    actor()
    services.generate_due_charges()
    try:
        year = int(request.args.get('ano', datetime.now(ZoneInfo('America/Bahia')).year))
    except ValueError:
        raise services.RuleError('Ano inválido') from None
    return services.dashboard(year)


@app.get('/api/assistencias')
def assistances():
    actor()
    return services.list_assistances(request.args.get('ativo', 'ativos'))


@app.get('/api/assistencias/<int:assistance_id>')
def assistance(assistance_id):
    actor()
    return services.assistance(assistance_id)


@app.put('/api/assistencias/<int:assistance_id>')
def update_assistance(assistance_id):
    actor()
    return services.update_assistance(assistance_id, body())


@app.delete('/api/assistencias/<int:assistance_id>')
def delete_assistance(assistance_id):
    return services.deactivate_assistance(actor(master=True), assistance_id)


@app.get('/api/cobrancas')
def charges():
    actor()
    services.generate_due_charges()
    month, year = period()
    return services.charges(month, year)


@app.post('/api/cobrancas/gerar')
def generate_charges():
    actor()
    month, year = period()
    return services.generate_charges(month, year)


@app.put('/api/cobrancas/<int:charge_id>/pagamento')
def mark_charge(charge_id):
    actor()
    return services.set_charge_paid(charge_id, body())


@app.get('/api/administradores')
def administrators():
    actor(master=True)
    return services.administrators(request.args.get('ativo', 'ativos'), request.args.get('tipo', 'todos'))


@app.put('/api/administradores/<int:admin_id>')
def update_administrator(admin_id):
    return services.update_administrator(actor(master=True), admin_id, body())


@app.delete('/api/administradores/<int:admin_id>')
def delete_administrator(admin_id):
    return services.deactivate_administrator(actor(master=True), admin_id)


@app.put('/api/me')
def update_profile():
    return services.update_profile(actor(), body())


@app.delete('/api/me')
def delete_profile():
    return services.deactivate_profile(actor(), body())


if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1')
