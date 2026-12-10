"""API REST da área de administradores do Ergon."""
from datetime import date, datetime
import os
from urllib.parse import quote
from zoneinfo import ZoneInfo
from time import perf_counter

import pg8000.exceptions
import jwt
from flask import Flask, g, jsonify, request
from flask.json.provider import DefaultJSONProvider
from flask_mail import Mail, Message

import auth
from config import setting, worker_env
from db import DatabaseConfigurationError, DatabaseUnavailableError, close_request_connection
import services
import tenant_auth
import tenant_services

app = Flask(__name__)
app.teardown_request(close_request_connection)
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
        response.headers['Access-Control-Max-Age'] = '600'
        response.headers['Access-Control-Expose-Headers'] = 'Server-Timing'
        response.headers['Vary'] = 'Origin'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Cache-Control'] = 'no-store'
    if hasattr(g, 'request_started'):
        elapsed = (perf_counter() - g.request_started) * 1000
        response.headers['Server-Timing'] = (
            f'app;dur={elapsed:.1f}, connect;dur={g.get("db_connect_ms", 0):.1f}, '
            f'db;dur={g.get("db_query_ms", 0):.1f};desc="{g.get("db_queries", 0)} consultas"'
        )
    return response


@app.before_request
def preflight():
    g.request_started = perf_counter()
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
    if user.get('kind') != 'admin':
        raise auth.AccessError('Acesso restrito à administração Ergon', 403)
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


def send_worker_mail(mailer, target, subject, body_text):
    from pyodide.ffi import run_sync

    run_sync(mailer.sendEmail(target, subject, body_text))


def send_link(target, kind, token):
    base = setting('PUBLIC_FRONTEND_URL', '').rstrip('/')
    server = setting('MAIL_SERVER', '')
    sender = setting('MAIL_DEFAULT_SENDER', '')
    if not base or not server or not sender:
        raise services.RuleError('Configure PUBLIC_FRONTEND_URL e SMTP para enviar emails', 503)
    param = 'redefinir' if kind == 'Recuperacao' else 'convite'
    url = f'{base}/?{param}={quote(token)}'
    subject = 'Recuperação de senha — Ergon' if kind == 'Recuperacao' else 'Convite para cadastro — Ergon'
    send_message(target, subject, f'Acesse o link para continuar no Ergon:\n{url}\n')


def send_message(target, subject, body_text):
    try:
        if worker_env() is None:
            mail.send(Message(subject, recipients=[target], body=body_text))
        else:
            mailer = getattr(worker_env(), 'MAILER', None)
            if mailer is None:
                raise RuntimeError('Binding MAILER não configurado')
            send_worker_mail(mailer, target, subject, body_text)
    except Exception as error:
        app.logger.error('Falha no envio do email (%s): %s', type(error).__name__, error)
        raise services.RuleError('Não foi possível enviar o email; tente novamente', 503) from error


@app.get('/api/health')
def health():
    return {'status': 'ok'}


@app.post('/api/interno/cobrancas')
def scheduled_charges():
    try:
        payload = jwt.decode(bearer(), auth.secret(), algorithms=['HS256'], options={'require':['kind','iat','exp']})
        if payload['kind'] != 'cron':
            raise ValueError()
    except (jwt.InvalidTokenError, ValueError):
        raise auth.AccessError('Acesso não autorizado ao agendamento', 401) from None
    return services.generate_due_charges()


@app.post('/api/auth/login')
def login():
    data = body()
    if data.get('area') == 'assistencia':
        return tenant_auth.login(services.email_value(data), services.password_value(data))
    return auth.login(services.email_value(data), services.password_value(data))


@app.post('/api/auth/selecionar-assistencia')
def select_tenant():
    return tenant_auth.choose(body())


@app.post('/api/auth/logout')
def logout():
    auth.logout(bearer())
    return ('', 204)


@app.get('/api/auth/me')
def me():
    return auth.principal(bearer())


@app.put('/api/auth/senha')
def change_password():
    return auth.change_password(bearer(), body())


@app.post('/api/auth/recuperar')
def recover():
    data = body()
    if data.get('area') == 'assistencia':
        return tenant_auth.recover(data, send_link)
    return services.recover_password(data, send_link)


@app.post('/api/auth/redefinir/<token>')
def reset(token):
    if token.startswith('op.'):
        return tenant_auth.reset(token, body())
    return services.reset_password(token, body())


@app.get('/api/convites/<token>')
def invitation(token):
    if token.startswith('op.'):
        return tenant_auth.invitation(token)
    return services.invitation(token)


@app.post('/api/convites/<token>/aceitar')
def accept_invitation(token):
    if token.startswith('op.'):
        return tenant_services.accept_invite(token, body()), 201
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
    month = request.args.get('mes')
    if month is not None:
        month, year = period()
    return services.dashboard(year, month)


@app.get('/api/assistencias')
def assistances():
    actor()
    return services.list_assistances(request.args.get('ativo', 'ativos'))


@app.get('/api/assistencias/opcoes')
def assistance_choices():
    actor()
    return services.assistance_choices(request.args.get('busca', ''))


@app.get('/api/assistencias/<int:assistance_id>')
def assistance(assistance_id):
    actor()
    return services.assistance(assistance_id)


@app.put('/api/assistencias/<int:assistance_id>')
def update_assistance(assistance_id):
    actor()
    return services.update_assistance(assistance_id, body())


@app.post('/api/assistencias/<int:assistance_id>/cobrancas')
def create_ad_hoc_charge(assistance_id):
    actor()
    raise services.RuleError('A criação de cobranças avulsas foi removida', 410)


@app.delete('/api/assistencias/<int:assistance_id>')
def delete_assistance(assistance_id):
    return services.deactivate_assistance(actor(master=True), assistance_id)


@app.get('/api/cobrancas')
def charges():
    actor()
    services.generate_due_charges()
    month, year = period()
    assistance_id = request.args.get('assistencia')
    if assistance_id is not None:
        assistance_id = services.positive_id(assistance_id, 'Assistência')
    return services.charges(month, year, assistance_id)


@app.get('/api/cobrancas/projecao')
def project_charges():
    actor()
    month, year = period()
    return services.project_charges(month, year)


@app.route('/api/cobrancas/periodo', methods=['GET', 'DELETE'])
def charge_period():
    user = actor(master=request.method == 'DELETE')
    month, year = period()
    if request.method == 'DELETE':
        return services.delete_charge_period(user, month, year, body())
    return services.charge_period(month, year)


@app.get('/api/cobrancas/<int:charge_id>')
def charge(charge_id):
    actor()
    return services.charge(charge_id)


@app.delete('/api/cobrancas/selecionadas')
def delete_selected_charges():
    user = actor(master=True)
    month, year = period()
    return services.delete_selected_charges(user, month, year, body())


@app.put('/api/cobrancas/<int:charge_id>')
def update_charge(charge_id):
    actor()
    return services.update_charge(charge_id, body())


@app.delete('/api/cobrancas/<int:charge_id>')
def delete_charge(charge_id):
    return services.delete_charge(actor(master=True), charge_id)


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


def tenant_actor():
    user = auth.principal(bearer())
    if user.get('kind') != 'tenant':
        raise auth.AccessError('Acesso restrito aos usuários da assistência', 403)
    return user


@app.get('/api/operacao/resumo')
def tenant_overview():
    return tenant_services.overview(tenant_actor())


@app.get('/api/operacao/opcoes')
def tenant_lookups():
    return tenant_services.lookups(tenant_actor())


@app.get('/api/operacao/dashboard')
def tenant_dashboard():
    return tenant_services.dashboard(tenant_actor(), request.args)


@app.route('/api/operacao/assistencia', methods=['GET', 'PUT'])
def tenant_business():
    return tenant_services.business(tenant_actor(), body() if request.method == 'PUT' else None)


@app.route('/api/operacao/perfil', methods=['GET', 'PUT', 'DELETE'])
def tenant_profile():
    return tenant_services.profile(tenant_actor(), body() if request.method != 'GET' else None, request.method == 'DELETE', send_link)


@app.post('/api/operacao/convites')
def tenant_invite():
    return tenant_services.invite(tenant_actor(), body(), send_link), 201


@app.post('/api/operacao/chat')
def tenant_chat():
    return tenant_services.chat(tenant_actor(), body())


@app.get('/api/operacao/relatorios/<resource>')
def tenant_report(resource):
    user = tenant_actor()
    tenant_services.premium(user)
    if resource not in ('os','solicitacoes','receitas','despesas','fornecedores'):
        raise services.RuleError('Relatório não encontrado', 404)
    return jsonify(tenant_services.listing(user, resource, request.args))


@app.get('/api/operacao/mensalidades')
def tenant_subscription_charges():
    return jsonify(tenant_services.subscription_charges(tenant_actor(), request.args))


@app.put('/api/operacao/mensalidades/<int:charge_id>/pagamento')
def tenant_subscription_payment(charge_id):
    return tenant_services.pay_subscription(tenant_actor(),charge_id,body())


@app.route('/api/operacao/<resource>', methods=['GET', 'POST'])
def tenant_collection(resource):
    user = tenant_actor()
    if request.method == 'GET':
        return jsonify(tenant_services.listing(user, resource, request.args))
    return tenant_services.save(user, resource, body(), send_link=send_link, send_message=send_message), 201


@app.route('/api/operacao/<resource>/<int:record_id>', methods=['GET', 'PUT', 'DELETE'])
def tenant_record(resource, record_id):
    user = tenant_actor()
    if request.method == 'GET':
        return tenant_services.detail(user, resource, record_id)
    if request.method == 'DELETE':
        return tenant_services.deactivate(user, resource, record_id)
    return tenant_services.save(user, resource, body(), record_id, send_link, send_message)


@app.post('/api/operacao/os/<int:order_id>/pagamento')
def tenant_payment(order_id):
    return tenant_services.pay(tenant_actor(), order_id, body(), send_message)


@app.route('/api/operacao/clientes/<int:client_id>/lembrete', methods=['GET', 'POST'])
def tenant_payment_reminder(client_id):
    return tenant_services.payment_reminder(tenant_actor(), client_id,
                                            body() if request.method == 'POST' else None, send_message)


@app.post('/api/operacao/solicitacoes/<int:request_id>/respostas')
def tenant_reply(request_id):
    return tenant_services.reply(tenant_actor(), request_id, body()), 201


@app.get('/api/operacao/solicitacoes/sincronizacao')
def tenant_request_revision():
    response=jsonify(tenant_services.request_revision(tenant_actor()))
    response.headers['Cache-Control']='no-store'
    return response


if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1')
