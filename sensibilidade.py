"""Fase 4B - Sensibilidade da tabela de pagamentos: onde fica o ponto de equilíbrio da banca?

Pergunta: quanto a máquina teria de pagar por 3 iguais para deixar de favorecer a banca?
E, no caminho, como o prêmio muda a esperança, a chance de ruína e a duração do jogo?
Só muda o prêmio de 3 iguais; as outras regras (2 iguais devolvem a aposta, nada perde) ficam como estão.
"""
from regras import PREMIOS
from teoria import probabilidades, esperanca, variancia
from ruina import prob_ruina, tempo_esperado


def premio_de_equilibrio():
    """Prêmio BRUTO g* de 3 iguais que zera a esperança (o bruto inclui a devolução da aposta):
        E[X] = p3·(g - 1) + p2·0 + p0·(-1) = 0   =>   g* = 1 + p0 / p3
    Com p3 = 5/125 e p0 = 60/125: g* = 1 + 12 = 13 (lucro líquido de 12 por ficha apostada)."""
    p = probabilidades()
    return 1 + p["NADA"] / p["TRES_IGUAIS"]


def tabela(premios_tres=(10, 11, 12, 13), saldo=50, meta=100):
    """Uma linha por prêmio bruto de 3 iguais: RTP, E[X], desvio-padrão por giro,
    chance de ruína e giros esperados até acabar (saldo inicial -> meta)."""
    linhas = []
    for g in premios_tres:
        premios = dict(PREMIOS, TRES_IGUAIS=g)
        e = esperanca(premios)
        linhas.append({
            "premio": g,
            "rtp": 1 + float(e),
            "esperanca": float(e),
            "sigma": float(variancia(premios)) ** 0.5,
            "ruina": float(prob_ruina(meta, premios)[saldo]),
            "giros": float(tempo_esperado(meta, premios)[saldo]),
        })
    return linhas


if __name__ == "__main__":
    g_eq = premio_de_equilibrio()
    print(f"Prêmio de equilíbrio: 3 iguais teria de pagar {g_eq}x a aposta (hoje paga {PREMIOS['TRES_IGUAIS']}x) "
          f"para E[X] = 0, isto é, devolução de 100%.")
    print("Cada +1x no prêmio de 3 iguais soma 4 pontos percentuais ao retorno (p3 = 4%).")
    print()
    print("Prêmio   Retorno   E[X]     σ/giro   Ruína (50 → 100)   Giros até acabar")
    for L in tabela():
        print(f"{L['premio']:>4}x   {L['rtp']:>6.0%}   {L['esperanca']:>+6.2f}   {L['sigma']:>6.3f}   "
              f"{L['ruina']:>14.2%}   {L['giros']:>16.1f}")
    print()
    print("Mesmo no jogo justo (13x) a ruína fica acima de 50%: o prêmio é um salto grande (+12), então quem")
    print("chega à meta costuma passar um pouco dela; como a média tem de continuar em 50, chegar lá fica < 50%.")
