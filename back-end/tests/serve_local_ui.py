"""Servidor exclusivo dos testes de navegador. Somente banco LOCAL descartável."""
from flask import jsonify
from test_tenant_system import TenantSystemTest
import app

TenantSystemTest.setUpClass()  # Valida banco/host antes de qualquer limpeza.
fixture = TenantSystemTest()


@app.app.get('/_test/emails')
def emails():
    return jsonify(fixture.sent)


if __name__ == '__main__':
    fixture.setUp()
    app.app.run(host='127.0.0.1', port=5011, threaded=True)
