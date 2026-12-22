"""Botões pelo dispositivo: a HUD fala das teclas ou dos botões do controle, conforme o
último usado.

A engine não diz de onde veio um aperto, então o `controles.json` tem duas ações a mais só
para isso: `_qualquer_tecla` (todas as teclas e botões do mouse do jogo) e `_qualquer_botao`
(todos os botões e direções do controle). Cada cena chama `observar(entrada)` uma vez por
quadro; quem desenha pede `rotulo("golpe")` e recebe "clique" ou "X". O mouse andando
também volta para o teclado, e sem controle ligado fica sempre o teclado.

Os rótulos saem do próprio `controles.json` (a primeira ligação do dispositivo para cada
ação), então trocar uma tecla lá troca o texto da tela. O estado é um só para o jogo inteiro:
o título, a arena e a rota falam do mesmo dispositivo.
"""

from __future__ import annotations

import json
import math
from functools import cache

from ryoiki.movimento import DADOS

TECLADO, CONTROLE = "teclado", "controle"
ACAO_TECLADO, ACAO_CONTROLE = "_qualquer_tecla", "_qualquer_botao"
MOUSE_LIMIAR = 3.0  # px que o mouse anda num quadro para contar como uso (chute: some o tremor)

# o nome que aparece na tela; o resto é o código sem o prefixo (KEY_E -> E, PAD_RB -> RB)
NOMES = {
    "KEY_SPACE": "Espaço",
    "KEY_ESCAPE": "Esc",
    "KEY_TAB": "Tab",
    "MOUSE_LEFT": "clique",
    "MOUSE_RIGHT": "direito",
    "MOUSE_MIDDLE": "meio",
    "PAD_UP": "direcional",
    "PAD_DOWN": "direcional",
    "PAD_LEFT": "direcional",
    "PAD_RIGHT": "direcional",
    "PAD_BACK": "Back",
    "PAD_START": "Start",
}

atual = TECLADO


@cache
def ligacoes() -> dict[str, tuple[str, ...]]:
    """As ligações do `controles.json` (ação -> códigos)."""
    dados = json.loads((DADOS / "controles.json").read_text(encoding="utf-8"))
    return {k: tuple(v if isinstance(v, list) else [v]) for k, v in dados.items()}


def do_controle(codigo: str) -> bool:
    return codigo.startswith("PAD")


def usar(dispositivo: str) -> None:
    """Força um dispositivo (os testes e quem precisar)."""
    global atual
    if dispositivo not in (TECLADO, CONTROLE):
        raise ValueError(f"dispositivo desconhecido: {dispositivo!r}")
    atual = dispositivo


def observar(entrada) -> str:
    """Uma vez por quadro: o último aperto (ou o mouse andando) decide o dispositivo."""
    global atual
    pads = getattr(entrada, "connected_pads", None)
    if atual == CONTROLE and pads is not None and pads() == 0:
        atual = TECLADO  # desligou o controle: volta a falar de teclas
    if entrada.is_action_pressed(ACAO_CONTROLE):
        atual = CONTROLE
    elif entrada.is_action_pressed(ACAO_TECLADO):
        atual = TECLADO
    else:
        delta = getattr(entrada, "get_mouse_delta", None)
        if delta is not None and math.hypot(*delta()) > MOUSE_LIMIAR:
            atual = TECLADO
    return atual


def rotulo(acao: str, dispositivo: str | None = None) -> str:
    """O nome da primeira tecla ou botão da ação no dispositivo; "" se ele não tem."""
    controle = (dispositivo or atual) == CONTROLE
    for codigo in ligacoes().get(acao, ()):
        if do_controle(codigo) == controle:
            return NOMES.get(codigo, codigo.split("_", 1)[1])
    return ""


def par(a: str, b: str, dispositivo: str | None = None) -> str:
    """Duas ações juntas, "W/S" ou "E/Q"; se as duas têm o mesmo nome ("direcional"), uma só."""
    ra, rb = rotulo(a, dispositivo), rotulo(b, dispositivo)
    if not ra or not rb or ra == rb:
        return ra or rb
    return f"{ra}/{rb}"


def dica(*itens: tuple[str, str]) -> str:
    """A linha de ajuda: (rótulo, o que faz) separados por " · ", pulando o que não tem botão.
    Rótulos iguais em seguida se juntam ("direcional escolhe a linha e troca")."""
    juntos: list[list[str]] = []
    for r, o in itens:
        if not r:
            continue
        if juntos and juntos[-1][0] == r:
            juntos[-1].append(o)
        else:
            juntos.append([r, o])
    return " · ".join(f"{j[0]} {' e '.join(j[1:])}" for j in juntos)
