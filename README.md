# Raio-X da Banca

Projeto A3 de Matemática Computacional Aplicada (MCA).
Uma máquina caça-níquel que joga limpo: ela sorteia os rolos e, no fim, mostra a matemática da casa
(probabilidade, esperança, simulação e chance de ruína).

## Como rodar

```
python -m pip install -r requirements.txt
```

| Arquivo | Fase | O que faz |
|---|---|---|
| `regras.py` | 1 | Regras do jogo, lógica proposicional, tabela-verdade e De Morgan |
| `teoria.py` | 2 | Espaço amostral, contagem, probabilidades exatas (frações), esperança e variância |
| `simulacao.py` | 3 | Monte Carlo, Lei dos Grandes Números, falácia do apostador; gera os gráficos em `saidas/` |
| `ruina.py` | 4 | Ruína do apostador: matriz de transição, sistema linear, tempo esperado até acabar, recorrência |
| `sensibilidade.py` | 4B | Sensibilidade da tabela de pagamentos: prêmio de equilíbrio (13x) e ruína/duração de 10x a 13x |
| `jogo.py` | 5 | O jogo no terminal, com o "Raio-X" da sua sessão no final |
| `app.py` | 6 (opcional) | Página web interativa com Streamlit |
| `sala.py` + `sala_*.py` + `sala_web/` | 6B (opcional) | **Modo Sala**: a turma joga pelo celular e o telão compara a sala com a matriz P |
| `ensaio_sala.py` | 6B | Ensaio sem celulares: gente virtual pela rede, com as conferências estatísticas |
| `reproduzir_artigo.py` | artigo | Reproduz e confere todos os números do artigo (sementes fixas), seção por seção |

Rode cada fase na ordem: `python regras.py`, `python teoria.py`, `python simulacao.py`, `python ruina.py`,
`python sensibilidade.py`, `python jogo.py`.
A página web: `streamlit run app.py`.

## Fase 6B - Modo Sala (a turma inteira contra a matemática)

A turma aponta a câmera para o QR do telão, entra com um nome e recebe 100 fichas. Cada pessoa escolhe apostar
2, 5 ou 10 fichas por giro e, a cada giro, **todos giram juntos**. O telão mostra ao vivo quantos já quebraram
(linha cheia) contra o que a matriz P da Fase 4 previu **antes** de a sala jogar (linha tracejada: já calculada, mas
só aparece depois da largada e cresce giro a giro; antes disso o gráfico fica vazio), e a devolução
da sala caminhando para os 88% dentro do funil da Lei dos Grandes Números.

```
python sala.py                          # link público HTTPS (túnel do cloudflared): abre em qualquer celular, no Wi-Fi OU no 4G
python sala.py --testar                 # confere em 1 minuto se o link público abre nesta rede (rode no local, antes)
python sala.py --rede                   # só rede local (o QR leva a http://IP:porta): celulares na MESMA rede; NÃO abre no 4G
python sala.py --url https://xxxx.trycloudflare.com   # usa um túnel que você abriu
python sala.py --local                  # só neste computador (para testar)
python ensaio_sala.py                   # ensaio sem celulares: 150 celulares virtuais pela rede
python ensaio_sala.py --so-matematica   # confere a teoria com ~6 mil jogadores virtuais (2 s)
```

Não precisa instalar nada além do que as fases 1 a 5 já pedem (`numpy` e `matplotlib`); o Streamlit **não** é
necessário para o Modo Sala (o servidor, o QR e as páginas são só biblioteca padrão do Python e HTML).

| Arquivo | O que faz |
|---|---|
| `sala_matematica.py` | A teoria: curvas de ruína e de saldo médio por tamanho de aposta, a partir de π(k+1) = π(k)·P |
| `sala_nucleo.py` | Jogadores, a corrida (todos giram juntos) e as estatísticas; usa as regras de `regras.py` |
| `sala.py` | Servidor web (celulares em `/`, telão em `/telao`), relógio da corrida e link público HTTPS (padrão; `--rede`, `--url`, `--testar`) |
| `qr_simples.py` | Gerador de QR code sem dependências |
| `sala_web/` | As duas páginas: `celular.html` e `telao.html` |
| `sala_web/rx/` | Arte da tela do CSV (`csv-fundo.webp`, o desenho sem os números) e as fontes Inter embutidas (offline) |
| `ensaio_sala.py` | Ensaio com celulares virtuais e conferência estatística sala x matriz |

No dia, rode `python sala.py` com o computador **na internet** (Wi-Fi com internet ou hotspot do celular): ele abre sozinho o
link público HTTPS e o QR leva a ele, então a plateia entra pelo Wi-Fi **ou pelo 4G**, sem firewall e mesmo em rede que isola os
aparelhos. Na primeira vez ele pergunta se pode baixar o `cloudflared` (programa oficial e gratuito da Cloudflare, pasta `ferramentas/`).
Só use `--rede` se todos estiverem na **mesma rede Wi-Fi** do computador (se o Windows perguntar sobre o firewall, clique em Permitir):
nesse modo o QR **não abre pelo 4G**. O terminal mostra o endereço do telão com a senha do apresentador (`?k=...`);
só quem abre o telão com a senha vê os botões (largada, virtuais, velocidade, nova corrida, CSV). O botão CSV abre
a tela "Arquivo CSV" (o desenho do projeto, em tela cheia): a tabela da corrida com 10 linhas por página, o total de
registros e os botões Baixar CSV, Atualizar Prévia e Fechar (também o X e a tecla Esc); as setas do teclado, PageUp/PageDown, Home/End
e a roda do mouse passam as páginas. Atalhos:
espaço = largada/pausa, B = +20 virtuais, N = nova corrida, Q = QR gigante (para o fundo da sala; a largada
fecha sozinho), T = tema claro, H = esconde os botões. Aperte F11 no navegador para esconder o endereço com a senha.
Se, na rede local, o QR apontar para o IP errado, use `python sala.py --ip 192.168.0.15` (o IP do seu computador; `--ip` já implica `--rede`).
Ao fim de cada corrida os dados vão para `saidas/sala_AAAAMMDD_HHMMSS.csv` (para o artigo). O arquivo tem 7 colunas: `giro`,
`aposta_fichas`, `fichas` (média de fichas de quem joga aquela aposta, naquele giro), `participantes`, `quebrados`,
`fracao_sala` e `fracao_teoria`.

### Se o celular não abrir o QR

**Pelo 4G (dados móveis) o QR só abre com o link público.** Na rede local o QR leva a `http://IP-do-computador:8501`, um
endereço que só existe dentro do Wi-Fi do computador: de fora (4G) não há caminho até ele. Por isso o padrão do
`python sala.py` é o link público: um endereço `https://xxxx.trycloudflare.com` válido, que abre em qualquer celular, no Wi-Fi ou no
4G, sem firewall e mesmo em rede que isola os aparelhos entre si.

- O computador precisa de internet (Wi-Fi com internet ou hotspot do celular) até o fim da apresentação.
- O `cloudflared` (programa oficial e gratuito da Cloudflare, sem conta) é baixado sozinho na primeira vez, depois de perguntar
  `[S/n]` (com `--tunel` baixa sem perguntar). Se preferir instalar por conta própria: Windows `winget install --id Cloudflare.cloudflared`
  (depois feche e abra o terminal), macOS `brew install cloudflared`, Linux `pkg.cloudflare.com`.
- Um túnel novo leva até 1 minuto para "pegar": o terminal avisa `[ok] ... respondeu` quando o endereço abre neste computador.
  O teste que vale é no celular, com o Wi-Fi **desligado** (só 4G), antes de mostrar o QR.
- Rode `python sala.py --testar` no local, antes: ele confere a internet, a porta do túnel (7844), abre um túnel de verdade e diz
  o que fazer se algo falhar.
- Se o terminal avisar que a rede bloqueia o túnel (Wi-Fi de faculdade costuma bloquear a porta 7844), ligue o computador no
  **hotspot do celular** e rode de novo.
- Cuidados: o endereço é público e muda a cada execução (quem tiver o link entra na sala, mas só o telão aberto com a senha comanda a
  corrida); o serviço gratuito não tem garantia de funcionamento e aceita até 200 requisições simultâneas; o consumo é pequeno
  (cada celular gasta uns 0,3 MB a cada 5 minutos, medido no computador, sem contar a criptografia).
- Se preferir abrir o túnel por conta própria: `cloudflared tunnel --url http://127.0.0.1:8501` e, em outro terminal,
  `python sala.py --url https://xxxx.trycloudflare.com`.
- Se não houver internet ou o túnel não abrir, o programa avisa em letras grandes e segue na rede local (`--rede`):
  nesse caso **só abre no mesmo Wi-Fi do computador**.

**No modo `--rede`, o Safari mostra "Ocorreu uma falha na navegação, pois o pedido se referia a uma URL HTTP com apenas HTTPS ativado".**
Não é defeito do projeto: na rede local a sala só tem endereço `http://` (não existe certificado para um IP) e, em versões recentes do
iOS, o Safari com o aviso de conexão não segura ligado (Ajustes > Apps > Safari > Privacidade e Segurança) recusa abrir esse tipo de
endereço pelo QR. Saídas: use o link público (padrão), abra no Chrome ou desligue o aviso no iPhone (só vale para o seu aparelho;
o nome pode variar um pouco conforme a versão do iOS).

Se o QR abre, mas depois nada carrega, confira se o celular está na mesma rede do computador e se a rede não isola os
aparelhos (Wi-Fi de faculdade costuma isolar); o link público contorna os dois problemas. Em rede local (`http://`), o
telão mostra uma dica do Safari embaixo do endereço.

Limites honestos: no máximo 500 jogadores; as fichas são só uma unidade de contagem (não valem nada); os
jogadores "virtuais" aparecem rotulados como virtuais; a devolução da sala só chega perto de 88% com muitos giros.

## Números de referência (os mesmos do guia)

- 125 combinações (5 símbolos, 3 rolos): 3 iguais = 5, 2 iguais = 60, nada = 60.
- Probabilidades: 4% / 48% / 48%.
- Prêmios: 3 iguais pagam 10x, 2 iguais devolvem a aposta, nada perde a aposta.
- Esperança por ficha apostada: -0,12 (retorno de 88%, margem da banca de 12%).
- Partindo de 50 fichas com meta de 100: 94,94% de chance de quebrar e, em média, 373,40 giros até o jogo acabar
  (quebrar ou chegar à meta).
- Para devolver 100% (jogo justo), 3 iguais teriam de pagar 13x a aposta (hoje 10x): E[X] = 0.

## Reprodutibilidade (artigo)

```
python reproduzir_artigo.py            # tudo, uns 10 segundos
python reproduzir_artigo.py --rapido   # só os números exatos
```

O script usa o código do projeto, imprime os números do artigo por seção (3.1, 3.2 e 4.1 a 4.5) e, no fim, confere um a um
com o que está escrito no artigo (35 conferências).

- Sementes: `random.seed(2026)` nas fases 3 e 4 (cada simulação reinicia a semente antes de rodar); no Modo Sala,
  a sala `s` (0 a 11) usa a semente `2026 + s`, com 498 jogadores virtuais por sala (5.976 no total).
- Os números exatos (teoria, matriz P, sistemas lineares) não dependem de sorteio. Os simulados dependem da semente
  e da versão do Python: os do artigo foram gerados com Python 3.13 (NumPy 2.5, Matplotlib 3.11).
- Os gráficos de `saidas/` saem de `simulacao.py` e `ruina.py`; as figuras do artigo foram redesenhadas a partir
  desses mesmos números.

## O que foi testado

As fases 1 a 5 foram executadas com Python 3.13, NumPy e Matplotlib, e os números acima batem com a saída.
O `reproduzir_artigo.py` rodou por inteiro: 35 de 35 números iguais aos do artigo.
O Modo Sala foi testado com Python 3.13 e um navegador real (Chromium) controlado por script: celulares simulados,
telão, QR lido por decodificador, largada/pausa, nomes maliciosos, senha do apresentador e 500 celulares
virtuais pela rede. **Não** foi testado com celulares de verdade nem com o Wi-Fi da sala: faça o ensaio no
local, com 2 ou 3 celulares, antes de apresentar.
O link público (padrão, `--tunel` e `--url`) foi testado com um `cloudflared` de mentira (um programa que só imita o texto que
o verdadeiro imprime) e, no lugar do GitHub, um servidor local: leitura do endereço no meio de centenas de linhas, falta de internet
(volta para a rede local com aviso), programa não instalado, porta ocupada, Ctrl+C fechando o túnel, servidor aceitando só conexões deste
computador, o QR lido por decodificador igual ao endereço HTTPS, o download do `cloudflared` (arquivo bom, `.tgz` do macOS, incompleto,
estranho, 404, pergunta `[S/n]`), o `--testar` (6 resultados possíveis) e o `main()` inteiro nos modos padrão, `--rede`, `--ip`, `--local`
e `--url`, mais as combinações inválidas de opções (35 testes). O telão foi conferido em 1920x1080, 1366x768 e 1024x768, com e sem o
aviso do Safari. O gráfico "Quem já quebrou" foi conferido por pixels (vazio antes da largada, tracejado
crescendo até o giro atual, completo no fim e vazio de novo na nova corrida, nos temas escuro e claro).
A tela do CSV foi comparada com o desenho: alimentada com os mesmos dados do desenho, fora dos números ela sai igual à imagem
(0 pixel de diferença) e cada número fica a no máximo 2 px do lugar dele no desenho. Também foi conferida no uso (abrir, paginar
pelos botões, teclado e roda do mouse, atualizar a prévia, baixar o arquivo, fechar pelo botão, pelo X e pelo Esc, teclas do telão e
Tab presos à tela, erro de leitura, coluna Fichas contra o painel) em seis tamanhos de tela, de 1024x768 a 3840x2160; o arquivo
baixado é idêntico ao que o servidor gera. Limites: a barra de rolagem desenhada ao lado da tabela é só enfeite do desenho
(navegue pelas setas, pelo teclado ou pela roda do mouse); a tela é escura também no tema claro; os números usam a fonte Inter,
parecida com a do desenho, mas não igual.
**Não** foi testado com o `cloudflared` de verdade, com o download real do GitHub, com um iPhone ou Android de verdade no 4G nem com
o Wi-Fi do local, e o comando do `winget` não foi conferido aqui. Antes de apresentar, rode `python sala.py --testar` no
local da apresentação e, com o Wi-Fi do celular desligado (só 4G), abra o endereço que ele mostrar.
O `app.py` foi testado apenas com um Streamlit simulado (o Streamlit não pôde ser instalado no ambiente
onde o projeto foi montado). Rode `streamlit run app.py` na sua máquina e confira a página antes de apresentar.
