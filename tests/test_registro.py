"""O registro de luta: uma linha por luta no fim dela, flush na hora e o resumo da ferramenta."""

import importlib.util
import sys
from pathlib import Path

import pytest
from ouroboros.bootstrap.session_log import read_session_log

from ryoiki import registro
from ryoiki.registro import Placar
from ryoiki.tela_arena import ArenaScene
from tests.test_kokusen_e_som import colado, golpear_ate_acertar
from tests.test_telas import Entrada, apertar

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def arquivo(tmp_path):
    caminho = tmp_path / "sessao.jsonl"
    registro.abrir(caminho)
    yield caminho
    registro.fechar()


def lutas(caminho):
    return [e for e in read_session_log(caminho) if e["tipo"] == "luta"]


def test_sem_abrir_nada_e_gravado(tmp_path):
    registro.fechar()
    assert not registro.ativo()
    assert not registro.registrar_luta(Placar("vulcao", "boneco_de_palha"), "venceu", 50)


def test_a_vitoria_grava_uma_linha_na_hora_com_o_resumo(arquivo):
    e = Entrada()
    arena = colado(ArenaScene(e))
    golpear_ate_acertar(arena, e, kokusen=True)
    arena._sofrer(10, False, "investida")
    arena.alvo.vida = 0
    for _ in range(5):
        arena.update(None, 1 / 60)
    (luta,) = lutas(arquivo)  # já está no disco antes do fechar: deu flush
    assert luta["resultado"] == "venceu" and luta["chefe"] == arena.dados_chefe.id
    assert luta["tecnica"] == arena.conjurador.tecnica.id and luta["modo"] == "avulsa"
    assert luta["duracao"] > 0 and luta["kokusen_acertados"] == 1
    assert luta["dano_dado"]["kokusen"] > 0 and luta["dano_recebido"]["investida"] > 0
    for campo in ("esquivas", "energia_media", "dominios", "dominios_chefe", "choques"):
        assert campo in luta
    registro.fechar()
    tipos = [ev["tipo"] for ev in read_session_log(arquivo)]
    assert tipos == ["sessao_inicio", "luta", "sessao_fim"]


def test_a_derrota_grava_uma_vez_so(arquivo):
    e = Entrada()
    arena = ArenaScene(e)
    arena.chefe.t_espera = 99
    arena.vitalidade.vida = 0
    for _ in range(30):
        arena.update(None, 1 / 60)
    assert [x["resultado"] for x in lutas(arquivo)] == ["perdeu"]


def test_abandonar_pela_pausa_grava_e_recomecar_abre_outra_luta(arquivo):
    e = Entrada()
    arena = ArenaScene(e)
    arena.chefe.t_espera = 99
    for _ in range(10):
        arena.update(None, 1 / 60)
    apertar(arena, e, "pausa", "baixo", "confirmar")  # Recomeçar a luta
    assert [x["resultado"] for x in lutas(arquivo)] == ["abandonou"]
    assert arena.placar.duracao == 0 and not arena.registrada
    apertar(arena, e, "pausa", "confirmar")  # Continuar não grava
    assert len(lutas(arquivo)) == 1


def test_tecnicas_usadas_e_esquivas_entram_no_placar(arquivo):
    e = Entrada()
    arena = ArenaScene(e, tecnica="fios_rubros")
    arena.chefe.t_espera = 99
    arena.golpeador.energia = arena.fc.energia_max
    apertar(arena, e, "tecnica_1", "esquiva")
    pl = arena.placar
    assert pl.golpes_tecnica == {"fios_rubros.fio": 1} and pl.esquivas == 1
    assert pl.resumo("abandonou", 50)["tecnicas"] == ["fios_rubros"]


def test_na_rota_o_modo_e_o_rotulo_vao_junto(arquivo):
    arena = ArenaScene(Entrada(), ao_fim=lambda venceu, vida: None, rotulo="luta 2/5")
    assert (arena.placar.modo, arena.placar.rotulo) == ("rota", "luta 2/5")


def test_o_choque_diz_quem_ganhou_e_como():
    pl = Placar("sukuna", "ilimitado")
    pl.choque_f, pl.choque_dano, pl.choque_t = 1.0, 10.0, 2.0
    assert pl.fechar_choque(True, f_energia=0.24, f_dano=0.004)["como"] == "energia"
    pl.choque_dano = 100.0
    assert pl.fechar_choque(False, 0.24, 0.004)["como"] == "golpes"
    assert pl.fechar_choque(False, 0.24, 0.004)["como"] == "refinamento"
    assert [c["venceu"] for c in pl.choques] == [True, False, False]
    assert pl.choque_t == 0


def test_no_executavel_so_liga_com_a_chave(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(registro, "config", lambda: {"ligado_no_executavel": False})
    assert registro.abrir(tmp_path / "x.jsonl") is None and not registro.ativo()
    monkeypatch.setattr(registro, "config", lambda: {"ligado_no_executavel": True})
    assert registro.abrir(tmp_path / "x.jsonl") is not None
    registro.fechar()


def test_o_caminho_fica_na_pasta_do_save(tmp_path):
    from ryoiki.oficina import caminho_proprio

    assert registro.caminho().parent == caminho_proprio().parent


def _ferramenta():
    spec = importlib.util.spec_from_file_location(
        "resumo_registro", RAIZ / "tools" / "resumo_registro.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _luta(chefe, resultado, duracao, tentados=4, acertados=1):
    pl = Placar(chefe, "boneco_de_palha", duracao=duracao)
    pl.kokusen_tentados, pl.kokusen_acertados = tentados, acertados
    pl.dano_recebido = {"investida": 20.0}
    return {"tipo": "luta", **pl.resumo(resultado, 30)}


def test_a_ferramenta_resume_por_chefe_e_marca_curta_e_longa():
    r = _ferramenta()
    eventos = [
        {"tipo": "sessao_inicio"},
        _luta("vulcao", "venceu", 20),
        _luta("vulcao", "perdeu", 60),
        _luta("vulcao", "venceu", 150),
        _luta("vulcao", "abandonou", 5),
        _luta("sukuna", "perdeu", 80, 0, 0),
    ]
    resumo = r.resumir(eventos, curta=35, longa=110)
    v = resumo["vulcao"]
    assert (v["lutas"], v["venceu"], v["perdeu"], v["abandonou"]) == (4, 2, 1, 1)
    assert v["duracao_mediana"] == 60 and v["kokusen_taxa"] == 0.25
    assert v["dano_recebido"] == {"investida": 80.0}
    assert sorted(m for _, m in v["fora_do_tempo"]) == ["curta", "longa"]
    assert resumo["sukuna"]["kokusen_taxa"] is None
    assert "vulcao" in r.texto(resumo)
    assert r.texto({}) == "Nenhuma luta registrada ainda."


def test_a_ferramenta_le_o_arquivo_de_verdade(arquivo, capsys):
    registro.registrar_luta(Placar("mahito", "ilimitado", duracao=50), "venceu", 70)
    assert _ferramenta().main(["x", str(arquivo)]) == 0
    assert "mahito: 1 lutas" in capsys.readouterr().out
