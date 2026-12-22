"""Os sons do jogo (gerados por `tools/gerar_sons.py` em `data/sons/`).

`ligar(audio)` registra os WAVs no `IAudioEngine` da engine (uma vez, ao abrir o jogo) e
guarda o volume de cada um; `tocar(id)` dispara. Sem `ligar` (testes, ou se os arquivos
sumirem), `tocar` não faz nada: o jogo nunca depende de ter som.

O `sons.json` segue o formato do banco de áudio da engine (`type`/`path`, mais `volume`),
mas com o caminho relativo a `data/sons/`. Até a v0.5 o `load_audio_bank` da engine resolvia
o caminho a partir da pasta de onde o jogo foi aberto (quebrava no executável); desde a v0.6.1
ele procura ao lado do banco primeiro, mas o `ligar` continua carregando cada som por conta
própria para guardar o volume.
"""

from __future__ import annotations

import json

from ryoiki.movimento import DADOS

PASTA = DADOS / "sons"
IMPACTOS = ("impacto_1", "impacto_2", "impacto_3")  # o tom sobe no combo

_audio = None
_volumes: dict[str, float] = {}


def ligar(audio) -> int:
    """Registra os sons no `audio`. Devolve quantos ficaram prontos."""
    global _audio
    _volumes.clear()
    _audio = audio
    banco = PASTA / "sons.json"
    if not banco.exists():
        return 0
    for sid, d in json.loads(banco.read_text(encoding="utf-8")).items():
        if d.get("type") != "file":
            continue
        try:
            audio.load_sound(sid, str(PASTA / d["path"]))
        except Exception:  # noqa: BLE001 — sem o arquivo (ou sem placa de som), fica mudo
            continue
        _volumes[sid] = float(d.get("volume", 1.0))
    return len(_volumes)


def desligar() -> None:
    global _audio
    _audio = None
    _volumes.clear()


def tocar(sid: str, volume: float = 1.0) -> None:
    """Dispara o som (sem alocar). Som desconhecido ou áudio desligado: nada."""
    v = _volumes.get(sid)
    if _audio is None or v is None:
        return
    _audio.play_one_shot(sid, v * volume)
