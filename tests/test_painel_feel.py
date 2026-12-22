"""O painel de dev do feel (F1): escolhe, muda, aplica na luta e salva sem estragar o arquivo."""

import json
import shutil
import sys

from ryoiki import painel_feel
from ryoiki.movimento import DADOS
from ryoiki.painel_feel import PainelFeel
from ryoiki.tela_arena import ArenaScene
from tests.test_telas import Entrada, apertar


def copia(tmp_path):
    arq = tmp_path / "feel.json"
    shutil.copy(DADOS / "feel.json", arq)
    return arq


def ir_para(p, secao, nome):
    p.i = next(i for i, c in enumerate(p.campos) if (c.secao, c.nome) == (secao, nome))


def test_le_so_os_numeros_que_algum_feel_usa(tmp_path):
    p = PainelFeel(copia(tmp_path))
    rotulos = {c.rotulo for c in p.campos}
    assert {"velocidade", "combate.hitstop_kokusen", "kokusen.clarao", "defesa.vida_max"} <= (
        rotulos
    )
    assert "dominio.custo" in rotulos
    assert not any("_nota" in r or "maldicao_treino" in r for r in rotulos)
    assert "arena" not in rotulos and "combate.danos" not in rotulos  # listas ficam de fora
    assert "kokusen.anel" not in rotulos  # texto também


def test_mais_e_menos_voltam_ao_valor_exato(tmp_path):
    p = PainelFeel(copia(tmp_path))
    ir_para(p, "combate", "hitstop_kokusen")
    inicial = p.atual.valor
    for _ in range(3):
        p.mudar(1)
    assert p.atual.valor > inicial and p.atual.mudou
    for _ in range(3):
        p.mudar(-1)
    assert p.atual.valor == inicial and not p.atual.mudou


def test_inteiro_continua_inteiro_e_nada_fica_negativo(tmp_path):
    p = PainelFeel(copia(tmp_path))
    ir_para(p, "kokusen", "racha_linhas")
    p.mudar(1)
    assert isinstance(p.atual.valor, int)
    for _ in range(50):
        p.mudar(-1)
    assert p.atual.valor == 0


def test_com_a_luta_rodando_o_numero_vale_na_hora(tmp_path):
    e = Entrada()
    arena = ArenaScene(e)
    arena.painel = PainelFeel(copia(tmp_path))
    apertar(arena, e, "painel")
    assert arena.painel.aberto
    ir_para(arena.painel, "combate", "kokusen_janela")
    antes = arena.fc.kokusen_janela
    apertar(arena, e, "painel_mais")
    assert arena.fc.kokusen_janela > antes
    assert arena.golpeador.feel is arena.fc  # o golpeador usa o novo
    ir_para(arena.painel, "defesa", "vida_max")
    apertar(arena, e, "painel_mais")
    assert arena.vitalidade.feel is arena.fd and arena.fd.vida_max > 100
    ir_para(arena.painel, "", "velocidade")
    apertar(arena, e, "painel_menos")
    assert arena.feel.velocidade < 300


def test_salvar_grava_so_o_que_mudou_no_mesmo_formato(tmp_path):
    arq = copia(tmp_path)
    original = json.loads(arq.read_text(encoding="utf-8"))
    p = PainelFeel(arq)
    ir_para(p, "kokusen", "clarao")
    p.mudar(1)
    p.salvar()
    texto = arq.read_text(encoding="utf-8")
    dados = json.loads(texto)
    assert dados["kokusen"]["clarao"] > original["kokusen"]["clarao"]
    dados["kokusen"]["clarao"] = original["kokusen"]["clarao"]
    assert dados == original  # o resto (notas, listas, textos) ficou igual
    assert texto == json.dumps(json.loads(texto), indent=2, ensure_ascii=False) + "\n"
    assert not p.atual.mudou and p.t_salvo > 0


def test_fechado_o_painel_nao_mexe_em_nada(tmp_path):
    e = Entrada()
    arena = ArenaScene(e)
    arena.painel = PainelFeel(copia(tmp_path))
    fc = arena.fc
    apertar(arena, e, "painel_mais", "painel_salvar")
    assert arena.fc is fc and not any(c.mudou for c in arena.painel.campos)


def test_sem_painel_na_rota_nem_no_executavel(monkeypatch):
    e = Entrada()
    assert ArenaScene(e).painel is not None
    assert ArenaScene(e, ao_fim=lambda venceu, vida: None).painel is None
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert not painel_feel.disponivel()
    assert ArenaScene(e).painel is None
