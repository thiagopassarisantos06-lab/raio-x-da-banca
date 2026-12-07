"""Fase 5 - O jogo no terminal, com 'Modo Raio-X' no final da sessão."""
from collections import Counter

from regras import PREMIOS, classificar
from teoria import probabilidades, esperanca
from simulacao import girar, NOMES


def pedir_aposta(saldo):
    """Pede a aposta até receber um valor válido (ou 'x' para sair)."""
    while True:
        txt = input(f"Saldo: {saldo} fichas | aposta (1 a {saldo}) ou 'x' para sair: ").strip().lower()
        if txt == "x":
            return None
        if txt.isdigit() and 1 <= int(txt) <= saldo:
            return int(txt)
        print("  Aposta inválida.")


def raio_x(historico, saldo_inicial, saldo, apostado, recebido):
    """Compara o que aconteceu com você com o que a teoria prevê."""
    n = len(historico)
    if n == 0:
        return
    cont = Counter(cat for _, cat in historico)
    probs = probabilidades()
    e = float(esperanca())
    print()
    print("=== RAIO-X DA SUA SESSÃO ===")
    print(f"Rodadas: {n} | apostado: {apostado} | recebido: {recebido} | saldo: {saldo_inicial} -> {saldo}")
    print(f"{'Resultado':<10} {'Você':>7} {'Teoria':>7}")
    for nome in PREMIOS:
        print(f"{NOMES[nome]:<10} {cont[nome] / n:>7.1%} {float(probs[nome]):>7.1%}")
    print(f"Você recebeu {recebido / apostado:.1%} do que apostou; pela teoria, o retorno é {e + 1:.1%}.")
    print(f"Em média, para cada ficha apostada, a banca fica com {-e:.2f} ficha.")


def jogar(saldo_inicial=100):
    saldo = saldo_inicial
    historico, apostado, recebido = [], 0, 0
    print("RAIO-X DA BANCA  (3 iguais pagam 10x | 2 iguais devolvem a aposta | senão, perde)")
    while saldo > 0:
        aposta = pedir_aposta(saldo)
        if aposta is None:
            break
        rolos = girar()
        cat = classificar(*rolos)
        premio = PREMIOS[cat] * aposta
        saldo += premio - aposta
        apostado += aposta
        recebido += premio
        historico.append((rolos, cat))
        print("   ", " | ".join(rolos), "->", NOMES[cat].upper(), f"(prêmio: {premio})")
    if saldo == 0:
        print("Você quebrou. A banca agradece.")
    raio_x(historico, saldo_inicial, saldo, apostado, recebido)


if __name__ == "__main__":
    jogar()
