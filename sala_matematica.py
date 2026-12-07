"""Fase 6B - Matemática do Modo Sala: o que a teoria prevê ANTES de a sala jogar."""
import numpy as np

from regras import PREMIOS
from teoria import esperanca, variancia
from ruina import matriz_transicao

FICHAS_INICIAIS = 100        # todo jogador começa com 100 fichas
APOSTAS = (2, 5, 10)         # fichas por giro; cada jogador escolhe uma, e ela não muda na corrida
APOSTA_PADRAO = 5
GIROS_MAX = 300              # tamanho da corrida
TETO = 600                   # estado absorvente artificial (na prática, ninguém chega lá)

RTP_TEORICO = 1 + float(esperanca())      # 0,88
SIGMA = float(variancia()) ** 0.5         # 1,925 por giro, medido em apostas


def saldo_inicial(aposta):
    """Saldo inicial medido em APOSTAS: 100 fichas / aposta (2 -> 50, 5 -> 20, 10 -> 10)."""
    return FICHAS_INICIAIS // aposta


def curva_teorica(aposta, giros=GIROS_MAX, premios=PREMIOS):
    """π_n = π_0 · Pⁿ para n = 0..giros, com o saldo medido em apostas.
    Devolve (ruina, media): chance de já ter quebrado e saldo médio (em apostas) após n giros."""
    P = matriz_transicao(TETO, premios)          # a mesma matriz da Fase 4
    estados = np.arange(TETO + 1)
    pi = np.zeros(TETO + 1)
    pi[saldo_inicial(aposta)] = 1.0
    ruina, media = [pi[0]], [pi @ estados]
    for _ in range(giros):
        pi = pi @ P                              # recorrência π(k+1) = π(k) · P
        ruina.append(pi[0])
        media.append(pi @ estados)
    return np.array(ruina), np.array(media)


def tempo_medio_ate_ruina(aposta):
    """Giros esperados até quebrar, sem teto: E[T] = s0 / |E[X]|   (identidade de Wald).
    Como cada derrota tira exatamente 1 aposta, o saldo chega a 0 sem "pular" o zero; então
    s0 + E[T]·E[X] = 0. Dá 50/0,12 = 416,7 (aposta 2), 20/0,12 = 166,7 (5) e 10/0,12 = 83,3 (10).
    Confere com a matriz: ruina.tempo_esperado(TETO)[saldo_inicial(aposta)]."""
    return saldo_inicial(aposta) / -float(esperanca())


_CACHE = {}


def curvas(giros=GIROS_MAX):
    """Teoria para cada tamanho de aposta. O saldo médio já vem em FICHAS."""
    if giros not in _CACHE:
        saida = {}
        for a in APOSTAS:
            ruina, media = curva_teorica(a, giros)
            saida[a] = {"ruina": ruina, "media_fichas": media * a}
        _CACHE[giros] = saida
    return _CACHE[giros]


if __name__ == "__main__":
    print(f"RTP teórico = {RTP_TEORICO:.0%} | σ por giro = {SIGMA:.3f} apostas")
    for a, c in curvas().items():
        r, m = c["ruina"], c["media_fichas"]
        print(f"aposta {a:>2} fichas (saldo inicial {saldo_inicial(a):>2} apostas): "
              f"quebrados no giro 100 = {r[100]:.1%}, 200 = {r[200]:.1%}, 300 = {r[300]:.1%} "
              f"| saldo médio no giro 300 = {m[300]:.1f} fichas "
              f"| giros médios até quebrar (sem teto) = {tempo_medio_ate_ruina(a):.1f}")
