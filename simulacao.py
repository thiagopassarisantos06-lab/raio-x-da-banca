"""Fase 3 - Simulação de Monte Carlo, Lei dos Grandes Números e falácia do apostador."""
import random
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # gera PNG sem abrir janela
import matplotlib.pyplot as plt

from regras import SIMBOLOS, PREMIOS, classificar, liquido
from teoria import probabilidades, esperanca

SAIDAS = Path(__file__).parent / "saidas"
SAIDAS.mkdir(exist_ok=True)
NOMES = {"TRES_IGUAIS": "3 iguais", "DOIS_IGUAIS": "2 iguais", "NADA": "nada"}


def girar():
    """Sorteia os 3 rolos, de forma uniforme e independente."""
    return tuple(random.choice(SIMBOLOS) for _ in range(3))


def simular(n, premios=PREMIOS):
    """Joga n rodadas (sem input!). Devolve contagem por categoria e a média móvel do líquido."""
    cont = Counter()
    soma = 0
    media_movel = []
    for i in range(1, n + 1):
        cat = classificar(*girar())
        cont[cat] += 1
        soma += liquido(cat, premios)
        media_movel.append(soma / i)
    return cont, media_movel


def comparar(n=10_000, semente=None):
    """Tabela teoria x simulação."""
    if semente is not None:
        random.seed(semente)
    cont, media_movel = simular(n)
    probs = probabilidades()
    print(f"{'Resultado':<10} {'Teoria':>8} {'Simulação':>10} {'Diferença':>10}")
    for nome in PREMIOS:
        teo, sim = float(probs[nome]), cont[nome] / n
        print(f"{NOMES[nome]:<10} {teo:>8.2%} {sim:>10.2%} {sim - teo:>+10.2%}")
    print(f"Líquido médio por rodada: teoria {float(esperanca()):+.4f} | simulação {media_movel[-1]:+.4f}")
    return cont, media_movel


def grafico_barras(cont, n):
    """Barras lado a lado: teoria x simulação."""
    probs = probabilidades()
    nomes = list(PREMIOS)
    teo = [float(probs[k]) * 100 for k in nomes]
    sim = [cont[k] / n * 100 for k in nomes]
    x = range(len(nomes))
    plt.figure(figsize=(7, 4))
    plt.bar([i - 0.2 for i in x], teo, width=0.4, label="Teoria", color="#9aa0a6")
    plt.bar([i + 0.2 for i in x], sim, width=0.4, label=f"Simulação ({n:,} rodadas)".replace(",", "."), color="#1f6feb")
    plt.xticks(list(x), [NOMES[k] for k in nomes])
    plt.ylabel("% das rodadas")
    plt.title("A simulação reproduz a teoria")
    plt.legend()
    plt.savefig(SAIDAS / "grafico_teoria_vs_simulacao.png", dpi=150, bbox_inches="tight")
    plt.close()


def grafico_convergencia(media_movel):
    """Lei dos Grandes Números: a média móvel se aproxima de E[X]."""
    e = float(esperanca())
    plt.figure(figsize=(7, 4))
    plt.semilogx(range(1, len(media_movel) + 1), media_movel, color="#1f6feb", label="Média móvel do líquido")
    plt.axhline(e, color="#d93025", linestyle="--", label=f"E[X] = {e:+.2f}")
    plt.xlabel("Número de rodadas (escala log)")
    plt.ylabel("Ganho líquido médio por rodada")
    plt.title("Lei dos Grandes Números: a média converge para a esperança")
    plt.legend()
    plt.savefig(SAIDAS / "grafico_convergencia.png", dpi=150, bbox_inches="tight")
    plt.close()


def falacia_do_apostador(n=300_000, k=5):
    """Depois de k derrotas seguidas, a chance de NÃO perder muda? (probabilidade condicional)"""
    streak = 0                      # derrotas seguidas até agora
    depois = nao_perdeu_depois = 0  # rodadas que vieram após >= k derrotas
    nao_perdeu_total = 0
    for _ in range(n):
        ok = classificar(*girar()) != "NADA"
        nao_perdeu_total += ok
        if streak >= k:
            depois += 1
            nao_perdeu_depois += ok
        streak = 0 if ok else streak + 1
    return nao_perdeu_depois / depois, depois, nao_perdeu_total / n


def trajetorias(jogadores=10, rodadas=300, saldo_inicial=50, premios=PREMIOS):
    """Saldo de cada jogador rodada a rodada (quem chega a 0 fica em 0)."""
    caminhos = []
    for _ in range(jogadores):
        s, caminho = saldo_inicial, [saldo_inicial]
        for _ in range(rodadas):
            if s > 0:
                s = max(s + liquido(classificar(*girar()), premios), 0)
            caminho.append(s)
        caminhos.append(caminho)
    return caminhos


def grafico_trajetorias(caminhos):
    """'Espaguete': a mesma máquina, vários jogadores."""
    plt.figure(figsize=(7, 4))
    for c in caminhos:
        plt.plot(c, color="#1f6feb", alpha=0.45, linewidth=1)
    plt.axhline(caminhos[0][0], color="#9aa0a6", linestyle=":")
    plt.xlabel("Rodada")
    plt.ylabel("Saldo (fichas)")
    plt.title(f"{len(caminhos)} jogadores, mesma máquina: queda média, muita variação")
    plt.savefig(SAIDAS / "grafico_trajetorias.png", dpi=150, bbox_inches="tight")
    plt.close()


if __name__ == "__main__":
    random.seed(2026)                      # resultados reproduzíveis (tire a linha para variar)
    N = 10_000
    cont, _ = comparar(N)
    grafico_barras(cont, N)
    _, media_movel = simular(100_000)
    grafico_convergencia(media_movel)
    print()
    print("Erro do líquido médio por tamanho da amostra:")
    e = float(esperanca())
    for m in (100, 1_000, 10_000, 100_000):
        print(f"  n = {m:>7,}: média = {media_movel[m - 1]:+.4f} | erro = {abs(media_movel[m - 1] - e):.4f}".replace(",", "."))
    p_cond, casos, p_geral = falacia_do_apostador()
    print()
    print(f"P(não perder) = {p_geral:.3f} | P(não perder | 5 derrotas seguidas) = {p_cond:.3f}  ({casos} casos)")
    grafico_trajetorias(trajetorias())
    print("Gráficos salvos em", SAIDAS)
