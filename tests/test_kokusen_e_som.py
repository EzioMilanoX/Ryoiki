"""O Kokusen se sente (anel, clarão, racha, som) e o som sintetizado (gerar, ligar, tocar)."""

import importlib.util
import json
import wave
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from ouroboros.interfaces.null.null_audio_engine import NullAudioEngine

from ryoiki import som
from ryoiki.combate import REFORCO, FeelCombate, FeelKokusen, Golpeador
from ryoiki.tela_arena import ArenaScene
from tests.test_telas import Entrada, apertar

FC = FeelCombate.carregar()
RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def audio():
    a = NullAudioEngine()
    som.ligar(a)
    yield a
    som.desligar()


def tocados(audio):
    return [sid for sid, _ in audio._one_shots_played]


def colado(arena):
    """O chefe parado, encostado no jogador (o golpe pega de qualquer lado)."""
    arena.chefe.t_espera = 99
    c, al = arena.corpo, arena.alvo
    al.x, al.y = c.x + c.raio + al.raio - 2, c.y
    return arena


def golpear_ate_acertar(arena, e, kokusen=False):
    g = arena.golpeador
    if kokusen:
        g.t_kokusen = 0.05  # a janela aberta, como logo depois de um acerto
    apertar(arena, e, "golpe")
    for _ in range(30):
        if g.combo:
            break
        arena.update(None, 1 / 60)
    assert g.combo == 1


# ------------------------------------------------------------------ o anel e a janela


def test_o_anel_fecha_ate_o_impacto_e_acende_com_a_janela_aberta():
    g = Golpeador(FC)
    assert g.anel_kokusen() == (-1.0, False)
    g.pedir()
    frac, aberta = g.anel_kokusen()
    assert frac == 0.0 and not aberta
    g.ataque.t = FC.antes / 2
    assert g.anel_kokusen()[0] == pytest.approx(0.5)
    g.ataque.fase = "ativo"
    assert g.anel_kokusen() == (1.0, False)
    g.t_kokusen = 0.03
    assert g.anel_kokusen() == (1.0, True)


def test_o_anel_do_reforco_usa_a_preparacao_do_reforco():
    g = Golpeador(FC)
    g.energia = FC.energia_max
    g.pedir(REFORCO)
    g.ataque.t = FC.reforco_antes / 4
    assert g.anel_kokusen()[0] == pytest.approx(0.25)


def test_na_zona_a_janela_atual_e_a_maior():
    g = Golpeador(FC)
    assert g.janela_atual == FC.kokusen_janela
    g.t_zona = 1.0
    assert g.janela_atual == FC.kokusen_janela_zona > FC.kokusen_janela


def test_o_anel_aparece_no_treino_e_some_na_rota_por_padrao():
    e = Entrada()
    avulsa, rota = ArenaScene(e), ArenaScene(e, ao_fim=lambda venceu, vida: None)
    assert avulsa.fk.anel == "treino"
    assert avulsa.mostra_anel and not rota.mostra_anel
    rota.fk = replace(rota.fk, anel="sempre")
    avulsa.fk = replace(avulsa.fk, anel="nunca")
    assert rota.mostra_anel and not avulsa.mostra_anel


def test_anel_desconhecido_no_json_falha_ao_carregar(tmp_path):
    arq = tmp_path / "feel.json"
    arq.write_text(json.dumps({"kokusen": {"anel": "as vezes"}}), encoding="utf-8")
    with pytest.raises(ValueError):
        FeelKokusen.carregar(arq)


# ------------------------------------------------------------------ o Kokusen na arena


def test_o_kokusen_apaga_racha_a_tela_e_toca_o_estalo(audio):
    e = Entrada()
    arena = colado(ArenaScene(e))
    golpear_ate_acertar(arena, e, kokusen=True)
    fk = arena.fk
    assert arena.golpeador.kokusens == 1
    assert arena.t_clarao == fk.clarao and arena.t_kokusen == fk.texto
    assert arena.t_racha == fk.racha
    assert len(arena.rachaduras) == fk.racha_linhas * 6
    assert arena.tremor >= fk.tremor * 0.5
    assert ("kokusen", pytest.approx(som._volumes["kokusen"] * fk.som_volume)) in [
        (s, pytest.approx(v)) for s, v in audio._one_shots_played
    ]


def test_o_golpe_normal_toca_o_impacto_do_passo_do_combo(audio):
    e = Entrada()
    arena = colado(ArenaScene(e))
    golpear_ate_acertar(arena, e)
    assert "impacto_1" in tocados(audio) and "kokusen" not in tocados(audio)
    assert arena.t_racha == 0 and not arena.rachaduras


def test_esquiva_e_energia_cheia_tocam(audio):
    e = Entrada()
    arena = ArenaScene(e)
    arena.chefe.t_espera = 99
    apertar(arena, e, "esquiva")
    assert "esquiva" in tocados(audio)
    arena.golpeador.energia = arena.fc.energia_max - 0.01
    arena.energia_cheia = False
    for _ in range(5):
        arena.update(None, 1 / 60)
    assert tocados(audio).count("energia_cheia") == 1


# ------------------------------------------------------------------ o som


def test_ligar_registra_todos_os_sons_do_banco(audio):
    banco = json.loads((som.PASTA / "sons.json").read_text(encoding="utf-8"))
    assert set(audio._loaded_sounds) == set(banco) == set(som._volumes)
    assert set(som.IMPACTOS) | {"kokusen", "esquiva", "dominio", "choque"} <= set(banco)
    for sid, caminho in audio._loaded_sounds.items():
        assert Path(caminho).is_file(), sid


def test_desligado_tocar_nao_faz_nada():
    som.desligar()
    som.tocar("kokusen")  # não deve lançar
    a = NullAudioEngine()
    som.ligar(a)
    som.tocar("nao_existe")
    som.desligar()
    som.tocar("impacto_1")
    assert a._one_shots_played == []


def _gerador():
    spec = importlib.util.spec_from_file_location("gerar_sons", RAIZ / "tools" / "gerar_sons.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_os_sons_gerados_nao_estalam_nem_estouram(tmp_path):
    g = _gerador()
    banco = g.gerar(tmp_path)
    assert 8 <= len(banco) <= 12
    for sid in banco:
        with wave.open(str(tmp_path / f"{sid}.wav"), "rb") as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, g.TAXA)
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2") / 32767
        assert np.max(np.abs(x)) == pytest.approx(g.PICO, abs=0.01), sid
        assert abs(x[0]) < 0.01 and abs(x[-1]) < 0.01, sid  # o fade nas pontas


def test_o_brilho_agudo_do_kokusen_so_nos_primeiros_15_ms():
    g = _gerador()
    x = g.kokusen()
    agudo = g.filtrar(x, graves=3000)
    n15 = int(g.TAXA * 0.015)
    cedo = np.sqrt(np.mean(agudo[:n15] ** 2))
    depois = np.sqrt(np.mean(agudo[int(g.TAXA * 0.04) :] ** 2))
    assert depois < cedo * 0.1


def test_o_tom_do_combo_sobe():
    g = _gerador()
    agudos = []
    for passo in (1, 2, 3):
        x = g.impacto(passo)
        espectro = np.abs(np.fft.rfft(x))
        f = np.fft.rfftfreq(len(x), 1 / g.TAXA)
        faixa = (f > 300) & (f < 600)
        agudos.append(f[faixa][np.argmax(espectro[faixa])])
    assert agudos[0] < agudos[1] < agudos[2]
