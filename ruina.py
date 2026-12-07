"""Fase 4 - Ruína do apostador: cadeia de Markov, matrizes, sistema linear e recorrência."""
import random
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from regras import PREMIOS, classificar, liquido
from teoria import probabilidades
from simulacao import girar

SAIDAS = Path(__file__).parent / "saidas"
SAIDAS.mkdir(exist_ok=True)


def matriz_transicao(meta, premios=PREMIOS):
    """P[i, j] = probabilidade de ir do saldo i ao saldo j em UMA rodada (saldo medido em apostas).
    Estados 0..meta. 0 (quebrou) e meta (objetivo) são absorventes: P[0,0] = P[meta,meta] = 1.
    Para 0 < i < meta:  P[i, j] = P( min(meta, i + X) = j ), onde X é o ganho líquido da rodada
    (o que passaria da meta é descartado, por isso a soma de cada linha continua 1)."""
    probs = probabilidades()
    P = np.zeros((meta + 1, meta + 1))
    P[0, 0] = P[meta, meta] = 1.0
    for i in range(1, meta):
        for nome, p in probs.items():
            j = min(max(i + liquido(nome, premios), 0), meta)   # não passa de 'meta'
            P[i, j] += float(p)
    return P


def prob_ruina(meta, premios=PREMIOS):
    """Resolve o sistema linear (I - Q)·x = r.
    Devolve v, com v[i] = P(quebrar antes de chegar à meta | saldo inicial i)."""
    P = matriz_transicao(meta, premios)
    Q = P[1:meta, 1:meta]            # de estado transiente para estado transiente
    r = P[1:meta, 0]                 # de cada estado transiente direto para a ruína
    x = np.linalg.solve(np.eye(meta - 1) - Q, r)
    return np.concatenate(([1.0], x, [0.0]))


def tempo_esperado(meta, premios=PREMIOS):
    """Quantos giros, em média, até o jogo ACABAR (quebrar OU chegar à meta), partindo de cada saldo.
    Matriz fundamental N = (I - Q)⁻¹ (Grinstead e Snell); o vetor de tempos é t = N·1,
    que se obtém resolvendo (I - Q)·t = 1, sem inverter a matriz.
    Devolve t, com t[i] = giros esperados partindo do saldo i (t[0] = t[meta] = 0)."""
    P = matriz_transicao(meta, premios)
    Q = P[1:meta, 1:meta]
    t = np.linalg.solve(np.eye(meta - 1) - Q, np.ones(meta - 1))
    return np.concatenate(([0.0], t, [0.0]))


def distribuicao(saldo_inicial, meta, n, premios=PREMIOS):
    """π_n = π_0 · Pⁿ  (vem da recorrência π_(k+1) = π_k · P)."""
    P = matriz_transicao(meta, premios)
    pi0 = np.zeros(meta + 1)
    pi0[saldo_inicial] = 1.0
    return pi0 @ np.linalg.matrix_power(P, n)


def simular_jogadores(saldo_inicial, meta, jogadores=2000, rodadas=None, premios=PREMIOS, duracoes=False):
    """Cada jogador joga até quebrar, chegar à meta (ou até 'rodadas'). Devolve os saldos finais
    (com duracoes=True, devolve também quantos giros cada jogador deu: o par (finais, giros))."""
    finais, giros = [], []
    for _ in range(jogadores):
        s, t = saldo_inicial, 0
        while 0 < s < meta and (rodadas is None or t < rodadas):
            s = min(s + liquido(classificar(*girar()), premios), meta)
            t += 1
        finais.append(s)
        giros.append(t)
    return (np.array(finais), np.array(giros)) if duracoes else np.array(finais)


def grafico_ruina(meta, pontos_mc):
    """Probabilidade de quebrar x saldo inicial: sistema linear (linha) e simulação (pontos)."""
    v = prob_ruina(meta)
    plt.figure(figsize=(7, 4))
    plt.plot(range(meta + 1), v * 100, color="#1f6feb", label="Sistema linear (exato)")
    plt.scatter(list(pontos_mc), [pontos_mc[s] * 100 for s in pontos_mc], color="#d93025", zorder=3,
                label="Simulação (jogadores)")
    plt.xlabel(f"Saldo inicial (em apostas) — meta: {meta}")
    plt.ylabel("Chance de quebrar antes da meta (%)")
    plt.title("Quanto menor o saldo inicial, mais certa a ruína")
    plt.legend()
    plt.savefig(SAIDAS / "grafico_ruina.png", dpi=150, bbox_inches="tight")
    plt.close()


def grafico_distribuicao(saldo_inicial, meta, n, finais):
    """Onde estão os jogadores depois de n rodadas: matriz de transição (barras) x simulação (pontos)."""
    pi_n = distribuicao(saldo_inicial, meta, n)
    emp = np.bincount(finais, minlength=meta + 1) / len(finais)
    plt.figure(figsize=(7, 4))
    plt.bar(range(meta + 1), pi_n * 100, color="#9aa0a6", label=f"Teoria: π₀·Pⁿ (n = {n})")
    plt.plot(range(meta + 1), emp * 100, "o", color="#1f6feb", markersize=3, label="Simulação")
    plt.xlabel("Saldo (em apostas)")
    plt.ylabel("% dos jogadores")
    plt.title(f"Saldo dos jogadores após {n} rodadas")
    plt.legend()
    plt.savefig(SAIDAS / "grafico_distribuicao.png", dpi=150, bbox_inches="tight")
    plt.close()


if __name__ == "__main__":
    random.seed(2026)
    S0, META, N = 50, 100, 200
    P = matriz_transicao(META)
    assert np.allclose(P.sum(axis=1), 1.0)            # cada linha soma 1 (matriz estocástica)
    v = prob_ruina(META)
    print(f"Chance de quebrar partindo de {S0} (meta {META}): {v[S0]:.2%}  | de dobrar: {1 - v[S0]:.2%}")

    t = tempo_esperado(META)
    print(f"Giros até o jogo acabar (quebrar ou chegar à meta), partindo de {S0}: {t[S0]:.2f} em média")

    mc = {}
    for s0 in (10, 30, 50, 70, 90):
        finais_mc, giros_mc = simular_jogadores(s0, META, jogadores=1500, duracoes=True)
        mc[s0] = float((finais_mc == 0).mean())
        print(f"  saldo inicial {s0:>2}: ruína, sistema linear {v[s0]:.3f} | simulação {mc[s0]:.3f}"
              f"   ||   giros até acabar, matriz {t[s0]:.1f} | simulação {giros_mc.mean():.1f}")
    grafico_ruina(META, mc)

    finais = simular_jogadores(S0, META, jogadores=3000, rodadas=N)
    pi_n = distribuicao(S0, META, N)
    print(f"Após {N} rodadas: quebrados teoria {pi_n[0]:.3f} | simulação {(finais == 0).mean():.3f}"
          f" || média do saldo teoria {pi_n @ np.arange(META + 1):.1f} | simulação {finais.mean():.1f}")
    grafico_distribuicao(S0, META, N, finais)
    limite = distribuicao(S0, META, 20_000)
    print(f"π_n[0] com n = 20.000: {limite[0]:.4f} (tende à chance de ruína {v[S0]:.4f})")
