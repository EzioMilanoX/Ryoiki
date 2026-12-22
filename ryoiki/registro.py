"""O registro de luta: um resumo por luta em JSON Lines (`sessao.jsonl`, na pasta do save),
para a calibragem, quando ela for pedida, olhar dados em vez de impressão.

Usa o `SessionLog` da engine: a arena soma o `Placar` durante a luta (só números, sem
alocar por quadro) e, no fim (vitória, derrota ou abandono pela pausa), grava **uma** linha
`luta` e dá flush. `abrir()` ao começar o jogo e `fechar()` ao sair (grava `sessao_fim`).
Sem `abrir` (testes, ou o executável com a chave desligada em `data/registro.json`), nada
é gravado. `tools/resumo_registro.py` resume o arquivo.

Não há eventos no ECS: a arena lê as listas `eventos` do chefe e do domínio, que já existem.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from ouroboros.bootstrap.save_file import default_save_path
from ouroboros.bootstrap.session_log import SessionLog

from ryoiki import __version__
from ryoiki.movimento import DADOS

CONFIG = DADOS / "registro.json"

_log: SessionLog | None = None


def config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def caminho() -> Path:
    """Ao lado da técnica própria (a pasta do save do jogo)."""
    return default_save_path("Ryoiki", "sessao.jsonl")


def ligado() -> bool:
    """Rodando do código, sempre; no executável, só com a chave em `registro.json`."""
    return not getattr(sys, "frozen", False) or bool(config().get("ligado_no_executavel"))


def abrir(arquivo: Path | None = None) -> SessionLog | None:
    """Começa a sessão (ou não, se desligado). Devolve o `SessionLog` aberto."""
    global _log
    fechar()
    if ligado():
        _log = SessionLog(arquivo or caminho(), game_version=__version__, meta={"jogo": "Ryoiki"})
    return _log


def fechar() -> None:
    global _log
    if _log is not None:
        _log.close()
        _log = None


def ativo() -> bool:
    return _log is not None


@dataclass
class Placar:
    """O que uma luta somou até agora. A arena mexe direto nos campos."""

    chefe: str
    tecnica: str  # a técnica com que a luta começou
    modo: str = "avulsa"  # avulsa | rota
    rotulo: str = ""  # na rota: o progresso
    duracao: float = 0.0  # s de luta (sem pausa)
    energia_integral: float = 0.0  # energia x s, para a média
    dano_dado: dict[str, float] = field(default_factory=dict)  # golpe, kokusen, tecnica, dominio
    dano_recebido: dict[str, float] = field(default_factory=dict)  # pela fonte do chefe
    golpes_tecnica: dict[str, int] = field(default_factory=dict)  # "tecnica.golpe": vezes
    kokusen_tentados: int = 0  # golpes encadeados depois de um acerto (o aperto que poderia ser)
    kokusen_acertados: int = 0
    esquivas: int = 0
    dominios: int = 0  # os seus, expandidos
    dominios_chefe: int = 0  # as vezes que o domínio dele fechou
    interrompidos: int = 0  # as vezes que você interrompeu o canto dele
    anulados_simples: int = 0  # acertos garantidos anulados pelo Domínio Simples
    choques: list[dict] = field(default_factory=list)
    # o choque em andamento: s segurando F com energia, dano no chefe, s de choque
    choque_f: float = 0.0
    choque_dano: float = 0.0
    choque_t: float = 0.0

    def somar(self, conta: dict, chave: str, valor: float) -> None:
        conta[chave] = conta.get(chave, 0.0) + valor

    def fechar_choque(self, venceu: bool, f_energia: float, f_dano: float) -> dict:
        """Guarda quem ganhou o choque e como: `energia` (segurando F), `golpes` (batendo) ou
        `refinamento` (sem reagir). `f_energia`/`f_dano`: o quanto cada um empurra a barra
        (energia/s queimada x empurrão por energia; empurrão por ponto de dano)."""
        energia, golpes = self.choque_f * f_energia, self.choque_dano * f_dano
        como = "refinamento"
        if energia > 0 or golpes > 0:
            como = "energia" if energia >= golpes else "golpes"
        choque = {
            "venceu": venceu,
            "como": como,
            "duracao": round(self.choque_t, 2),
            "segurou_f": round(self.choque_f, 2),
            "dano": round(self.choque_dano, 1),
        }
        self.choques.append(choque)
        self.choque_f = self.choque_dano = self.choque_t = 0.0
        return choque

    def resumo(self, resultado: str, vida_final: float) -> dict:
        d = max(self.duracao, 1e-6)
        return {
            "resultado": resultado,  # venceu | perdeu | abandonou
            "chefe": self.chefe,
            "tecnica": self.tecnica,
            "tecnicas": sorted({k.split(".")[0] for k in self.golpes_tecnica} | {self.tecnica}),
            "modo": self.modo,
            "rotulo": self.rotulo,
            "duracao": round(self.duracao, 2),
            "vida_final": round(vida_final, 1),
            "dano_dado": {k: round(v, 1) for k, v in sorted(self.dano_dado.items())},
            "dano_recebido": {k: round(v, 1) for k, v in sorted(self.dano_recebido.items())},
            "golpes_tecnica": dict(sorted(self.golpes_tecnica.items())),
            "kokusen_tentados": self.kokusen_tentados,
            "kokusen_acertados": self.kokusen_acertados,
            "esquivas": self.esquivas,
            "energia_media": round(self.energia_integral / d, 1),
            "dominios": self.dominios,
            "dominios_chefe": self.dominios_chefe,
            "interrompidos": self.interrompidos,
            "anulados_simples": self.anulados_simples,
            "choques": list(self.choques),
        }


def registrar_luta(placar: Placar, resultado: str, vida_final: float) -> bool:
    """Grava a linha `luta` e dá flush. False se o registro está desligado ou falhou."""
    if _log is None:
        return False
    _log.event("luta", **placar.resumo(resultado, vida_final))
    return _log.flush()
