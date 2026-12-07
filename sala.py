"""Fase 6B - Servidor do Modo Sala (só biblioteca padrão do Python).

    python sala.py             link público HTTPS (túnel do cloudflared): abre em qualquer celular, no Wi-Fi OU no 4G
    python sala.py --testar    confere em 1 minuto se o link público abre nesta rede (e diz o que fazer se não abrir)
    python sala.py --rede      só rede Wi-Fi local (http://IP:porta): os celulares precisam estar na MESMA rede
    python sala.py --url https://....trycloudflare.com    usa um túnel que você abriu
    python sala.py --local     só neste computador (para testar)
"""
import argparse
import collections
import hmac
import json
import os
import platform
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tarfile
import threading
import time
import traceback
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from qr_simples import qr_svg
from sala_matematica import APOSTAS, FICHAS_INICIAIS, GIROS_MAX, RTP_TEORICO, SIGMA, curvas
from sala_nucleo import Sala

PASTA = Path(__file__).parent
WEB = PASTA / "sala_web"
SAIDAS = PASTA / "saidas"
ESTATICOS = {"csv-fundo.webp": "image/webp", "inter-500.woff": "font/woff", "inter-600.woff": "font/woff", "inter-700.woff": "font/woff"}   # sala_web/rx/


def ip_local():
    """IP deste computador na rede, o que os celulares precisam.
    socket.gethostbyname(socket.gethostname()) erra em muitos PCs (devolve 127.0.1.1 ou o IP de um
    adaptador virtual), então perguntamos ao sistema por qual interface sairia um pacote para a rede."""
    for destino in ("10.255.255.255", "8.8.8.8"):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((destino, 1))             # UDP: não envia nada, só escolhe a interface
            ip = s.getsockname()[0]
            if not ip.startswith("127."):
                return ip
        except OSError:
            pass
        finally:
            s.close()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            if not info[4][0].startswith("127."):
                return info[4][0]
    except OSError:
        pass
    return "127.0.0.1"


def inteiro(valor, padrao=None):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return padrao


# ---------- link HTTPS (túnel) ----------
# O Safari recente, com o aviso de "conexão não segura" ligado, recusa abrir endereços http:// (o QR do Modo Sala
# aponta para http://IP:porta, porque na rede local não há certificado). Com um túnel, os celulares abrem um
# endereço https:// de verdade (válido, sem aviso) e o computador continua só falando com a porta local.

AJUDA_CLOUDFLARED = """Não achei o programa 'cloudflared' neste computador. Instale e rode de novo:
  Windows:  winget install --id Cloudflare.cloudflared      (depois feche e abra o terminal)
  macOS:    brew install cloudflared
  Linux:    pkg.cloudflare.com
Ou abra o túnel você mesmo e passe o endereço dele:  python sala.py --url https://xxxx.trycloudflare.com"""

FERRAMENTAS = PASTA / "ferramentas"         # onde o cloudflared baixado por este programa fica
URL_CLOUDFLARED = "https://github.com/cloudflare/cloudflared/releases/latest/download/"   # arquivos oficiais da Cloudflare
TAMANHO_MIN_CLOUDFLARED = 5_000_000         # menos que isso = download incompleto
HOSTS_TUNEL = (("api.trycloudflare.com", 443), ("region1.v2.argotunnel.com", 7844), ("region2.v2.argotunnel.com", 7844))


def normalizar_url(url):
    """Endereço público do QR (só a origem, sem caminho), sempre com a barra final."""
    url = (url or "").strip()
    if not re.fullmatch(r"https?://[^\s/?#]+/?", url):
        raise ValueError("endereço inválido: use algo como https://xxxx.trycloudflare.com")
    return url if url.endswith("/") else url + "/"


def _nome_do_programa():
    return "cloudflared.exe" if os.name == "nt" else "cloudflared"


def achar_cloudflared():
    exe = shutil.which("cloudflared")
    if exe:
        return exe
    baixado = FERRAMENTAS / _nome_do_programa()                    # o que este programa já baixou antes
    if baixado.exists():
        return str(baixado)
    for pasta in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):   # onde o winget instala
        caminho = os.path.join(pasta, "cloudflared", "cloudflared.exe") if pasta else None
        if caminho and os.path.exists(caminho):
            return caminho
    return None


def arquivo_cloudflared(sistema=None, maquina=None):
    """Nome do arquivo oficial do cloudflared para este computador (None se a Cloudflare não publica um)."""
    sistema = sistema or sys.platform
    maquina = (maquina or platform.machine()).lower()
    arm = maquina in ("arm64", "aarch64")
    x64 = maquina in ("x86_64", "amd64")
    if sistema.startswith("win"):                  # Windows em ARM roda o .exe de 64 bits por emulação
        return "cloudflared-windows-amd64.exe" if (x64 or arm) else None
    if sistema == "darwin":
        return "cloudflared-darwin-arm64.tgz" if arm else ("cloudflared-darwin-amd64.tgz" if x64 else None)
    if sistema.startswith("linux"):
        return "cloudflared-linux-arm64" if arm else ("cloudflared-linux-amd64" if x64 else None)
    return None


def baixar_cloudflared(nome=None, pasta=None, base=None, minimo=None, mostrar=print):
    """Baixa o cloudflared oficial (github.com/cloudflare/cloudflared) para a pasta 'ferramentas' e confere que ele roda.
    Se qualquer passo falhar, apaga o que ficou pela metade e levanta o erro."""
    nome = nome or arquivo_cloudflared()
    if not nome:
        raise RuntimeError("a Cloudflare não publica o cloudflared para este sistema")
    pasta = Path(pasta or FERRAMENTAS)
    base = base or URL_CLOUDFLARED
    minimo = TAMANHO_MIN_CLOUDFLARED if minimo is None else minimo
    pasta.mkdir(exist_ok=True)
    alvo = pasta / _nome_do_programa()
    parte = pasta / (nome + ".parte")
    mostrar(f"Baixando {nome} (programa oficial, github.com/cloudflare/cloudflared; só na primeira vez)...")
    try:
        req = urllib.request.Request(base + nome, headers={"User-Agent": "raio-x-da-banca"})
        with urllib.request.urlopen(req, timeout=30) as r, open(parte, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            lido = marca = 0
            while True:
                bloco = r.read(1 << 16)
                if not bloco:
                    break
                f.write(bloco)
                lido += len(bloco)
                if total and lido * 5 // total > marca:               # avisa a cada 20%
                    marca = lido * 5 // total
                    mostrar(f"  {marca * 20}%")
        if nome.endswith(".tgz"):                                      # macOS: o programa vem dentro de um .tgz
            with tarfile.open(parte, "r:gz") as t:
                membro = next((m for m in t.getmembers() if m.isfile() and Path(m.name).name == "cloudflared"), None)
                if membro is None:
                    raise RuntimeError("o arquivo baixado não tem o cloudflared dentro")
                with t.extractfile(membro) as origem, open(alvo, "wb") as destino:
                    shutil.copyfileobj(origem, destino)
            parte.unlink()
        else:
            os.replace(parte, alvo)
        os.chmod(alvo, 0o755)
        if alvo.stat().st_size < minimo:
            raise RuntimeError("o arquivo baixado veio incompleto")
        saida = subprocess.run([str(alvo), "--version"], capture_output=True, text=True, timeout=30,
                               encoding="utf-8", errors="replace")
        if "cloudflared" not in (saida.stdout + saida.stderr).lower():
            raise RuntimeError("o programa baixado não respondeu como o cloudflared (antivírus?)")
    except BaseException:
        for p in (parte, alvo):
            try:
                p.unlink()
            except OSError:
                pass
        raise
    mostrar("cloudflared pronto.")
    return str(alvo)


def garantir_cloudflared(perguntar=True):
    """Caminho do cloudflared; se faltar, baixa (perguntando antes, se 'perguntar'). None se não deu."""
    exe = achar_cloudflared()
    if exe:
        return exe
    if not arquivo_cloudflared():
        print(AJUDA_CLOUDFLARED)
        return None
    if perguntar:
        if not getattr(sys.stdin, "isatty", lambda: False)():
            print(AJUDA_CLOUDFLARED)
            return None
        print("O 'cloudflared' (programa gratuito e oficial da Cloudflare que cria o link público) não está instalado.")
        if input("Baixar agora para a pasta 'ferramentas'? [S/n] ").strip().lower().startswith("n"):
            print(AJUDA_CLOUDFLARED)
            return None
    try:
        return baixar_cloudflared()
    except Exception as erro:
        print(f"\n [!] Não consegui baixar o cloudflared: {erro}")
        print(AJUDA_CLOUDFLARED)
        return None


class Tunel:
    """cloudflared em segundo plano. Ele imprime o endereço https://xxxx.trycloudflare.com; só lemos esse texto."""
    PADRAO = re.compile(r"https://([a-z0-9][a-z0-9-]*)\.trycloudflare\.com", re.I)
    REGISTRADO = re.compile(r"Registered tunnel connection", re.I)   # o cloudflared diz isso quando a rede deixou o túnel passar

    def __init__(self, exe, porta):
        self.url = None
        self.conexoes = 0                                    # quantas ligações com a Cloudflare ele já fechou
        self.ultimas = collections.deque(maxlen=25)          # para mostrar o que ele disse, se algo der errado
        self._fim_da_espera = threading.Event()
        self.proc = subprocess.Popen([exe, "tunnel", "--url", f"http://127.0.0.1:{porta}"],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, encoding="utf-8", errors="replace")
        threading.Thread(target=self._ler, daemon=True).start()

    def _ler(self):
        for linha in self.proc.stdout:               # lê até o fim: se o cano enchesse, o cloudflared travaria
            self.ultimas.append(linha.rstrip())
            if self.REGISTRADO.search(linha):
                self.conexoes += 1
            if self.url is None:
                for m in self.PADRAO.finditer(linha):
                    if m.group(1).lower() != "api":  # api.trycloudflare.com aparece nas mensagens de erro
                        self.url = m.group(0).lower()
                        self._fim_da_espera.set()
                        break
        self._fim_da_espera.set()                    # o programa terminou (com ou sem endereço)

    def esperar(self, segundos=45):
        self._fim_da_espera.wait(segundos)
        return self.url

    def parar(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()


def verificar_url(url, tentativas=20, espera=3.0, antes=6.0):
    """Abre /api/teoria pelo endereço público, como um celular faria. Túnel novo leva alguns segundos para 'pegar'
    (e perguntar cedo demais ao DNS do computador pode fazê-lo guardar um 'não existe' por alguns minutos),
    então esperamos 'antes' segundos antes da primeira tentativa."""
    time.sleep(antes)
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(url + "api/teoria", timeout=6) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        if i < tentativas - 1:
            time.sleep(espera)
    return False


def explicar_falha(tunel):
    """Texto curto: o que provavelmente aconteceu e o que fazer, conforme o que o cloudflared contou."""
    if tunel is not None and tunel.conexoes:
        return ("O túnel conectou com a Cloudflare, mas ESTE computador não conseguiu abrir o endereço (pode ser cache de DNS daqui).\n"
                "     O teste que vale: no celular, com o Wi-Fi DESLIGADO (só 4G), abra o endereço de cima.")
    return ("O túnel não conectou: a rede provavelmente bloqueia a porta 7844 da Cloudflare (Wi-Fi de faculdade costuma bloquear).\n"
            "     Ligue o computador no HOTSPOT do celular, feche este programa e rode de novo.")


def conferir_em_segundo_plano(url, tunel=None):
    def tarefa():
        if verificar_url(url):
            print(f"\n [ok] {url} respondeu: o QR já pode ser lido.")
        else:
            print(f"\n [!] {url} ainda não respondeu deste computador.\n     {explicar_falha(tunel)}")
    threading.Thread(target=tarefa, daemon=True).start()


def tcp_ok(host, porta, segundos=4.0):
    try:
        with socket.create_connection((host, porta), timeout=segundos):
            return True
    except OSError:
        return False


def checar_rede(hosts=HOSTS_TUNEL, segundos=4.0):
    """Testa em paralelo se esta rede deixa o computador falar com a Cloudflare. Devolve {(host, porta): True/False}."""
    resultado = {}

    def uma(h, p):
        resultado[(h, p)] = tcp_ok(h, p, segundos)
    fios = [threading.Thread(target=uma, args=hp, daemon=True) for hp in hosts]
    for f in fios:
        f.start()
    for f in fios:
        f.join(segundos + 2)
    return {hp: resultado.get(hp, False) for hp in hosts}


def abrir_tunel(porta, perguntar=True):
    """Tenta abrir o link público. Devolve o Tunel (ainda sem endereço) ou None, dizendo na tela por que não deu."""
    if not tcp_ok("api.trycloudflare.com", 443, 4.0):
        print(" [!] Este computador está sem internet (ou a rede bloqueia a Cloudflare): sem link público.")
        return None
    exe = garantir_cloudflared(perguntar)
    if not exe:
        return None
    print("Abrindo o link público (cloudflared)...")
    try:
        return Tunel(exe, porta)
    except OSError as erro:
        print(f" [!] Não consegui rodar o cloudflared ({erro}).")
        return None


AVISO_SEM_4G = """ !!! SEM LINK PÚBLICO: este endereço só abre no MESMO Wi-Fi do computador. PELO 4G NÃO ABRE. !!!
     Para o 4G: ponha o computador na internet (Wi-Fi com internet ou hotspot do celular) e rode:  python sala.py"""


def montar_teoria(giros_max, url_celular):
    c = curvas(giros_max)
    return {"fichas_iniciais": FICHAS_INICIAIS, "apostas": list(APOSTAS), "giros_max": giros_max,
            "rtp_teorico": RTP_TEORICO, "sigma": SIGMA, "url_celular": url_celular,
            "curvas": {str(a): {"ruina": [round(float(x), 5) for x in c[a]["ruina"]],
                                "media_fichas": [round(float(x), 3) for x in c[a]["media_fichas"]]}
                       for a in APOSTAS}}


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128            # dezenas de celulares podem bater na porta ao mesmo tempo

    def __init__(self, endereco, sala, token, url_celular):
        super().__init__(endereco, Handler)
        self.sala, self.token, self.url_celular = sala, token, url_celular
        self.teoria_json = montar_teoria(sala.giros_max, url_celular)
        self.csv_salvo = False


class Handler(BaseHTTPRequestHandler):
    server_version = "RaioXSala/1.0"

    def log_message(self, formato, *args):       # silêncio: só os erros aparecem no terminal
        pass

    def _enviar(self, codigo, corpo, tipo, cache="no-store"):
        dados = corpo if isinstance(corpo, bytes) else corpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(dados)

    def _json(self, obj, codigo=200):
        self._enviar(codigo, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def _corpo(self):
        n = inteiro(self.headers.get("Content-Length"), 0)
        if n <= 0 or n > 4096:
            return {}
        try:
            dados = json.loads(self.rfile.read(n))
            return dados if isinstance(dados, dict) else {}
        except ValueError:
            return {}

    def _autorizado(self, k):
        return isinstance(k, str) and hmac.compare_digest(k.encode(), self.server.token.encode())

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        sala = self.server.sala
        try:
            if url.path in ("/", "/celular"):
                self._enviar(200, (WEB / "celular.html").read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/telao":
                self._enviar(200, (WEB / "telao.html").read_bytes(), "text/html; charset=utf-8")
            elif url.path.startswith("/rx/") and url.path[4:] in ESTATICOS:        # arte e fontes da tela do CSV (só esta lista)
                nome = url.path[4:]
                self._enviar(200, (WEB / "rx" / nome).read_bytes(), ESTATICOS[nome], cache="public, max-age=86400")
            elif url.path == "/api/teoria":
                self._json(self.server.teoria_json)
            elif url.path == "/api/painel":
                self._json(sala.estado_painel())
            elif url.path == "/api/eu":
                estado = sala.estado_jogador(q.get("pid", ""))
                self._json(estado or {"ok": False, "erro": "desconhecido"}, 200 if estado else 404)
            elif url.path == "/qr.svg":
                self._enviar(200, qr_svg(self.server.url_celular), "image/svg+xml")
            elif url.path == "/api/exportar.csv":
                if not self._autorizado(q.get("k")):
                    self._json({"ok": False, "erro": "sem permissão"}, 403)
                else:
                    self._enviar(200, sala.curva_csv(), "text/csv; charset=utf-8")
            else:
                self._json({"ok": False, "erro": "não encontrado"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            self._json({"ok": False, "erro": "erro interno"}, 500)

    def do_POST(self):
        url = urlparse(self.path)
        dados = self._corpo()
        sala = self.server.sala
        try:
            if url.path == "/api/entrar":
                pid = sala.entrar(dados.get("nome", ""), inteiro(dados.get("aposta")))
                self._json({"ok": True, "pid": pid} if pid else {"ok": False, "erro": "sala cheia"},
                           200 if pid else 503)
            elif url.path == "/api/treino":
                self._json(sala.treino())
            elif url.path == "/api/aposta":
                ok = sala.mudar_aposta(str(dados.get("pid", "")), inteiro(dados.get("aposta")))
                self._json({"ok": ok})
            elif url.path == "/api/admin":
                if not self._autorizado(dados.get("k")):
                    self._json({"ok": False, "erro": "sem permissão"}, 403)
                    return
                self._json(self._admin(sala, dados))
            else:
                self._json({"ok": False, "erro": "não encontrado"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            self._json({"ok": False, "erro": "erro interno"}, 500)

    def _admin(self, sala, dados):
        acao = dados.get("acao")
        if acao == "bots":
            return {"ok": True, "criados": sala.criar_bots(inteiro(dados.get("n"), 20))}
        if acao == "largada":
            ok, msg = sala.largada()
            return {"ok": ok, "msg": msg, "erro": None if ok else msg}
        if acao == "pausar":
            return {"ok": sala.pausar()}
        if acao == "nova":
            sala.nova()
            return {"ok": True}
        if acao == "zerar":
            sala.zerar()
            return {"ok": True}
        if acao == "vel":
            sala.definir_vel(inteiro(dados.get("v"), 6))
            return {"ok": True}
        return {"ok": False, "erro": "ação desconhecida"}


def relogio(servidor, parar):
    """Converte o tempo em giros (e guarda o CSV quando a corrida termina)."""
    ultimo = time.monotonic()
    while not parar.is_set():
        time.sleep(0.05)
        agora = time.monotonic()
        dt, ultimo = min(agora - ultimo, 0.5), agora
        sala = servidor.sala
        sala.avancar_tempo(dt)
        if sala.estado == "fim" and not servidor.csv_salvo:
            servidor.csv_salvo = True
            SAIDAS.mkdir(exist_ok=True)
            arquivo = SAIDAS / f"sala_{datetime.now():%Y%m%d_%H%M%S}.csv"
            arquivo.write_text(sala.curva_csv(), encoding="utf-8")
            print("Dados da corrida salvos em", arquivo)
        elif sala.estado != "fim":
            servidor.csv_salvo = False


def criar_servidor(porta=8501, local=False, ip=None, giros=GIROS_MAX, vel=6.0, token=None, semente=None, url=None):
    publico = normalizar_url(url) if url else None
    if publico:
        url_celular = publico                       # o QR leva ao endereço público (ex.: túnel HTTPS)
    else:
        url_celular = f"http://{'127.0.0.1' if local else (ip or ip_local())}:{porta}/"
    # Com túnel HTTPS, o programa do túnel roda neste computador e fala com a porta local: a rede nem precisa abrir.
    so_neste_computador = local or bool(publico and publico.startswith("https://"))
    sala = Sala(giros_max=giros, vel=vel, semente=semente)
    token = token or secrets.token_urlsafe(8 if publico else 5)     # endereço público: senha mais longa
    servidor = Servidor(("127.0.0.1" if so_neste_computador else "0.0.0.0", porta), sala, token, url_celular)
    return servidor


def testar(porta):
    """python sala.py --testar: em cerca de 1 minuto, confere se o link público abre a partir desta rede."""
    print("=" * 66)
    print(" TESTE DO LINK PÚBLICO (o que os celulares no 4G vão usar)")
    print("=" * 66)
    rede = checar_rede()
    ok = lambda b: "ok" if b else "FALHOU"
    internet = rede[("api.trycloudflare.com", 443)]
    p7844 = rede[("region1.v2.argotunnel.com", 7844)] or rede[("region2.v2.argotunnel.com", 7844)]
    print(f" 1. Internet até a Cloudflare (api.trycloudflare.com, porta 443) ..... {ok(internet)}")
    print(f" 2. Porta 7844 do túnel (TCP) ......................................... {ok(p7844)}"
          + ("" if p7844 else "   (o túnel ainda pode passar por UDP; o passo 4 decide)"))
    if not internet:
        print("\n RESULTADO: SEM INTERNET neste computador (ou a rede bloqueia a Cloudflare).")
        print(" Conecte-o ao Wi-Fi com internet ou ao hotspot do celular e rode de novo.")
        return 1
    exe = garantir_cloudflared(perguntar=True)
    print(f" 3. Programa cloudflared .............................................. {ok(bool(exe))}")
    if not exe:
        print("\n RESULTADO: falta o cloudflared (veja as instruções acima).")
        return 1
    try:
        tunel = Tunel(exe, porta)
    except OSError as erro:
        print(f"\n RESULTADO: não consegui rodar o cloudflared ({erro}).")
        return 1
    servidor = None
    try:
        url = tunel.esperar()
        if not url:
            print("\n RESULTADO: o túnel não abriu. O que o cloudflared disse:")
            for linha in tunel.ultimas:
                print("     ", linha)
            print("     " + explicar_falha(tunel))
            return 1
        servidor = criar_servidor(porta, url=url)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        print(f" 4. Abrindo {url} a partir deste computador (até 1 minuto) ...")
        if verificar_url(url):
            print(f"\n RESULTADO: OK. O túnel abriu e o endereço respondeu.")
            print(" Agora o teste que vale: no celular, com o Wi-Fi DESLIGADO (só 4G), abra o endereço acima.")
            print(" (O endereço muda a cada vez: para a sala de verdade, rode  python sala.py)")
            return 0
        print(f"\n RESULTADO: {url} não respondeu.\n     {explicar_falha(tunel)}")
        return 1
    finally:
        if servidor:
            servidor.shutdown()
            servidor.server_close()
        tunel.parar()


def main():
    ap = argparse.ArgumentParser(description="Servidor do Modo Sala (Raio-X da Banca)")
    ap.add_argument("--porta", type=int, default=8501)
    ap.add_argument("--local", action="store_true", help="aceita só conexões deste computador (testes)")
    ap.add_argument("--rede", action="store_true",
                    help="só rede Wi-Fi local, sem link público: os celulares precisam estar na MESMA rede (NÃO abre no 4G)")
    ap.add_argument("--ip", help="força o IP do QR na rede local (ex.: 192.168.0.15), se o detectado estiver errado (implica --rede)")
    ap.add_argument("--tunel", action="store_true",
                    help="(já é o padrão) abre o link público e, se faltar, baixa o cloudflared sem perguntar")
    ap.add_argument("--url", help="endereço público que o QR vai usar, de um túnel que você abriu neste computador "
                                  "(ex.: https://xxxx.trycloudflare.com)")
    ap.add_argument("--testar", action="store_true", help="confere em 1 minuto se o link público abre nesta rede e sai")
    ap.add_argument("--giros", type=int, default=GIROS_MAX, help="tamanho da corrida")
    ap.add_argument("--vel", type=float, default=6.0, help="giros por segundo")
    ap.add_argument("--token", help="senha do apresentador (padrão: aleatória)")
    ap.add_argument("--semente", type=int, help="fixa o sorteio (ensaios reproduzíveis)")
    a = ap.parse_args()
    if a.url and (a.tunel or a.rede or a.ip):
        ap.error("--url não combina com --tunel, --rede nem --ip")
    if a.local and (a.url or a.tunel or a.rede or a.ip or a.testar):
        ap.error("--local não combina com --url, --tunel, --rede, --ip nem --testar")
    if a.rede and a.tunel:
        ap.error("use --rede OU --tunel, não os dois")
    if a.tunel and a.ip:
        ap.error("--ip vale só para a rede local: não combina com --tunel")
    if a.testar and (a.url or a.rede or a.ip):
        ap.error("--testar não combina com --url, --rede nem --ip")
    if a.testar:
        sys.exit(testar(a.porta))
    try:
        url = normalizar_url(a.url) if a.url else None
    except ValueError as erro:
        ap.error(str(erro))

    rede_local = a.local or a.rede or bool(a.ip)
    tunel = servidor = parar = None
    try:
        if not url and not rede_local:                  # padrão: link público (abre no 4G)
            tunel = abrir_tunel(a.porta, perguntar=not a.tunel)
            if tunel:
                url = tunel.esperar()
                if not url:
                    print("\n [!] O túnel não abriu. O que o cloudflared disse:")
                    for linha in tunel.ultimas:
                        print("     ", linha)
                    print("     " + explicar_falha(tunel) + "\n")
                    tunel.parar()
                    tunel = None

        print("Calculando a matemática da sala (matriz P e suas potências)...")
        try:
            servidor = criar_servidor(a.porta, a.local, a.ip, a.giros, a.vel, a.token, a.semente, url)
        except OSError as erro:
            sys.exit(f"Não consegui abrir a porta {a.porta} ({erro}). Feche o outro programa ou use --porta {a.porta + 1}.")
        parar = threading.Event()
        threading.Thread(target=relogio, args=(servidor, parar), daemon=True).start()

        publico = servidor.url_celular.startswith("https://")
        print("=" * 66)
        print(" RAIO-X DA BANCA · MODO SALA")
        print("=" * 66)
        print(f" TELÃO (abra neste computador):  http://localhost:{a.porta}/telao?k={servidor.token}")
        print(f" CELULARES (o QR do telão leva a): {servidor.url_celular}")
        print(f" Senha do apresentador: {servidor.token}   (não mostre no telão)")
        if publico:
            print(" MODO: LINK PÚBLICO (HTTPS). Abre em qualquer celular, no Wi-Fi OU no 4G, sem firewall.")
            print(" Um túnel novo leva até 1 minuto para 'pegar': o terminal avisa quando o endereço responder.")
            print(" O computador precisa ficar com internet até o fim da apresentação.")
        elif not a.local:
            print(" MODO: REDE LOCAL (http://). Celulares e computador precisam estar na MESMA rede Wi-Fi.")
            print(AVISO_SEM_4G)
            print(" Se o Windows perguntar sobre o firewall, clique em PERMITIR.")
            print(" iPhone com 'URL HTTP com apenas HTTPS ativado'? Use o link público (padrão), abra no Chrome")
            print(" ou desligue o aviso de conexão não segura em Ajustes > Apps > Safari.")
        print(" Ctrl+C encerra.")
        print("=" * 66)
        if publico:
            conferir_em_segundo_plano(servidor.url_celular, tunel)
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando...")
    finally:
        if parar:
            parar.set()
        if servidor:
            servidor.server_close()
        if tunel:
            tunel.parar()


if __name__ == "__main__":
    main()
