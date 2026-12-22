"""Fase 2 do plano: a leitura no chão, os botões pelo dispositivo e a fila da esquiva."""

import math

import pytest

from ryoiki import dispositivo as disp
from ryoiki import visual as v
from ryoiki.chefe import Erupcao
from ryoiki.combate import GOLPE
from ryoiki.tela_arena import ArenaScene
from ryoiki.tela_titulo import TituloScene
from tests.test_telas import Entrada, apertar

DT = 1 / 60


class EntradaComMouse(Entrada):
    def __init__(self, pads=1):
        super().__init__()
        self.delta, self.pads = (0.0, 0.0), pads

    def get_mouse_delta(self):
        return self.delta

    def connected_pads(self):
        return self.pads


def parada(e=None):
    """Uma arena com o chefe parado, longe e sem atacar."""
    arena = ArenaScene(e or Entrada())
    arena.chefe.t_espera = 99
    return arena


# ------------------------------------------------------------- botões pelo dispositivo


def test_o_ultimo_aperto_decide_o_dispositivo():
    e = EntradaComMouse()
    e.apertos = {disp.ACAO_CONTROLE}
    assert disp.observar(e) == disp.CONTROLE
    e.apertos = set()
    assert disp.observar(e) == disp.CONTROLE  # sem aperto novo, fica
    e.apertos = {disp.ACAO_TECLADO}
    assert disp.observar(e) == disp.TECLADO


def test_o_mouse_andando_volta_ao_teclado_mas_o_tremor_nao():
    e = EntradaComMouse()
    disp.usar(disp.CONTROLE)
    e.delta = (1.0, 1.0)
    assert disp.observar(e) == disp.CONTROLE
    e.delta = (disp.MOUSE_LIMIAR + 1, 0.0)
    assert disp.observar(e) == disp.TECLADO


def test_desligar_o_controle_volta_a_falar_de_teclas():
    e = EntradaComMouse(pads=0)
    disp.usar(disp.CONTROLE)
    assert disp.observar(e) == disp.TECLADO


def test_as_acoes_de_dispositivo_cobrem_todas_as_ligacoes_do_jogo():
    lig = disp.ligacoes()
    teclas, botoes = set(lig[disp.ACAO_TECLADO]), set(lig[disp.ACAO_CONTROLE])
    for acao, codigos in lig.items():
        if acao.startswith(("_", "painel")):  # o painel de dev não muda a HUD
            continue
        for c in codigos:
            assert c in (botoes if disp.do_controle(c) else teclas), (acao, c)
    assert all(disp.do_controle(c) for c in botoes)
    assert not any(disp.do_controle(c) for c in teclas)


def test_os_rotulos_saem_do_controles_json():
    assert disp.rotulo("golpe", disp.TECLADO) == "clique"
    assert disp.rotulo("golpe", disp.CONTROLE) == "X"
    assert disp.rotulo("esquiva", disp.TECLADO) == "Espaço"
    assert disp.rotulo("tecnica_1", disp.CONTROLE) == "RB"
    assert disp.rotulo("trocar", disp.CONTROLE) == ""  # o controle não tem
    assert disp.par("cima", "baixo", disp.TECLADO) == "W/S"
    assert disp.par("cima", "baixo", disp.CONTROLE) == "direcional"


def test_a_dica_pula_o_que_nao_tem_botao_e_junta_rotulos_iguais():
    assert disp.dica(("A", "pula"), ("", "nada"), ("B", "volta")) == "A pula · B volta"
    assert disp.dica(("direcional", "linha"), ("direcional", "troca")) == "direcional linha e troca"


def test_a_dica_da_arena_no_teclado_e_a_de_sempre_e_no_controle_fala_dos_botoes():
    arena = parada()
    assert arena.dica == (
        "Espaço esquiva · clique golpe · direito reforço · E/Q técnica · R cura · "
        "F domínio · C Domínio Simples"
    )
    disp.usar(disp.CONTROLE)
    assert arena.dica == (
        "A esquiva · X golpe · Y reforço · RB/LB técnica · B cura · Back domínio · "
        "segure Y no domínio dele: Simples"
    )
    assert arena._como_simples() == "segure Y"


def test_a_arena_e_o_titulo_observam_o_dispositivo_a_cada_quadro():
    e = Entrada()
    arena = parada(e)
    apertar(arena, e, disp.ACAO_CONTROLE)
    assert disp.atual == disp.CONTROLE
    titulo = TituloScene(e, lambda arena: None)
    apertar(titulo, e, disp.ACAO_TECLADO)
    assert disp.atual == disp.TECLADO


# ------------------------------------------------------------------- fila da esquiva


def test_a_esquiva_apertada_no_fim_da_recarga_sai_quando_ela_acaba():
    e = Entrada()
    arena = parada(e)
    apertar(arena, e, "esquiva")
    c = arena.corpo
    assert c.esquivando
    while c.t_recarga > arena.feel.esquiva_fila * 0.8:
        arena.update(None, DT)
    apertar(arena, e, "esquiva")  # cedo demais para sair agora, mas dentro da fila
    assert not c.esquivando and arena.esquiva_na_fila
    for _ in range(10):
        arena.update(None, DT)
        if c.esquivando:
            break
    assert c.esquivando and not arena.esquiva_na_fila
    assert arena.placar.esquivas == 2


def test_a_esquiva_apertada_cedo_demais_nao_conta():
    e = Entrada()
    arena = parada(e)
    apertar(arena, e, "esquiva")
    apertar(arena, e, "esquiva")  # a recarga mal começou
    assert not arena.esquiva_na_fila
    for _ in range(90):
        arena.update(None, DT)
    assert arena.placar.esquivas == 1


def test_a_esquiva_na_fila_do_golpe_sai_na_recuperacao_e_a_cancela():
    e = Entrada()
    arena = parada(e)
    g = arena.golpeador
    apertar(arena, e, "golpe")
    assert g.atacando and g.ate_cancelar() > 0
    while g.ate_cancelar() > arena.feel.esquiva_fila:
        arena.update(None, DT)
    apertar(arena, e, "esquiva")
    assert arena.esquiva_na_fila and not arena.corpo.esquivando
    for _ in range(15):
        arena.update(None, DT)
        if arena.corpo.esquivando:
            break
    assert arena.corpo.esquivando and not g.atacando


def test_ate_cancelar_conta_a_preparacao_e_o_ativo():
    arena = parada()
    g, fc = arena.golpeador, arena.fc
    assert g.ate_cancelar() == 0
    g.pedir(GOLPE)
    assert g.ate_cancelar() == pytest.approx(fc.antes + fc.ativo)
    g.ataque.fase, g.ataque.t = "ativo", fc.ativo / 2
    assert g.ate_cancelar() == pytest.approx(fc.ativo / 2)
    g.ataque.fase = "depois"
    assert g.ate_cancelar() == 0


def test_a_esquiva_apertada_no_hitstop_conta():
    e = Entrada()
    arena = parada(e)
    arena.t_parado = 0.1
    apertar(arena, e, "esquiva")
    assert arena.esquiva_na_fila and not arena.corpo.esquivando
    for _ in range(12):
        arena.update(None, DT)
    assert arena.corpo.esquivando


def test_a_fila_da_esquiva_vem_do_feel_json():
    assert ArenaScene(Entrada()).feel.esquiva_fila == pytest.approx(0.1)


# -------------------------------------------------------------------- leitura no chão


class Tela:
    """Um renderer que não desenha nada."""

    def __getattr__(self, nome):
        return lambda *a, **kw: None


class Linhas(Tela):
    def __init__(self):
        self.linhas, self.poligonos = [], []

    def draw_ui_line(self, x0, y0, x1, y1, cor, largura=1):
        self.linhas.append((x0, y0, x1, y1))

    def draw_ui_polygon(self, pts, cor, largura=0):
        self.poligonos.append(largura)


@pytest.fixture
def chamadas(monkeypatch):
    """O nome de cada desenho de chão que a arena chama, em ordem."""
    feitas = []
    nomes = (
        "energia_chao",
        "selo_quebrado",
        "area_pendente",
        "aviso_erupcao",
        "aviso_corte",
        "aviso_investida",
        "aviso_garantido",
    )
    for nome in nomes:
        original = getattr(v, nome)

        def gravar(*a, _nome=nome, _original=original, **kw):
            feitas.append(_nome)
            return _original(*a, **kw)

        monkeypatch.setattr(v, nome, gravar)
    return feitas


def test_os_avisos_do_chefe_vem_por_cima_da_leitura_do_jogador(chamadas):
    arena = parada()
    arena.expansao.t_queimado = 3.0
    c = arena.corpo
    arena.chefe.erupcoes.append(Erupcao(c.x, c.y, 60, 0.5, 1.0, 10))
    arena._mundo(Tela())
    assert {"energia_chao", "selo_quebrado", "aviso_erupcao"} <= set(chamadas)
    assert chamadas.index("aviso_erupcao") > chamadas.index("energia_chao")
    assert chamadas.index("aviso_erupcao") > chamadas.index("selo_quebrado")


def test_o_selo_quebrado_so_com_a_tecnica_queimada(chamadas):
    arena = parada()
    arena._mundo(Tela())
    assert "selo_quebrado" not in chamadas and "energia_chao" in chamadas


def test_o_acerto_garantido_do_dominio_se_marca_no_chao(chamadas):
    arena = parada()
    arena.chefe.t_dominio, arena.chefe.t_tique = 5.0, 0.4
    arena._mundo(Tela())
    assert chamadas[-1] == "aviso_garantido"  # o último do chão: por cima de tudo
    chamadas.clear()
    arena.expansao.simples = True  # o Simples anula: não há acerto garantido para marcar
    arena._mundo(Tela())
    assert "aviso_garantido" not in chamadas
    chamadas.clear()
    arena.expansao.simples, arena.expansao.choque = False, 0.5  # no choque também se anula
    arena._mundo(Tela())
    assert "aviso_garantido" not in chamadas


def test_a_hachura_cabe_no_circulo():
    riscos = v.hachura(40, 12)
    assert len(riscos) >= 5
    for p, q in riscos:
        for x, y in (p, q):
            assert math.hypot(x, y) == pytest.approx(40, abs=1e-6)


def test_o_garantido_tem_borda_dupla_e_o_que_se_esquiva_borda_simples():
    garantido, erupcao = Linhas(), Linhas()
    v.aviso_garantido(garantido, 100, 100, 40, 0.5, v.LAVA)
    arena = parada()
    v.aviso_erupcao(erupcao, arena.camera, Erupcao(800, 500, 60, 0.5, 1.0, 10))
    assert sum(1 for w in garantido.poligonos if w > 0) == 2  # duas bordas
    assert garantido.linhas  # e a hachura
    assert sum(1 for w in erupcao.poligonos if w > 0) == 1
    assert not erupcao.linhas


def test_a_arena_desenha_inteira_com_tudo_ligado():
    arena = parada()
    arena.expansao.t_queimado = 3.0
    arena.chefe.t_dominio, arena.chefe.t_tique = 5.0, 0.4
    disp.usar(disp.CONTROLE)
    arena.render(None, Tela())
