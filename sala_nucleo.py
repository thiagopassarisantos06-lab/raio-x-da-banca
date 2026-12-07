"""Fase 6B - Núcleo da sala: jogadores, a "corrida" (todos giram juntos) e as estatísticas."""
import csv
import io
import random
import re
import secrets
import threading
from collections import deque

from regras import SIMBOLOS, PREMIOS, classificar, liquido
from sala_matematica import (APOSTAS, APOSTA_PADRAO, FICHAS_INICIAIS, GIROS_MAX,
                             RTP_TEORICO, saldo_inicial, curvas)

MAX_JOGADORES = 500
NOMES = {"TRES_IGUAIS": "3 iguais", "DOIS_IGUAIS": "2 iguais", "NADA": "nada"}


class Jogador:
    def __init__(self, pid, nome, bot, aposta):
        self.pid, self.nome, self.bot, self.aposta = pid, nome, bot, aposta
        self.participa = False          # só entra na corrida na largada
        self.reiniciar()

    def reiniciar(self):
        self.saldo = saldo_inicial(self.aposta)   # em APOSTAS (a unidade da matriz P)
        self.giro_ruina = None                    # giro em que quebrou
        self.giros = 0                            # giros dados
        self.devolvido = 0                        # em apostas
        self.historico = [self.saldo]
        self.ultimo = None                        # (rolos, categoria)

    @property
    def ativo(self):
        return self.participa and self.saldo > 0


class Sala:
    def __init__(self, giros_max=GIROS_MAX, vel=6.0, semente=None, teoria=None):
        self._trava = threading.RLock()
        self._rng = random.Random(semente)
        self.giros_max, self.vel = giros_max, float(vel)
        self.teoria = teoria or curvas(giros_max)
        self.jogadores = {}
        self._acumulado = 0.0
        self._zerar_corrida()
        self.estado = "espera"              # espera | correndo | pausada | fim

    def _zerar_corrida(self):
        self.giro = 0
        self.giros_totais = 0               # soma dos giros de todos (em apostas)
        self.devolvido_total = 0            # em apostas
        self.fichas_apostadas = 0
        self.fichas_devolvidas = 0
        self.serie = []                     # (giros totais, RTP acumulado)
        self.eventos = deque(maxlen=40)

    # ---------------- jogadores ----------------
    @staticmethod
    def _limpar_nome(nome):
        nome = re.sub(r"[\x00-\x1f\x7f<>]", "", str(nome or ""))
        return re.sub(r"\s+", " ", nome).strip()[:18]

    def entrar(self, nome, aposta=APOSTA_PADRAO, bot=False):
        with self._trava:
            if len(self.jogadores) >= MAX_JOGADORES:
                return None
            aposta = aposta if aposta in APOSTAS else APOSTA_PADRAO
            base = self._limpar_nome(nome) or f"Jogador {len(self.jogadores) + 1}"
            usados = {j.nome for j in self.jogadores.values()}
            final, k = base, 2
            while final in usados:
                final, k = f"{base} ({k})", k + 1
            pid = secrets.token_hex(4)
            self.jogadores[pid] = Jogador(pid, final, bot, aposta)
            return pid

    def criar_bots(self, n):
        """Jogadores virtuais, repartidos por igual entre as apostas. Aparecem rotulados como virtuais."""
        with self._trava:
            criados = 0
            for _ in range(max(0, min(int(n), MAX_JOGADORES))):
                contagem = {a: sum(1 for j in self.jogadores.values() if j.bot and j.aposta == a)
                            for a in APOSTAS}
                aposta = min(APOSTAS, key=lambda a: contagem[a])
                total = sum(1 for j in self.jogadores.values() if j.bot)
                if self.entrar(f"Bot {total + 1:03d}", aposta, bot=True):
                    criados += 1
            return criados

    def mudar_aposta(self, pid, aposta):
        with self._trava:
            j = self.jogadores.get(pid)
            if not j or aposta not in APOSTAS or self.estado in ("correndo", "pausada"):
                return False
            j.aposta = aposta
            j.reiniciar()
            return True

    def treino(self):
        """Giro de treino: não mexe em nenhum saldo nem em nenhuma estatística."""
        with self._trava:
            rolos = [self._rng.choice(SIMBOLOS) for _ in range(3)]
        cat = classificar(*rolos)
        return {"rolos": rolos, "categoria": NOMES[cat], "liquido": liquido(cat)}

    # ---------------- a corrida ----------------
    def largada(self):
        with self._trava:
            if self.estado == "correndo":
                return False, "A corrida já está rolando."
            if self.estado == "pausada":
                self.estado = "correndo"
                return True, "Corrida retomada."
            if not self.jogadores:
                return False, "Ninguém entrou ainda."
            self._zerar_corrida()
            for j in self.jogadores.values():
                j.reiniciar()
                j.participa = True
            self._acumulado = 0.0
            self.estado = "correndo"
            return True, "Largada!"

    def pausar(self):
        with self._trava:
            if self.estado == "correndo":
                self.estado = "pausada"
                return True
            return False

    def nova(self):
        """Volta para a sala de espera: todo mundo recomeça com 100 fichas."""
        with self._trava:
            self._zerar_corrida()
            for j in self.jogadores.values():
                j.reiniciar()
                j.participa = False
            self.estado = "espera"

    def zerar(self):
        with self._trava:
            self.jogadores.clear()
            self._zerar_corrida()
            self.estado = "espera"

    def definir_vel(self, vel):
        with self._trava:
            self.vel = max(1.0, min(float(vel), 500.0))

    def avancar_tempo(self, dt):
        """Chamado pelo relógio do servidor: converte segundos em giros."""
        with self._trava:
            if self.estado != "correndo":
                self._acumulado = 0.0
                return 0
            self._acumulado += self.vel * dt
            k = int(self._acumulado)
            self._acumulado -= k
            return self.passo(k) if k else 0

    def passo(self, k=1):
        """Avança k giros: em cada giro, TODOS os jogadores ativos giram uma vez."""
        with self._trava:
            feitos = 0
            while feitos < k and self.estado == "correndo":
                self._um_giro()
                feitos += 1
            return feitos

    def _um_giro(self):
        self.giro += 1
        ativos = [j for j in self.jogadores.values() if j.ativo]
        for j in ativos:
            rolos = [self._rng.choice(SIMBOLOS) for _ in range(3)]
            cat = classificar(*rolos)                 # as MESMAS regras da Fase 1
            j.saldo += liquido(cat)
            j.giros += 1
            j.devolvido += PREMIOS[cat]
            j.historico.append(j.saldo)
            j.ultimo = (rolos, cat)
            self.giros_totais += 1
            self.devolvido_total += PREMIOS[cat]
            self.fichas_apostadas += j.aposta
            self.fichas_devolvidas += PREMIOS[cat] * j.aposta
            if j.saldo == 0:
                j.giro_ruina = self.giro
                self.eventos.appendleft({"giro": self.giro, "tipo": "ruina", "nome": j.nome, "bot": j.bot})
            elif cat == "TRES_IGUAIS" and not j.bot:
                self.eventos.appendleft({"giro": self.giro, "tipo": "premio", "nome": j.nome, "bot": False,
                                         "fichas": liquido(cat) * j.aposta})
        if self.giros_totais:
            self.serie.append((self.giros_totais, self.devolvido_total / self.giros_totais))
        if self.giro >= self.giros_max or not any(j.ativo for j in self.jogadores.values()):
            self.estado = "fim"

    # ---------------- o que as telas mostram ----------------
    def estado_painel(self):
        with self._trava:
            g = min(self.giro, self.giros_max)
            part = [j for j in self.jogadores.values() if j.participa]
            grupos = {}
            for a in APOSTAS:
                do_grupo = [j for j in part if j.aposta == a]
                grupos[str(a)] = {"n": len(do_grupo),
                                  "ruina": sorted(j.giro_ruina for j in do_grupo if j.giro_ruina is not None),
                                  "prevista": self.teoria[a]["ruina"][g] * len(do_grupo)}
            lista = list(self.jogadores.values())
            return {
                "estado": self.estado, "giro": self.giro, "giros_max": self.giros_max, "vel": self.vel,
                "total": len(lista), "humanos": sum(1 for j in lista if not j.bot),
                "virtuais": sum(1 for j in lista if j.bot), "participantes": len(part),
                "grupos": grupos,
                "quebrados": sum(1 for j in part if j.giro_ruina is not None),
                "saldo_medio": (sum(j.saldo * j.aposta for j in part) / len(part)) if part else FICHAS_INICIAIS,
                "saldo_previsto": (sum(float(self.teoria[j.aposta]["media_fichas"][g]) for j in part) / len(part))
                if part else FICHAS_INICIAIS,
                "rtp": (self.devolvido_total / self.giros_totais) if self.giros_totais else None,
                "giros_totais": self.giros_totais,
                "serie": [[s, r] for s, r in self.serie],
                "apostado": self.fichas_apostadas,
                "banca": self.fichas_apostadas - self.fichas_devolvidas,
                "banca_prevista": (1 - RTP_TEORICO) * self.fichas_apostadas,
                "eventos": [e for e in self.eventos if not e["bot"]][:8],
                "virtuais_quebrados": sum(1 for j in part if j.bot and j.giro_ruina is not None),
                "jogadores": [{"n": j.nome, "b": int(j.bot), "a": j.aposta, "s": j.saldo * j.aposta,
                               "q": j.giro_ruina, "p": int(j.participa)} for j in lista],
            }

    def estado_jogador(self, pid):
        with self._trava:
            j = self.jogadores.get(pid)
            if not j:
                return None
            g = min(self.giro, self.giros_max)
            hist = j.historico
            passo = max(1, len(hist) // 120)
            ultimo = None
            if j.ultimo:
                rolos, cat = j.ultimo
                ultimo = {"rolos": rolos, "categoria": NOMES[cat], "liquido": liquido(cat) * j.aposta}
            return {
                "ok": True, "nome": j.nome, "aposta": j.aposta, "participa": j.participa,
                "estado": self.estado, "giro": self.giro, "giros_max": self.giros_max,
                "saldo": j.saldo * j.aposta, "quebrou": j.giro_ruina is not None, "giro_ruina": j.giro_ruina,
                "ultimo": ultimo, "historico": [h * j.aposta for h in hist[::passo]] + [hist[-1] * j.aposta],
                "giros": j.giros, "apostado": j.giros * j.aposta, "recebido": j.devolvido * j.aposta,
                "p_ruina": float(self.teoria[j.aposta]["ruina"][g]),
                "p_ruina_na_ruina": (float(self.teoria[j.aposta]["ruina"][j.giro_ruina])
                                     if j.giro_ruina is not None else None),
                "total": len(self.jogadores), "quebrados": sum(1 for x in self.jogadores.values()
                                                               if x.participa and x.giro_ruina is not None),
                "participantes": sum(1 for x in self.jogadores.values() if x.participa),
            }

    def curva_csv(self):
        """Dados da corrida para o artigo: fração de quebrados na sala x teoria, giro a giro.
        'fichas' = média de fichas dos jogadores daquela aposta naquele giro (quem quebrou conta 0)."""
        with self._trava:
            saida = io.StringIO()
            w = csv.writer(saida)
            w.writerow(["giro", "aposta_fichas", "fichas", "participantes", "quebrados", "fracao_sala", "fracao_teoria"])
            for a in APOSTAS:
                do_grupo = [j for j in self.jogadores.values() if j.participa and j.aposta == a]
                ruinas = sorted(j.giro_ruina for j in do_grupo if j.giro_ruina is not None)
                k = 0
                for giro in range(min(self.giro, self.giros_max) + 1):
                    while k < len(ruinas) and ruinas[k] <= giro:
                        k += 1
                    if do_grupo:
                        # historico[g] = saldo (em apostas) depois de g giros; quem quebrou fica parado em 0
                        media = sum(j.historico[min(giro, len(j.historico) - 1)] for j in do_grupo) * a / len(do_grupo)
                        fichas = f"{media:.2f}".rstrip("0").rstrip(".")
                    else:
                        fichas = ""
                    w.writerow([giro, a, fichas, len(do_grupo), k,
                                round(k / len(do_grupo), 6) if do_grupo else "",
                                round(float(self.teoria[a]["ruina"][giro]), 6)])
            return saida.getvalue()
