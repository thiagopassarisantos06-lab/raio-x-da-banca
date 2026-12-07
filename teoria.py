"""Fase 2 - Teoria exata: conjuntos, contagem, probabilidade, esperança e variância."""
from fractions import Fraction
from itertools import product

from regras import SIMBOLOS, PREMIOS, classificar, liquido


def espaco_amostral():
    """Ω = Σ × Σ × Σ (produto cartesiano): todas as combinações possíveis dos 3 rolos."""
    return set(product(SIMBOLOS, repeat=3))


def eventos():
    """Divide Ω em três eventos (subconjuntos disjuntos que cobrem Ω)."""
    omega = espaco_amostral()
    ev = {"TRES_IGUAIS": set(), "DOIS_IGUAIS": set(), "NADA": set()}
    for w in omega:
        ev[classificar(*w)].add(w)
    return omega, ev


def contagem_por_formula(k=len(SIMBOLOS)):
    """Contagem sem listar nada: princípio multiplicativo, arranjo e combinação."""
    return {
        "TRES_IGUAIS": k,                 # escolher o símbolo repetido: k
        "DOIS_IGUAIS": 3 * k * (k - 1),   # C(3,2) posições do par × k símbolos × (k-1) para o diferente
        "NADA": k * (k - 1) * (k - 2),    # A(k,3): todos diferentes
    }


def probabilidades():
    """P(evento) = |evento| / |Ω| (probabilidade clássica), em frações exatas."""
    omega, ev = eventos()
    return {nome: Fraction(len(s), len(omega)) for nome, s in ev.items()}


def esperanca(premios=PREMIOS):
    """E[X] = Σ p_i · x_i, onde X é o ganho líquido por 1 de aposta."""
    return sum(p * liquido(nome, premios) for nome, p in probabilidades().items())


def variancia(premios=PREMIOS):
    """Var(X) = E[X²] - (E[X])²."""
    ex2 = sum(p * liquido(nome, premios) ** 2 for nome, p in probabilidades().items())
    return ex2 - esperanca(premios) ** 2


if __name__ == "__main__":
    omega, ev = eventos()
    formula = contagem_por_formula()
    probs = probabilidades()
    print(f"|Ω| = {len(omega)}  (= {len(SIMBOLOS)}³)")
    for nome, s in ev.items():
        assert len(s) == formula[nome]                      # a lista bate com a fórmula
        print(f"{nome:<12} |evento| = {len(s):>3}   P = {probs[nome]:>5} = {float(probs[nome]):.2%}")
    assert sum(len(s) for s in ev.values()) == len(omega)    # cobrem Ω
    nomes = list(ev)
    for i in range(3):
        for j in range(i + 1, 3):
            assert not (ev[nomes[i]] & ev[nomes[j]])         # disjuntos
    e = esperanca()
    print(f"E[X] = {e} = {float(e):+.4f} ficha por ficha apostada")
    print(f"RTP (retorno ao jogador) = {float(e) + 1:.1%} | margem da banca = {-float(e):.1%}")
    print(f"Var(X) = {float(variancia()):.4f} | desvio-padrão = {float(variancia()) ** 0.5:.4f}")
