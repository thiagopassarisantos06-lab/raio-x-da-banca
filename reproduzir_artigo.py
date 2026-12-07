"""Reproduz, seção por seção, os números do artigo "Raio-X da Banca" (III Simpósio, 2026-2).

    python reproduzir_artigo.py            # tudo: uns 10 segundos (até 1 minuto em computador mais lento)
    python reproduzir_artigo.py --rapido   # só os números exatos (teoria, matriz P, sistemas lineares): 1 a 2 s

Usa o código do próprio projeto e sementes fixas: random.seed(2026) nas fases 3 e 4; no Modo Sala,
a sala s (s = 0..11) usa a semente 2026 + s.

- Números EXATOS não dependem de sorteio: saem sempre iguais.
- Números SIMULADOS dependem da semente e do gerador de números aleatórios do Python. No ambiente em que
  o artigo foi gerado (Python 3.13) saem iguais aos impressos no artigo; em outra versão do Python,
  diferenças pequenas são normais (a conclusão não muda: teoria ≈ simulação).
No fim, o script confere cada número com o que está escrito no artigo (a vírgula decimal é a do artigo).
"""
import argparse
import math
import platform
import random
import time
from fractions import Fraction

import numpy as np

import regras
import ruina
import sensibilidade
import simulacao
import teoria
from regras import PREMIOS
from sala_matematica import APOSTAS, GIROS_MAX, RTP_TEORICO, SIGMA, TETO, curvas, saldo_inicial, tempo_medio_ate_ruina

SEMENTE = 2026
CONFERENCIAS = []          # (exato?, rótulo, calculado, no artigo)


# ---------------------------------------------------------------- formatação como no artigo
def n(x, casas=2):
    return f"{x:.{casas}f}".replace(".", ",")


def pct(x, casas=2):
    return n(100 * x, casas) + "%"


def mil(k):
    return f"{int(k):,}".replace(",", ".")


def titulo(texto):
    print()
    print("=" * 100)
    print(texto)
    print("=" * 100)


def conferir(exato, rotulo, calculado, no_artigo):
    """Guarda a comparação (texto já formatado) para o resumo final."""
    CONFERENCIAS.append((exato, rotulo, calculado, no_artigo))


# ---------------------------------------------------------------- seção 3: o modelo
def secao_modelo():
    titulo("Seções 3.1 e 3.2 - O modelo: espaço amostral, probabilidades, esperança e variância (exato)")
    omega, ev = teoria.eventos()
    probs = teoria.probabilidades()
    print(f"|Ω| = {len(omega)} (= {len(regras.SIMBOLOS)}³)")
    for nome in PREMIOS:
        print(f"  {nome:<12} {len(ev[nome]):>3} combinações | P = {probs[nome]} = {pct(float(probs[nome]), 0)}"
              f" | prêmio {PREMIOS[nome]}x | líquido {regras.liquido(nome):+d}")
    ao_menos_um = Fraction(len(ev["TRES_IGUAIS"]) + len(ev["DOIS_IGUAIS"]), len(omega))
    print(f"  P(p ∨ q ∨ r) = {ao_menos_um}   (de Morgan: 1 - P(nada) = 1 - {probs['NADA']})")
    E, V = teoria.esperanca(), teoria.variancia()
    sigma = float(V) ** 0.5
    print(f"E[X] = {E} = {n(float(E), 2)} ficha por ficha apostada | retorno (RTP) = {pct(float(1 + E), 0)}")
    print(f"Var(X) = {V} = {n(float(V), 4)} | σ = {n(sigma, 3)} | σ / |E[X]| = {n(sigma / abs(float(E)), 1)}")
    conferir(True, "|Ω|", str(len(omega)), "125")
    conferir(True, "combinações 3 iguais / 2 iguais / nada",
             f"{len(ev['TRES_IGUAIS'])} / {len(ev['DOIS_IGUAIS'])} / {len(ev['NADA'])}", "5 / 60 / 60")
    conferir(True, "E[X]", n(float(E), 2), "-0,12")
    conferir(True, "Var(X)", n(float(V), 4), "3,7056")
    conferir(True, "σ", n(sigma, 3), "1,925")
    conferir(True, "P(p ∨ q ∨ r)", str(ao_menos_um), "13/25")


# ---------------------------------------------------------------- seção 4.1: Monte Carlo e LGN
def secao_simulacao(total=1_000_000):
    titulo(f"Seção 4.1 - Simulação de Monte Carlo ({mil(total)} giros, random.seed({SEMENTE}))")
    random.seed(SEMENTE)
    cont, media_movel = simulacao.simular(total)
    f = {k: cont[k] / total for k in PREMIOS}
    media = media_movel[-1]
    m = 9 * f["TRES_IGUAIS"] - f["NADA"]
    sigma_sim = (81 * f["TRES_IGUAIS"] + f["NADA"] - m * m) ** 0.5
    E = float(teoria.esperanca())
    sigma = float(teoria.variancia()) ** 0.5
    for nome in PREMIOS:
        print(f"  {nome:<12} simulado {pct(f[nome])}  | teoria {pct(float(teoria.probabilidades()[nome]), 0)}")
    print(f"  ganho líquido médio por giro: {n(media, 4)} (teoria {n(E, 2)}) | σ simulado = {n(sigma_sim, 4)}")
    print("  Lei dos Grandes Números: erro da média x faixa de 95% (±1,96·σ/√n)")
    for k in (100, 1_000, 10_000, 100_000, total):
        if k <= total:
            print(f"    n = {mil(k):>9}: média {n(media_movel[k - 1], 4):>8} | erro {n(abs(media_movel[k - 1] - E), 4)}"
                  f" | faixa ±{n(1.96 * sigma / math.sqrt(k), 4)}")
    conferir(False, "simulado: 3 iguais / 2 iguais / nada",
             f"{pct(f['TRES_IGUAIS'])} / {pct(f['DOIS_IGUAIS'])} / {pct(f['NADA'])}", "3,98% / 47,99% / 48,03%")
    conferir(False, "simulado: ganho líquido médio", n(media, 4), "-0,1220")
    conferir(False, "simulado: σ", n(sigma_sim, 4), "1,9210")


def secao_falacia(giros=300_000, k=5):
    titulo(f"Seção 4.2 - Falácia do apostador ({mil(giros)} giros, random.seed({SEMENTE}))")
    random.seed(SEMENTE)
    p_dep, casos, p_geral = simulacao.falacia_do_apostador(giros, k)
    p_teo = 1 - float(teoria.probabilidades()["NADA"])
    ep = math.sqrt(p_teo * (1 - p_teo) / casos)
    print(f"  P(não perder) em todos os giros: {pct(p_geral, 1)} (teoria {pct(p_teo, 0)})")
    print(f"  Giros que vieram depois de pelo menos {k} derrotas seguidas: {mil(casos)} (cada giro é contado UMA vez;")
    print(f"    um giro depois de 7 derrotas e o seguinte, depois de 8, são dois giros distintos, ambos contados)")
    print(f"  P(não perder | {k}+ derrotas seguidas) = {pct(p_dep, 1)} | erro-padrão ≈ {n(100 * ep, 2)} p.p.")
    conferir(False, "falácia: P(não perder | 5+ derrotas) e nº de giros", f"{pct(p_dep, 1)} em {mil(casos)}", "51,7% em 7.889")
    conferir(False, "falácia: P(não perder) geral", pct(p_geral, 1), "52,0%")
    conferir(True, "falácia: erro-padrão (p.p.)", n(100 * ep, 2), "0,56")


# ---------------------------------------------------------------- seção 4.2: ruína do apostador
def distribuicao_soma(giros, premios=PREMIOS):
    """Distribuição EXATA do ganho líquido total em `giros` giros de 1 ficha (convolução repetida)."""
    passos = [(regras.liquido(nome, premios), float(p)) for nome, p in teoria.probabilidades().items()]
    minimo, maximo = -giros, giros * max(s for s, _ in passos)
    d = np.zeros(maximo - minimo + 1)
    d[-minimo] = 1.0
    for _ in range(giros):
        novo = np.zeros_like(d)
        for passo, p in passos:
            if passo >= 0:
                novo[passo:] += p * d[:len(d) - passo]
            else:
                novo[:passo] += p * d[-passo:]
        d = novo
    return np.arange(minimo, maximo + 1), d


def secao_ruina(meta=100, saldo=50, jogadores=1500):
    titulo(f"Seção 4.3 - Ruína do apostador: sistema linear (exato) x simulação (random.seed({SEMENTE}), {mil(jogadores)} jogadores)")
    v = ruina.prob_ruina(meta)
    t = ruina.tempo_esperado(meta)
    print(f"  Partindo de {saldo} fichas, meta {meta}: ruína {pct(v[saldo])} | dobrar {pct(1 - v[saldo])}"
          f" | giros até acabar (quebrar OU chegar à meta) {n(t[saldo], 2)}")
    random.seed(SEMENTE)
    mc = {}
    for s0 in (10, 30, 50, 70, 90):
        finais, giros = ruina.simular_jogadores(s0, meta, jogadores=jogadores, duracoes=True)
        mc[s0] = (float((finais == 0).mean()), float(giros.mean()))
        print(f"  saldo inicial {s0:>2}: ruína exata {pct(v[s0])} | simulada {pct(mc[s0][0])}"
              f"  ||  giros até acabar: exato {n(t[s0], 1)} | simulado {n(mc[s0][1], 1)}")
    valores, d = distribuicao_soma(100)
    lucro, zero, prejuizo = float(d[valores > 0].sum()), float(d[valores == 0].sum()), float(d[valores < 0].sum())
    print(f"  Depois de 100 giros de 1 ficha (exato): lucro {pct(lucro, 1)} | zero {pct(zero, 1)} | prejuízo {pct(prejuizo, 1)}")
    for s0, no_artigo in ((10, "99,75%"), (30, "98,56%"), (70, "83,95%"), (90, "51,55%")):
        conferir(True, f"ruína exata, saldo inicial {s0}", pct(v[s0]), no_artigo)
    conferir(True, "ruína exata, saldo inicial 50", pct(v[50]), "94,94%")
    conferir(True, "chance de dobrar a partir de 50", pct(1 - v[50]), "5,06%")
    conferir(True, "giros até acabar, saldo inicial 50 (matriz)", n(t[50], 2), "373,40")
    conferir(False, "ruína simulada (saldo inicial 50)", pct(mc[50][0]), "95,87%")
    conferir(False, "giros até acabar simulados (saldo inicial 50)", n(mc[50][1], 1), "372,2")
    conferir(True, "100 giros de 1 ficha: lucro / zero / prejuízo", f"{pct(lucro, 1)} / {pct(zero, 1)} / {pct(prejuizo, 1)}",
             "24,6% / 1,5% / 73,9%")


# ---------------------------------------------------------------- seção 4.3: sensibilidade da tabela de pagamentos
def secao_sensibilidade():
    titulo("Seção 4.4 - Sensibilidade da tabela de pagamentos (exato)")
    g_eq = sensibilidade.premio_de_equilibrio()
    print(f"  Prêmio de equilíbrio (E[X] = 0): {g_eq}x a aposta (hoje: {PREMIOS['TRES_IGUAIS']}x); lucro líquido de {g_eq - 1}")
    print("  prêmio | retorno |  E[X]  |  σ/giro | ruína (50 → 100) | giros até acabar")
    linhas = sensibilidade.tabela()
    for L in linhas:
        print(f"   {L['premio']:>3}x  | {pct(L['rtp'], 0):>6}  | {n(L['esperanca'], 2):>6} | {n(L['sigma'], 3):>7} |"
              f" {pct(L['ruina']):>16} | {n(L['giros'], 2):>15}")
    conferir(True, "prêmio de equilíbrio", f"{g_eq}x", "13x")
    conferir(True, "retorno para 10x / 11x / 12x / 13x", " / ".join(pct(L["rtp"], 0) for L in linhas), "88% / 92% / 96% / 100%")
    conferir(True, "ruína (50 → 100) para 10x / 11x / 12x / 13x", " / ".join(pct(L["ruina"]) for L in linhas),
             "94,94% / 85,04% / 69,17% / 51,77%")
    conferir(True, "giros até acabar para 10x / 11x / 12x / 13x", " / ".join(n(L["giros"], 2) for L in linhas),
             "373,40 / 432,59 / 453,84 / 430,68")


# ---------------------------------------------------------------- seção 4.4: Modo Sala
def secao_sala(salas=12, giros=GIROS_MAX):
    from ensaio_sala import distancia_ks            # a mesma conta de Kolmogorov-Smirnov do ensaio
    from sala_nucleo import MAX_JOGADORES, Sala

    titulo(f"Seção 4.5 - Modo Sala: previsão da matriz P x {salas} salas virtuais (sementes {SEMENTE} a {SEMENTE + salas - 1})")
    cv = curvas(giros)
    print("  Previsão da matriz (% de quebrados após g giros) e tempo médio até quebrar:")
    previsao = {}
    for a in APOSTAS:
        previsao[a] = [100 * cv[a]["ruina"][g] for g in (50, 100, 200, 300)]
        t_matriz = ruina.tempo_esperado(TETO)[saldo_inicial(a)]
        print(f"    aposta {a:>2} (saldo {saldo_inicial(a):>2} apostas): " + " / ".join(n(x, 1) for x in previsao[a]) +
              f"  (giros 50/100/200/300) | giros até quebrar: Wald {n(tempo_medio_ate_ruina(a), 1)} | matriz {n(t_matriz, 1)}")
    conferir(True, "previsão da matriz, aposta 2 (giros 50/100/200/300)", " / ".join(n(x, 1) for x in previsao[2]), "0,0 / 1,5 / 24,4 / 47,1")
    conferir(True, "previsão da matriz, aposta 5", " / ".join(n(x, 1) for x in previsao[5]), "21,9 / 52,4 / 76,4 / 86,1")
    conferir(True, "previsão da matriz, aposta 10", " / ".join(n(x, 1) for x in previsao[10]), "62,6 / 79,6 / 90,5 / 94,5")
    conferir(True, "giros médios até quebrar (apostas 2 / 5 / 10)",
             " / ".join(n(tempo_medio_ate_ruina(a), 1) for a in APOSTAS), "416,7 / 166,7 / 83,3")

    ruinas = {a: [] for a in APOSTAS}
    tamanhos = {a: 0 for a in APOSTAS}
    devolvido = giros_totais = 0
    t0 = time.time()
    for s in range(salas):
        sala = Sala(giros_max=giros, semente=SEMENTE + s)
        sala.criar_bots(MAX_JOGADORES - 2)            # 498 jogadores virtuais por sala
        sala.largada()
        sala.passo(giros)
        for j in sala.jogadores.values():
            tamanhos[j.aposta] += 1
            if j.giro_ruina is not None:
                ruinas[j.aposta].append(j.giro_ruina)
        devolvido += sala.devolvido_total
        giros_totais += sala.giros_totais
    print(f"  {mil(sum(tamanhos.values()))} jogadores virtuais simulados em {time.time() - t0:.0f} s")
    quebrados, ks, previstos = {}, {}, {}
    for a in APOSTAS:
        nn = tamanhos[a]
        quebrados[a] = len(ruinas[a])
        previstos[a] = nn * float(cv[a]["ruina"][giros])
        ks[a] = distancia_ks(ruinas[a], nn, cv[a]["ruina"], giros)
        print(f"    aposta {a:>2}: {mil(quebrados[a])} de {mil(nn)} quebraram ({pct(quebrados[a] / nn, 1)}) | a matriz previa "
              f"{n(previstos[a], 0)} ({pct(float(cv[a]['ruina'][giros]), 1)}) | maior distância (KS) D = {n(ks[a], 3)}"
              f" | limite 1,63/√n = {n(1.63 / math.sqrt(nn), 3)}")
    rtp = devolvido / giros_totais
    z = (rtp - RTP_TEORICO) / (SIGMA / math.sqrt(giros_totais))
    print(f"  Devolução da sala: {pct(rtp, 1)} em {mil(giros_totais)} giros (teoria {pct(RTP_TEORICO, 0)}) | z = {n(z, 2)}")
    conferir(False, "quebrados no giro 300 (apostas 2 / 5 / 10)", " / ".join(mil(quebrados[a]) for a in APOSTAS), "948 / 1.710 / 1.877")
    conferir(True, "previstos pela matriz (apostas 2 / 5 / 10)", " / ".join(mil(round(previstos[a])) for a in APOSTAS), "938 / 1.716 / 1.883")
    conferir(False, "distância KS (apostas 2 / 5 / 10)", " / ".join(n(ks[a], 3) for a in APOSTAS), "0,012 / 0,019 / 0,012")
    conferir(False, "devolução da sala e giros", f"{pct(rtp, 1)} em {mil(giros_totais)}", "87,8% em 895.004")
    conferir(False, "z da devolução", n(z, 2), "-1,11")


# ---------------------------------------------------------------- resumo
def resumo():
    titulo("Conferência com o artigo")
    falhas = 0
    for exato, rotulo, calculado, no_artigo in CONFERENCIAS:
        ok = calculado.replace("−", "-") == no_artigo
        if not ok:
            falhas += 1
        marca = "OK       " if ok else ("DIFERENTE" if exato else "diferente")
        print(f"  {marca}  {rotulo}: {calculado}" + ("" if ok else f"   (no artigo: {no_artigo})"))
    exatos_ruins = [c for c in CONFERENCIAS if c[0] and c[2].replace("−", "-") != c[3]]
    print()
    print(f"{len(CONFERENCIAS) - falhas} de {len(CONFERENCIAS)} números iguais aos do artigo.")
    if exatos_ruins:
        print("ATENÇÃO: um número EXATO difere do artigo; isso não depende de sorteio, então confira o código.")
    elif falhas:
        print("Só números simulados diferem: confira a versão do Python (o artigo foi gerado com Python 3.13).")


def main():
    ap = argparse.ArgumentParser(description="Reproduz os números do artigo Raio-X da Banca")
    ap.add_argument("--rapido", action="store_true", help="só os números exatos (sem sorteios)")
    a = ap.parse_args()
    print(f"Python {platform.python_version()} | NumPy {np.__version__} | semente {SEMENTE}")
    secao_modelo()
    if a.rapido:
        titulo("Modo rápido: sem sorteios (as simulações das seções 4.1 a 4.3 e 4.5 foram puladas)")
        v, t = ruina.prob_ruina(100), ruina.tempo_esperado(100)
        print(f"  Ruína exata, de 50 fichas à meta de 100: {pct(v[50])} | giros até acabar: {n(t[50], 2)}")
        conferir(True, "ruína exata, saldo inicial 50", pct(v[50]), "94,94%")
        conferir(True, "giros até acabar, saldo inicial 50 (matriz)", n(t[50], 2), "373,40")
    else:
        secao_simulacao()
        secao_falacia()
        secao_ruina()
    secao_sensibilidade()
    if not a.rapido:
        secao_sala()
    resumo()


if __name__ == "__main__":
    main()
