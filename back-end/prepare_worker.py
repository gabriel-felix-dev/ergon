"""Prepara somente os módulos da API para o pacote do Cloudflare Worker."""
from pathlib import Path
import shutil

MODULES = ('worker.py','app.py','auth.py','config.py','db.py','services.py',
           'tenant_auth.py','tenant_services.py','chatbot.py','supabase_ca.py')


def main():
    root = Path(__file__).resolve().parent
    destination = root / '.wrangler' / 'runtime'
    # Esta limpeza se limita à pasta gerada, jamais à raiz ou a diretórios externos.
    if destination.is_symlink() or destination.resolve() != root / '.wrangler' / 'runtime':
        raise RuntimeError('Diretório de empacotamento inválido')
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    for name in MODULES:
        shutil.copyfile(root / name, destination / name)
    print(f'API preparada: {len(MODULES)} módulos; ferramentas locais e testes excluídos.')


if __name__ == '__main__':
    main()
