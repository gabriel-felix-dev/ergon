"""Execute diariamente: emite o próximo período no último dia do mês, com vencimento dia 15."""
import services

if __name__ == '__main__':
    result = services.generate_due_charges()
    print(f"{result['geradas']} cobrança(s) gerada(s) para {result['mes']:02d}/{result['ano']}")
