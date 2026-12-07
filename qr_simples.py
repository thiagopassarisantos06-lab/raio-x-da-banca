"""QR Code sem dependências (modo byte, correção M, versões 1 a 10): o servidor da sala usa para
desenhar o QR do endereço dos celulares. Passo a passo do padrão QR (ISO 18004), em Python puro."""


def _mult(x, y):
    """Multiplicação no corpo finito GF(256), polinômio 0x11D."""
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _divisor(grau):
    """Polinômio gerador de Reed-Solomon (coeficientes sem o termo líder)."""
    r = [0] * (grau - 1) + [1]
    raiz = 1
    for _ in range(grau):
        for j in range(grau):
            r[j] = _mult(r[j], raiz)
            if j + 1 < grau:
                r[j] ^= r[j + 1]
        raiz = _mult(raiz, 2)
    return r


def _resto(dados, divisor):
    r = [0] * len(divisor)
    for b in dados:
        f = b ^ r.pop(0)
        r.append(0)
        for i, c in enumerate(divisor):
            r[i] ^= _mult(c, f)
    return r


ECC_POR_BLOCO = [None, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26]      # nível M, versões 1..10
NUM_BLOCOS = [None, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5]


def _posicoes_alinhamento(v):
    if v == 1:
        return []
    n = v // 7 + 2
    tam = v * 4 + 17
    passo = (v * 4 + n * 2 + 1) // (n * 2 - 2) * 2
    return sorted([6] + [tam - 7 - i * passo for i in range(n - 1)])


def _modulos_dados(v):
    r = (16 * v + 128) * v + 64
    if v >= 2:
        n = v // 7 + 2
        r -= (25 * n - 10) * n - 55
        if v >= 7:
            r -= 36
    return r


def _bit(x, i):
    return (x >> i) & 1 == 1


def _codewords(dados, v):
    total = _modulos_dados(v) // 8
    ecc, blocos = ECC_POR_BLOCO[v], NUM_BLOCOS[v]
    curtos = blocos - total % blocos
    tam_curto = total // blocos
    div = _divisor(ecc)
    saida_blocos, k = [], 0
    for i in range(blocos):
        d = dados[k:k + tam_curto - ecc + (0 if i < curtos else 1)]
        k += len(d)
        e = _resto(d, div)
        if i < curtos:
            d = d + [0]
        saida_blocos.append(d + e)
    final = []
    for i in range(len(saida_blocos[0])):
        for j, blk in enumerate(saida_blocos):
            if i != tam_curto - ecc or j >= curtos:
                final.append(blk[i])
    return final


def _capacidade_dados(v):
    return _modulos_dados(v) // 8 - ECC_POR_BLOCO[v] * NUM_BLOCOS[v]


def _montar_dados(texto):
    bruto = texto.encode("utf-8")
    for v in range(1, 11):
        bits_contagem = 8 if v <= 9 else 16
        if 4 + bits_contagem + 8 * len(bruto) <= 8 * _capacidade_dados(v):
            break
    else:
        raise ValueError("Texto longo demais para este QR (máximo ~210 bytes).")
    bits = [0, 1, 0, 0]                                           # modo byte
    bits += [(len(bruto) >> i) & 1 for i in range(bits_contagem - 1, -1, -1)]
    for b in bruto:
        bits += [(b >> i) & 1 for i in range(7, -1, -1)]
    cap = 8 * _capacidade_dados(v)
    bits += [0] * min(4, cap - len(bits))                         # terminador
    bits += [0] * (-len(bits) % 8)
    dados = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(dados) < _capacidade_dados(v):
        dados.append(pad)
        pad ^= 0xEC ^ 0x11
    return v, dados


def _matriz(v, palavras):
    n = v * 4 + 17
    mod = [[False] * n for _ in range(n)]
    func = [[False] * n for _ in range(n)]

    def poe(x, y, escuro):
        mod[y][x] = escuro
        func[y][x] = True

    for i in range(n):                                            # linhas de tempo
        poe(6, i, i % 2 == 0)
        poe(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):               # três cantos de posição
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < n and 0 <= y < n:
                    poe(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    pos = _posicoes_alinhamento(v)
    for i, px in enumerate(pos):                                  # alinhamento
        for j, py in enumerate(pos):
            if (i == 0 and j == 0) or (i == 0 and j == len(pos) - 1) or (i == len(pos) - 1 and j == 0):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    poe(px + dx, py + dy, max(abs(dx), abs(dy)) != 1)

    def formato(mascara):
        d = 0 << 3 | mascara                                      # nível M = 00
        r = d
        for _ in range(10):
            r = (r << 1) ^ ((r >> 9) * 0x537)
        bits = (d << 10 | r) ^ 0x5412
        for i in range(0, 6):
            poe(8, i, _bit(bits, i))
        poe(8, 7, _bit(bits, 6))
        poe(8, 8, _bit(bits, 7))
        poe(7, 8, _bit(bits, 8))
        for i in range(9, 15):
            poe(14 - i, 8, _bit(bits, i))
        for i in range(0, 8):
            poe(n - 1 - i, 8, _bit(bits, i))
        for i in range(8, 15):
            poe(8, n - 15 + i, _bit(bits, i))
        poe(8, n - 8, True)

    formato(0)                                                    # reserva as áreas (valor final vem depois)
    if v >= 7:
        r = v
        for _ in range(12):
            r = (r << 1) ^ ((r >> 11) * 0x1F25)
        bits = v << 12 | r
        for i in range(18):
            a, b = n - 11 + i % 3, i // 3
            poe(a, b, _bit(bits, i))
            poe(b, a, _bit(bits, i))

    i = 0                                                         # zigue-zague dos dados
    for direita in range(n - 1, 0, -2):
        if direita <= 6:
            direita -= 1
        for vert in range(n):
            for j in range(2):
                x = direita - j
                y = (n - 1 - vert) if (direita + 1) & 2 == 0 else vert
                if not func[y][x] and i < len(palavras) * 8:
                    mod[y][x] = _bit(palavras[i >> 3], 7 - (i & 7))
                    i += 1

    def inverte(m):
        regras = (lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
                  lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
                  lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
                  lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0)[m]
        for y in range(n):
            for x in range(n):
                if not func[y][x] and regras(x, y):
                    mod[y][x] = not mod[y][x]

    melhor, pior = 0, None
    for m in range(8):                                            # escolhe a máscara de menor penalidade
        inverte(m)
        formato(m)
        p = _penalidade(mod)
        if pior is None or p < pior:
            melhor, pior = m, p
        inverte(m)
    inverte(melhor)
    formato(melhor)
    return mod


def _penalidade(mod):
    n = len(mod)
    total = 0
    linhas = ["".join("1" if c else "0" for c in lin) for lin in mod]
    colunas = ["".join("1" if mod[y][x] else "0" for y in range(n)) for x in range(n)]
    for s in linhas + colunas:
        corrida = 1
        for a, b in zip(s, s[1:]):
            corrida = corrida + 1 if a == b else 1
            if corrida == 5:
                total += 3
            elif corrida > 5:
                total += 1
        for padrao in ("00001011101", "10111010000"):
            i = s.find(padrao)
            while i != -1:
                total += 40
                i = s.find(padrao, i + 1)
    for y in range(n - 1):
        for x in range(n - 1):
            if mod[y][x] == mod[y][x + 1] == mod[y + 1][x] == mod[y + 1][x + 1]:
                total += 3
    escuros = sum(sum(lin) for lin in mod)
    total += ((abs(escuros * 20 - n * n * 10) + n * n - 1) // (n * n) - 1) * 10
    return total


def qr_matriz(texto):
    """Matriz de booleanos (True = módulo escuro) do QR do texto."""
    v, dados = _montar_dados(texto)
    return _matriz(v, _codewords(dados, v))


def qr_svg(texto, borda=4):
    """QR como SVG (escuro sobre branco, com a faixa branca ao redor que os leitores exigem)."""
    m = qr_matriz(texto)
    n = len(m)
    caminho = "".join(f"M{x + borda},{y + borda}h1v1h-1z" for y in range(n) for x in range(n) if m[y][x])
    t = n + 2 * borda
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {t} {t}" shape-rendering="crispEdges">'
            f'<rect width="{t}" height="{t}" fill="#fff"/><path d="{caminho}" fill="#000"/></svg>')
