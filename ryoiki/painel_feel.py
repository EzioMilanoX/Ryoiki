"""O painel do feel (F1, só rodando do código): mexe nos números do `feel.json` com a luta
rodando e salva no arquivo. Serve para a calibragem, quando ela for pedida, levar minutos em
vez de um ciclo editar-reabrir. Não calibra nada sozinho.

Sem digitação (a engine não tem): PgUp/PgDn escolhe o número, -/+ muda 10% do valor que ele
tinha quando o painel abriu (voltar o mesmo tanto de apertos volta ao valor exato), F5 salva.

Mexe nos feels da cena por `dataclasses.replace` (só quando um número muda, nunca por
quadro). Fica fora da rota: lá os feels já vêm com as recompensas somadas, e salvar isso
gravaria a bênção no arquivo.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

from ryoiki.combate import FeelCombate, FeelKokusen
from ryoiki.defesa import FeelDefesa
from ryoiki.dominio import FeelDominio
from ryoiki.movimento import DADOS, Feel

PASSO = 0.1  # fração do valor inicial por aperto

# seção do feel.json ("" = a raiz) -> (atributo da cena, a classe do feel)
SECOES: dict[str, tuple[str, type]] = {
    "": ("feel", Feel),
    "combate": ("fc", FeelCombate),
    "kokusen": ("fk", FeelKokusen),
    "defesa": ("fd", FeelDefesa),
    "dominio": ("fdom", FeelDominio),
}


def disponivel() -> bool:
    """Só rodando do código: no executável (PyInstaller) o painel não existe."""
    return not getattr(sys, "frozen", False)


def _numero(v) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool)


@dataclass
class Campo:
    secao: str
    nome: str
    valor: float
    inicial: float

    @property
    def rotulo(self) -> str:
        return f"{self.secao}.{self.nome}" if self.secao else self.nome

    @property
    def inteiro(self) -> bool:
        return isinstance(self.inicial, int)

    @property
    def mudou(self) -> bool:
        return self.valor != self.inicial


@dataclass
class PainelFeel:
    caminho: Path = field(default_factory=lambda: DADOS / "feel.json")
    campos: list[Campo] = field(default_factory=list)
    i: int = 0
    aberto: bool = False
    t_salvo: float = 0.0  # > 0: o "salvo" na tela

    def __post_init__(self) -> None:
        if not self.campos:
            self.campos = self.ler()

    def ler(self) -> list[Campo]:
        """Os números do arquivo que algum feel usa (sem `_nota`, listas nem textos)."""
        dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        campos = []
        for secao, (_, cls) in SECOES.items():
            bruto = dados if secao == "" else dados.get(secao, {})
            usados = {f.name for f in fields(cls)}
            for nome, v in bruto.items():
                if nome in usados and _numero(v):
                    campos.append(Campo(secao, nome, v, v))
        return campos

    @property
    def atual(self) -> Campo:
        return self.campos[self.i]

    def escolher(self, passo: int) -> None:
        self.i = (self.i + passo) % len(self.campos)

    def mudar(self, sinal: int) -> Campo:
        """Muda o número escolhido em 10% do valor inicial (pelo menos 1 se é inteiro; não
        passa de zero para baixo)."""
        c = self.atual
        if c.inteiro:
            c.valor = max(0, c.valor + sinal * max(1, round(abs(c.inicial) * PASSO)))
        else:
            passo = abs(c.inicial) * PASSO or 0.01
            c.valor = max(0.0, round(c.valor + sinal * passo, 4))
        return c

    def aplicar(self, cena, campo: Campo) -> None:
        """Troca o feel da cena pelo novo valor e passa adiante para quem guarda uma cópia."""
        attr, _ = SECOES[campo.secao]
        novo = replace(getattr(cena, attr), **{campo.nome: campo.valor})
        setattr(cena, attr, novo)
        if attr == "fc":
            cena.golpeador.feel = novo
        elif attr == "fd":
            cena.vitalidade.feel = novo
        elif attr == "fdom":
            cena.expansao.feel = novo

    def salvar(self) -> Path:
        """Grava só os números mudados, no mesmo formato do arquivo (o resto fica igual)."""
        dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        for c in self.campos:
            alvo = dados if c.secao == "" else dados.setdefault(c.secao, {})
            alvo[c.nome] = c.valor
        texto = json.dumps(dados, indent=2, ensure_ascii=False) + "\n"
        self.caminho.write_text(texto, encoding="utf-8")
        for c in self.campos:
            c.inicial = c.valor
        self.t_salvo = 1.5
        return self.caminho

    def atualizar(self, entrada, cena, dt: float) -> None:
        """Lê as teclas do painel (a luta segue: elas não são de luta)."""
        self.t_salvo = max(0.0, self.t_salvo - dt)
        if entrada.is_action_pressed("painel"):
            self.aberto = not self.aberto
        if not self.aberto:
            return
        if entrada.is_action_pressed("painel_anterior"):
            self.escolher(-1)
        if entrada.is_action_pressed("painel_proximo"):
            self.escolher(1)
        for acao, sinal in (("painel_menos", -1), ("painel_mais", 1)):
            if entrada.is_action_pressed(acao):
                self.aplicar(cena, self.mudar(sinal))
        if entrada.is_action_pressed("painel_salvar"):
            self.salvar()

    def desenhar(self, r, visual, linhas: int = 13) -> None:
        if not self.aberto:
            return
        x, y, w = 12, 40, 300
        r.draw_ui_rect(x, y, w, 30 + 18 * linhas + 34, visual.a(visual.PRETO, 200))
        r.draw_text(x + 10, y + 6, "feel.json (painel de dev)", 14, visual.a(visual.TINTA, 220))
        topo = min(max(0, self.i - linhas // 2), max(0, len(self.campos) - linhas))
        for k, c in enumerate(self.campos[topo : topo + linhas]):
            sel = topo + k == self.i
            ly = y + 30 + 18 * k
            if sel:
                r.draw_ui_rect(x + 4, ly - 1, w - 8, 18, visual.a(visual.SANGUE, 110))
            marca = "*" if c.mudou else " "
            cor = visual.a(visual.TINTA, 255 if sel else 150)
            r.draw_text(x + 10, ly, f"{marca} {c.rotulo}", 12, cor)
            r.draw_text(x + w - 10, ly, f"{c.valor:g}", 12, cor, anchor="topright")
        base = y + 30 + 18 * linhas + 4
        dica = "PgUp/PgDn escolhe · -/+ muda 10% · F5 salva · F1 fecha"
        r.draw_text(x + 10, base, dica, 11, visual.a(visual.TINTA, 130))
        if self.t_salvo > 0:
            r.draw_text(x + 10, base + 14, "salvo no feel.json", 11, visual.a(visual.CURA, 220))
