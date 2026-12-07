"""Fase 1 - Regras do jogo e lógica proposicional (fonte única da verdade)."""
from itertools import product

SIMBOLOS = ["🍒", "🍋", "🔔", "⭐", "7️⃣"]

# multiplicador do prêmio sobre a aposta (1 = devolve a aposta, 0 = perde tudo)
PREMIOS = {"TRES_IGUAIS": 10, "DOIS_IGUAIS": 1, "NADA": 0}


def proposicoes(a, b, c):
    """Três proposições sobre os rolos a, b, c."""
    p = (a == b)   # p: rolo 1 igual ao rolo 2
    q = (b == c)   # q: rolo 2 igual ao rolo 3
    r = (a == c)   # r: rolo 1 igual ao rolo 3
    return p, q, r


def classificar(a, b, c):
    """Devolve 'TRES_IGUAIS', 'DOIS_IGUAIS' ou 'NADA'."""
    p, q, r = proposicoes(a, b, c)
    if p and q:                  # p ∧ q  (r vem de graça, por transitividade)
        return "TRES_IGUAIS"
    if p or q or r:              # (p ∨ q ∨ r) ∧ ¬(p ∧ q)
        return "DOIS_IGUAIS"
    return "NADA"                # ¬(p ∨ q ∨ r) ≡ ¬p ∧ ¬q ∧ ¬r   (De Morgan)


def liquido(categoria, premios=PREMIOS):
    """Ganho líquido por 1 de aposta = prêmio recebido - aposta."""
    return premios[categoria] - 1


def verificar_de_morgan():
    """Prova por força bruta (as 8 linhas) de que ¬(p ∨ q ∨ r) ≡ ¬p ∧ ¬q ∧ ¬r."""
    return all(
        (not (p or q or r)) == ((not p) and (not q) and (not r))
        for p, q, r in product([True, False], repeat=3)
    )


def tabela_verdade():
    """Imprime as 8 linhas e marca quais existem de verdade com 3 rolos."""
    reais = {proposicoes(*w) for w in product(SIMBOLOS, repeat=3)}
    print("p      q      r      | 3 iguais  2 iguais  nada   | existe?")
    for p, q, r in product([True, False], repeat=3):
        tres = p and q
        dois = (p or q or r) and not tres
        nada = not (p or q or r)
        existe = "sim" if (p, q, r) in reais else "NÃO (transitividade)"
        print(f"{p!s:<6} {q!s:<6} {r!s:<6} | {tres!s:<9} {dois!s:<9} {nada!s:<6} | {existe}")


if __name__ == "__main__":
    tabela_verdade()
    print("De Morgan verificado nas 8 linhas:", verificar_de_morgan())
