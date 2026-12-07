"""Fase 6B - Ensaio do Modo Sala SEM celulares.

Sobe o servidor de verdade, entra com N celulares virtuais pela rede (HTTP, igualzinho a um celular),
roda uma corrida inteira e confere se a sala se comportou como a matriz P previa.

    python ensaio_sala.py                   # 150 celulares virtuais, uns 15 segundos
    python ensaio_sala.py --n 400 --vel 60  # mais gente, corrida mais rápida
    python ensaio_sala.py --so-matematica   # ~6 mil jogadores direto no núcleo, sem rede (confere a teoria)

Cada conferência estatística tem ~1% de chance de falhar por puro azar: se falhar uma vez, rode de novo.
Se falhar sempre, há erro de verdade (nas regras, na matriz ou no sorteio).
"""
import argparse
import http.client
import json
import math
import random
import socket
import sys
import threading
import time

import numpy as np

from sala import criar_servidor, relogio
from sala_matematica import APOSTAS, GIROS_MAX, RTP_TEORICO, SIGMA, curvas
from sala_nucleo import MAX_JOGADORES, Sala

problemas = []


def checa(condicao, mensagem):
    print(("  OK       " if condicao else "  FALHOU   ") + mensagem)
    if not condicao:
        problemas.append(mensagem)


# ---------------------------------------------------------------- a conferência com a matriz P
def distancia_ks(giros_ruina, n, ruina_teorica, giros):
    """Maior distância (Kolmogorov-Smirnov) entre a fração de quebrados da sala e a previsão π_n[0]."""
    emp = np.zeros(giros + 1)
    for g in giros_ruina:                       # giro em que cada quebrado quebrou
        emp[g:] += 1
    return float(np.max(np.abs(emp / n - ruina_teorica[:giros + 1])))


def conferir_matematica(ruinas, tamanhos, devolvido, giros_totais, giros):
    """ruinas[a] = giros de ruína dos jogadores de aposta a | tamanhos[a] = quantos jogaram com a."""
    teoria = curvas(giros)
    for a in APOSTAS:
        n = tamanhos[a]
        if n < 20:
            print(f"  (aposta {a}: só {n} jogadores, poucos para comparar)")
            continue
        previstos = n * float(teoria[a]["ruina"][giros])
        d = distancia_ks(ruinas[a], n, teoria[a]["ruina"], giros)
        limite = 1.63 / math.sqrt(n)            # KS com ~99% de confiança
        checa(d < limite,
              f"aposta {a:>2}: {len(ruinas[a])} de {n} quebraram (a matriz previa {previstos:.0f}) | "
              f"maior distância sala x matriz = {d:.3f} (limite {limite:.3f})")
    rtp = devolvido / giros_totais
    z = (rtp - RTP_TEORICO) / (SIGMA / math.sqrt(giros_totais))
    checa(abs(z) < 3, f"devolução da sala {rtp:.1%} x teoria {RTP_TEORICO:.0%} em {giros_totais} giros (z = {z:+.2f}, tolerância ±3)")


def conferir_sala(sala):
    grupos = {a: [j for j in sala.jogadores.values() if j.participa and j.aposta == a] for a in APOSTAS}
    conferir_matematica({a: [j.giro_ruina for j in g if j.giro_ruina is not None] for a, g in grupos.items()},
                        {a: len(g) for a, g in grupos.items()},
                        sala.devolvido_total, sala.giros_totais, sala.giros_max)


# ---------------------------------------------------------------- ensaio 1: só a matemática, sem rede
def ensaio_matematica(salas=12, giros=GIROS_MAX, semente=2026):
    print(f"Ensaio da matemática: {salas} salas x {MAX_JOGADORES - 2} jogadores virtuais, {giros} giros cada.")
    ruinas = {a: [] for a in APOSTAS}
    tamanhos = {a: 0 for a in APOSTAS}
    devolvido = giros_totais = 0
    t0 = time.time()
    for s in range(salas):
        sala = Sala(giros_max=giros, semente=semente + s)
        sala.criar_bots(MAX_JOGADORES - 2)      # 498 = 166 por aposta
        sala.largada()
        sala.passo(giros)
        for j in sala.jogadores.values():
            tamanhos[j.aposta] += 1
            if j.giro_ruina is not None:
                ruinas[j.aposta].append(j.giro_ruina)
        devolvido += sala.devolvido_total
        giros_totais += sala.giros_totais
    print(f"  ({sum(tamanhos.values())} jogadores simulados em {time.time() - t0:.0f} s)")
    conferir_matematica(ruinas, tamanhos, devolvido, giros_totais, giros)


# ---------------------------------------------------------------- ensaio 2: celulares virtuais pela rede
def porta_livre():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def chamar(porta, metodo, caminho, corpo=None):
    """Uma chamada HTTP. Devolve (JSON ou None se a rede falhou, segundos gastos)."""
    t0 = time.perf_counter()
    try:
        conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
        try:
            conexao.request(metodo, caminho, None if corpo is None else json.dumps(corpo),
                            {"Content-Type": "application/json"})
            dados = json.loads(conexao.getresponse().read())
        finally:
            conexao.close()
    except (OSError, ValueError, http.client.HTTPException):
        return None, time.perf_counter() - t0
    return dados, time.perf_counter() - t0


class Celular(threading.Thread):
    """Um celular virtual: entra e consulta /api/eu a cada `intervalo` segundos, como a página de verdade."""

    def __init__(self, porta, nome, aposta, intervalo, atraso, parar):
        super().__init__(daemon=True)
        self.porta, self.nome, self.aposta, self.intervalo, self.atraso, self.parar = \
            porta, nome, aposta, intervalo, atraso, parar
        self.pid = self.final = None
        self.latencias, self.falhas = [], 0

    def pedir(self, metodo, caminho, corpo=None):
        dados, segundos = chamar(self.porta, metodo, caminho, corpo)
        self.latencias.append(segundos)
        if dados is None or dados.get("ok") is False:
            self.falhas += 1
        return dados

    def run(self):
        self.parar.wait(self.atraso)                        # as pessoas não apontam o QR todas no mesmo milissegundo
        entrou = self.pedir("POST", "/api/entrar", {"nome": self.nome, "aposta": self.aposta})
        if not entrou or not entrou.get("ok"):
            return
        self.pid = entrou["pid"]
        self.parar.wait(random.random() * self.intervalo)   # cada celular tem o seu próprio relógio
        while not self.parar.is_set():
            eu = self.pedir("GET", f"/api/eu?pid={self.pid}")
            if eu and eu.get("estado") == "fim":
                self.final = eu
                return
            self.parar.wait(self.intervalo)


class Telao(threading.Thread):
    """O telão: consulta /api/painel a cada 0,7 s, como a página de verdade."""

    def __init__(self, porta, parar):
        super().__init__(daemon=True)
        self.porta, self.parar = porta, parar
        self.latencias, self.falhas = [], 0

    def run(self):
        while not self.parar.is_set():
            painel, segundos = chamar(self.porta, "GET", "/api/painel")
            self.latencias.append(segundos)
            if painel is None or "grupos" not in painel:
                self.falhas += 1
            elif painel["estado"] == "fim":
                return
            self.parar.wait(0.7)


def ensaio_rede(n, giros, vel):
    porta, token = porta_livre(), "ensaio"
    servidor = criar_servidor(porta, local=True, giros=giros, vel=vel, token=token)
    sala, parar = servidor.sala, threading.Event()
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    threading.Thread(target=relogio, args=(servidor, parar), daemon=True).start()
    print(f"Servidor de ensaio no ar (porta {porta}). {n} celulares virtuais, corrida de {giros} giros a {vel:g} giros/s.")

    telao = Telao(porta, parar)
    rampa = n / 100                                       # 150 celulares entram ao longo de 1,5 s, 500 ao longo de 5 s
    celulares = [Celular(porta, f"Ensaio {i + 1:03d}", APOSTAS[i % len(APOSTAS)], 1.0, random.random() * rampa, parar)
                 for i in range(n)]
    telao.start()
    for c in celulares:
        c.start()
    limite = time.monotonic() + 30
    while len(sala.jogadores) < n and time.monotonic() < limite:
        time.sleep(0.1)

    chamar(porta, "POST", "/api/admin", {"k": token, "acao": "largada"})      # o botão LARGADA do telão
    limite = time.monotonic() + giros / vel * 4 + 30
    while sala.estado != "fim" and time.monotonic() < limite:
        time.sleep(0.2)
    for c in celulares:
        c.join(timeout=5)
    telao.join(timeout=5)
    parar.set()
    time.sleep(0.3)                                                       # deixa o relógio gravar o CSV
    servidor.shutdown()
    servidor.server_close()

    print()
    checa(len(sala.jogadores) == n, f"os {n} celulares entraram na sala ({len(sala.jogadores)})")
    checa(sala.estado == "fim", f"a corrida terminou no giro {sala.giro} de {giros}")
    latencias = [x for c in celulares for x in c.latencias] + telao.latencias
    falhas = sum(c.falhas for c in celulares) + telao.falhas
    checa(falhas == 0 and latencias,
          f"{len(latencias)} chamadas HTTP, {falhas} falhas | tempo de resposta: mediana "
          f"{1000 * np.percentile(latencias, 50):.0f} ms, p95 {1000 * np.percentile(latencias, 95):.0f} ms, "
          f"pior {1000 * max(latencias):.0f} ms")
    iguais = 0
    for c in celulares:
        j, f = sala.jogadores.get(c.pid), c.final
        if j and f and f["saldo"] == j.saldo * j.aposta and f["quebrou"] == (j.giro_ruina is not None) \
                and f["giros"] == j.giros:
            iguais += 1
    checa(iguais == n, f"o que cada celular viu no fim é o que o servidor guardou ({iguais} de {n})")
    conferir_sala(sala)


def main():
    ap = argparse.ArgumentParser(description="Ensaio do Modo Sala sem celulares (Raio-X da Banca)")
    ap.add_argument("--n", type=int, default=150, help=f"celulares virtuais (máx. {MAX_JOGADORES})")
    ap.add_argument("--giros", type=int, default=GIROS_MAX, help="tamanho da corrida")
    ap.add_argument("--vel", type=float, default=30.0, help="giros por segundo")
    ap.add_argument("--so-matematica", action="store_true",
                    help="sem rede: milhares de jogadores direto no núcleo, só para conferir a teoria")
    a = ap.parse_args()

    if a.so_matematica:
        ensaio_matematica(giros=a.giros)
    else:
        ensaio_rede(max(3, min(a.n, MAX_JOGADORES)), a.giros, a.vel)

    print()
    if problemas:
        print(f"ATENÇÃO: {len(problemas)} conferência(s) falharam. Rode de novo; se repetir, há erro de verdade.")
    else:
        print("ENSAIO OK: a sala se comportou como a matriz P previa.")
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
