"""Mede somente GETs da operação. O token vem de arquivo privado, nunca de argumento.

Exemplo: python tests/benchmark_read_api.py --url https://api.exemplo.com \
    --token-file /caminho/privado/token --output /tmp/ergon-tempos.json
O arquivo de token pode conter o JWT puro ou o JSON da sessão de login.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import subprocess
import tempfile
from urllib.parse import urlparse


def measure(base, token, samples, paths):
    results = {}
    for path in paths:
        timings, sizes, server_timings = [], [], []
        for _ in range(samples):
            # Configuração via stdin: o token não aparece na lista de processos.
            config = 'url = ' + json.dumps(base + '/api' + path) + '\n'
            if path != '/health':
                config += 'header = ' + json.dumps('Authorization: Bearer ' + token) + '\n'
            with tempfile.TemporaryDirectory(prefix='ergon-benchmark-') as directory:
                header_file = Path(directory) / 'headers'
                response = subprocess.run(
                    ['curl', '--config', '-', '--silent', '--show-error', '--max-time', '60',
                     '--dump-header', str(header_file), '--write-out', '\n%{json}'],
                    input=config, text=True, capture_output=True, check=True,
                )
                body, raw_metrics = response.stdout.rsplit('\n', 1)
                metrics = json.loads(raw_metrics)
                if metrics['http_code'] != 200:
                    raise RuntimeError(f'HTTP {metrics["http_code"]} em {path}')
                timings.append(round(metrics['time_total'] * 1000, 1))
                sizes.append(len(body.encode()))
                server_timings.append(next((line.partition(':')[2].strip() for line in header_file.read_text().splitlines()
                                            if line.lower().startswith('server-timing:')), None))
        results[path] = {'samples_ms': timings, 'median_ms': statistics.median(timings),
                         'bytes': sizes[-1], 'server_timing': server_timings}
        print(path, json.dumps(results[path]), flush=True)
    return {'at': datetime.now(timezone.utc).isoformat(), 'base': base, 'results': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    parser.add_argument('--token-file', type=Path, required=True)
    parser.add_argument('--samples', type=int, default=5, choices=range(1, 11))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parsed = urlparse(args.url)
    if parsed.scheme != 'https' and not (parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1')):
        parser.error('Use HTTPS ou servidor local')
    raw = args.token_file.read_text().strip()
    session = json.loads(raw) if raw.startswith('{') else None
    token = session['token'] if session else raw
    if '\n' in token or '\r' in token:
        parser.error('Token inválido')
    paths = ['/health', '/operacao/resumo', '/operacao/opcoes', '/operacao/clientes', '/operacao/os', '/operacao/solicitacoes']
    if session and session.get('usuario', {}).get('categoria') == 'Premium':
        paths.append('/operacao/dashboard')
    result = measure(args.url.rstrip('/'), token, args.samples, paths)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
